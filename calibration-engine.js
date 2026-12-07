/*!
 * calibration-engine.js — 预测市场引擎族共享引擎（v1.0）
 * ------------------------------------------------------------------
 * 抽取自 aihot-v2 DIY 四个预测市场工具（echo / agora-predict /
 * nexus-web / fate）中字节级一致的纯数学函数。零 DOM 依赖、零全局
 * 状态、零副作用，可安全被任意子页以 <script> 或 require() 加载。
 *
 * 字节一致范围（2026-11-03 复核，md5 全同）：
 *   echo / agora-predict / nexus-web 三页 11 函数：
 *   brierScore calibrationCurve calibrationPercent skillScore ece
 *   logit logistic clamp brierPercent sampleWarn poolLogOdds
 *
 * 不抽取项（四页各异，各页保留自身实现）：
 *   uid / nowIso / toast / 渲染层（fate 的 calibrationPercent 带
 *   opts 变体与 Math.round 的 skillScore、'q-' 前缀 uid 等）。
 *
 * 用法：
 *   <script src="/web/calibration-engine.js"></script>
 *   CalibrationEngine.brierScore(samples)
 * 或 CommonJS：
 *   const CE = require('./calibration-engine');
 *
 * 版本：v1.0（与 echo 内联实现字节级等价，行为零回归）
 * ------------------------------------------------------------------
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.CalibrationEngine = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ── Brier 分数（0–1 小数口径）── */

  /** Brier 分数。p、o 都是 0–1 小数：0=完美，0.25=无信息，1=全错。
   * 空样本返回 null（空白本身是结论，不是 0）。 */
  function brierScore(samples) {
    const arr = (samples || []).filter((s) => s && Number.isFinite(s.p) && typeof s.o === 'boolean');
    if (!arr.length) return null;
    return arr.reduce((acc, s) => acc + (s.p - (s.o ? 1 : 0)) ** 2, 0) / arr.length;
  }

  /** 参考基线：永远报 50% 的 Brier 是 0.25。 */
  const BRIER_BASELINE = 0.25;

  /** 相对技巧分 = 1 - Brier/Baseline。>0 比瞎猜好，<0 比瞎猜差，1=完美。 */
  function skillScore(brier) {
    if (brier == null) return null;
    return 1 - brier / BRIER_BASELINE;
  }

  /** 样本量是否够下结论（<20 笔的校准曲线统计意义不足）。 */
  function sampleWarn(n) {
    if (n >= 20) return null;
    return `样本 ${n} 笔，${20 - n} 笔后校准曲线才具统计意义`;
  }

  /* ── percent 口径（ECHO / AGORA·市）──
   * pairs: [[pPercent, outcomeBool], ...]，pPercent ∈ 0–100
   */

  /** 百分比口径的 Brier。返回 null 表示无样本。 */
  function brierPercent(pairs) {
    const arr = pairs || [];
    if (!arr.length) return null;
    const sum = arr.reduce((acc, [p, o]) => acc + ((p / 100) - (o ? 1 : 0)) ** 2, 0);
    return sum / arr.length;
  }

  /** 百分比口径分桶校准：桶宽 10（50–59, 60–69 …）。
   * 返回 [{bucket, n, pAvg(百分比), rate(0–1)}]，按桶升序，只含非空桶。
   * withWilson 为 true 时附带 95% Wilson 置信区间 [lo, hi]（市用，回响不用）。 */
  function calibrationPercent(pairs, { withWilson = false } = {}) {
    const buckets = {};
    for (const [p, o] of pairs || []) {
      const b = Math.floor(p / 10) * 10;
      const slot = buckets[b] || (buckets[b] = { bucket: b, n: 0, pSum: 0, oSum: 0 });
      slot.n++;
      slot.pSum += p;
      slot.oSum += o ? 1 : 0;
    }
    return Object.values(buckets)
      .sort((a, b) => a.bucket - b.bucket)
      .map((b) => {
        const out = { bucket: b.bucket, n: b.n, pAvg: b.pSum / b.n, rate: b.oSum / b.n };
        if (!withWilson) return out;
        // Wilson 二项 95% 置信区间：小样本下 rate 的真实范围，区分「真偏差」与「噪声」
        const ph = b.oSum / b.n;
        const z = 1.96;
        const denom = 1 + (z * z) / b.n;
        const center = (ph + (z * z) / (2 * b.n)) / denom;
        const half = (z / denom) * Math.sqrt(ph * (1 - ph) / b.n + (z * z) / (4 * b.n * b.n));
        out.lo = Math.max(0, center - half);
        out.hi = Math.min(1, center + half);
        return out;
      });
  }

  /* ── unit 口径（NEXUS）──
   * samples: [{p(0–1), o(bool)}, ...]
   */

  /** 0–1 口径校准曲线：固定 10 个半开区间桶，只返回非空桶。
   * 返回 [{lo, hi, n, predicted, actual}]。 */
  function calibrationCurve(samples) {
    const buckets = Array.from({ length: 10 }, (_, i) => ({
      lo: i / 10, hi: (i + 1) / 10, n: 0, psum: 0, osum: 0,
    }));
    for (const s of samples || []) {
      if (!s || !Number.isFinite(s.p) || typeof s.o !== 'boolean') continue;
      const i = Math.min(9, Math.max(0, Math.floor(s.p * 10)));
      buckets[i].n += 1;
      buckets[i].psum += s.p;
      buckets[i].osum += s.o ? 1 : 0;
    }
    return buckets
      .filter((b) => b.n > 0)
      .map((b) => ({
        lo: b.lo, hi: b.hi, n: b.n,
        predicted: b.psum / b.n,
        actual: b.osum / b.n,
      }));
  }

  /** 期望校准误差 ECE：各桶 |预测−实际| 按样本量加权。无样本返回 null。 */
  function ece(samples) {
    const curve = calibrationCurve(samples);
    const total = curve.reduce((a, b) => a + b.n, 0);
    if (!total) return null;
    return curve.reduce((a, b) => a + (b.n / total) * Math.abs(b.predicted - b.actual), 0);
  }

  /* ── log-odds 工具（NEXUS 聚合用，其它 app 也可用）── */
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function logit(p) {
    const q = clamp(p, 1e-6, 1 - 1e-6);
    return Math.log(q / (1 - q));
  }
  function logistic(z) { return 1 / (1 + Math.exp(-z)); }

  /** 对数几率空间加权平均后回概率。w 与 values 键一一对应；缺测的源跳过。 */
  function poolLogOdds(values, w) {
    let num = 0, den = 0;
    for (const k of Object.keys(values)) {
      const v = values[k];
      const weight = w[k];
      if (v == null || !Number.isFinite(v) || !Number.isFinite(weight) || weight <= 0) continue;
      num += weight * logit(v);
      den += weight;
    }
    return den > 0 ? logistic(num / den) : null;
  }

  return {
    BRIER_BASELINE,
    brierScore,
    skillScore,
    sampleWarn,
    brierPercent,
    calibrationPercent,
    calibrationCurve,
    ece,
    clamp,
    logit,
    logistic,
    poolLogOdds,
  };
}));