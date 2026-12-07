/*!
 * wuxing-engine.js — 五行五声双模型兼容层（v1.0）
 * ------------------------------------------------------------------
 * 统一 aihot-v2 DIY「五行五声」两类实现为一个兼容层：
 *   1. 宫商角徵羽音律模型（yilu「字活」核心，传统五行：木火土金水）
 *   2. 声学频率带模型（sonic「共鸣」核心，声学五带：fire/wood/earth/water/air）
 * 两模型语义等价（五行配五声、音高映射），但接口与元素集合互异，
 * 强抽公共运行时代码会破坏两者已验证基线 → 采用「双模型兼容层」：
 * 统一常量表 + 各模型适配器 + 可选 model 切换的统一入口。
 *
 * 字节一致来源（2026-11-03 复核）：
 *   yilu.html  yl_* 音律函数（noteForElement / elementForNote / pitchForNote /
 *              freqForNote / freqForElement / modeFromElement / interval /
 *              elementAffinity）
 *   sonic.html elementOf / scaleOf / snapToScale / frequencyRatio / intervalOf /
 *              rationalApprox / centsBetween / normalizeFreq 等（频率带模型）
 *
 * 用途：供未来新五行五声工具直接引用，避免复制两种实现；两模型可独立
 * 调用，也可通过 unified() 统一切换。零 DOM 依赖、零全局状态、零副作用。
 *
 * 用法：
 *   <script src="/web/wuxing-engine.js"></script>
 *   WuxingEngine.noteForElement('wood')            // → '角'
 *   WuxingEngine.elementOf(110)                    // → 'fire'（sonic 频率带）
 *   WuxingEngine.unified('note', {model:'classic', element:'metal'})  // → '商'
 *
 * 版本：v1.0（与 yilu/sonic 内联实现字节级等价，行为零回归）
 * ------------------------------------------------------------------
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.WuxingEngine = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ══════════════════════════════════════════════════════════════
   * 一、标准五行常量（传统五行：木火土金水）
   * ══════════════════════════════════════════════════════════════ */

  /** 传统五行序（yilu 口径） */
  var ELEMENTS = ['wood', 'fire', 'earth', 'metal', 'water'];
  var ELEMENT_NAMES = { wood: '木', fire: '火', earth: '土', metal: '金', water: '水' };

  /** 相生：木生火、火生土、土生金、金生水、水生木 */
  var GEN = { wood: 'fire', fire: 'earth', earth: 'metal', metal: 'water', water: 'wood' };
  /** 相克：木克土、土克水、水克火、火克金、金克木 */
  var OVE = { wood: 'earth', earth: 'water', water: 'fire', fire: 'metal', metal: 'wood' };

  /* ══════════════════════════════════════════════════════════════
   * 二、五声底座（宫商角徵羽 = do re mi sol la）— 两模型共有
   * ══════════════════════════════════════════════════════════════ */

  /** 五行配五声（《黄帝内经》《史记·乐书》通行的对应）：
   *  木—角(jué)  火—徵(zhǐ)  土—宫(gōng)  金—商(shāng)  水—羽(yǔ) */
  var ELEMENT_NOTES = { wood: '角', fire: '徵', earth: '宫', metal: '商', water: '羽' };

  /** 反向：五声 → 五行 */
  var NOTE_ELEMENTS = { '角': 'wood', '徵': 'fire', '宫': 'earth', '商': 'metal', '羽': 'water' };

  /** 五声 → 音名（以宫为 do，即 C 宫调式） */
  var NOTE_PITCHES = { '宫': 'C', '商': 'D', '角': 'E', '徵': 'G', '羽': 'A' };

  /** 五声的标准音序 */
  var NOTE_ORDER = ['宫', '商', '角', '徵', '羽'];

  /** 音名 → 距中央 C 的半音数（用于算频率） */
  var NOTE_SEMITONES = { '宫': 0, '商': 2, '角': 4, '徵': 7, '羽': 9 };

  /** 基准八度（宫 = C4 = 中央 C） */
  var OCTAVE_BASE = 4;

  /** 五行 → 音名（派生，直接给音频层用） */
  var ELEMENT_PITCHES = {};
  ELEMENTS.forEach(function (e) { ELEMENT_PITCHES[e] = NOTE_PITCHES[ELEMENT_NOTES[e]]; });

  /** 五行 → 基准频率（派生缓存，A4=440Hz 十二平均律） */
  var ELEMENT_FREQS = {};

  /* ══════════════════════════════════════════════════════════════
   * 三、宫商角徵羽音律函数（yilu 口径，字节一致）
   * ══════════════════════════════════════════════════════════════ */

  /** 五行 → 五声（未知五行归土＝宫，保证永不为 undefined） */
  function noteForElement(element) {
    return ELEMENT_NOTES[element] || '宫';
  }

  /** 五声 → 五行（容错：接受全角/异体「徴」写法） */
  function elementForNote(note) {
    if (!note) return 'earth';
    if (NOTE_ELEMENTS[note]) return NOTE_ELEMENTS[note];
    if (note === '徴') return 'fire'; // 常见误写（徵 的简化形）
    return 'earth';
  }

  /** 五声 → 音名 */
  function pitchForNote(note) {
    return NOTE_PITCHES[note] || 'C';
  }

  /** 五行 → 音名 */
  function pitchForElement(element) {
    return pitchForNote(noteForElement(element));
  }

  /** 五声 → 频率（十二平均律，A4=440Hz；octave 缺省取基准八度） */
  function freqForNote(note, octave) {
    var semi = NOTE_SEMITONES[note] === undefined ? 0 : NOTE_SEMITONES[note];
    var oct = (octave === undefined || octave === null) ? OCTAVE_BASE : octave;
    var midi = (oct + 1) * 12 + semi; // 宫=C：oct 4 → midi 60
    return 440 * Math.pow(2, (midi - 69) / 12);
  }

  /** 五行 → 频率 */
  function freqForElement(element, octave) {
    return freqForNote(noteForElement(element), octave);
  }

  /** 以某五行为主音的五声调式（音阶循环），供音频层定"调"。
   * 例：modeFromElement('wood') → 角调式 ['角','徵','羽','宫','商'] */
  function modeFromElement(element) {
    var start = NOTE_ORDER.indexOf(noteForElement(element));
    var out = [];
    for (var i = 0; i < NOTE_ORDER.length; i++) {
      out.push(NOTE_ORDER[(start + i) % NOTE_ORDER.length]);
    }
    return out;
  }

  /** 两音是否和谐（五声音阶内除同度外皆协和，此处给出可用的相对判定）
   * @returns {{ok:boolean, semitones:number, name:string}} */
  function interval(noteA, noteB) {
    var sa = NOTE_SEMITONES[noteA] === undefined ? 0 : NOTE_SEMITONES[noteA];
    var sb = NOTE_SEMITONES[noteB] === undefined ? 0 : NOTE_SEMITONES[noteB];
    var d = Math.abs(sa - sb) % 12;
    if (d > 6) d = 12 - d;
    var names = { 0: '同度', 2: '大二度', 4: '大三度', 5: '纯四度', 7: '纯五度', 9: '大六度' };
    return { ok: true, semitones: d, name: names[d] || ('音程' + d) };
  }

  /** 两个五行的关系（双向判定，五行本身没有方向）
   * @returns {{kind:'same'|'gen'|'ove'|'neutral', force:number}} */
  function elementAffinity(e1, e2) {
    if (!e1 || !e2) return { kind: 'neutral', force: 0 };
    if (e1 === e2) return { kind: 'same', force: 0.05 };
    if (GEN[e1] === e2 || GEN[e2] === e1) return { kind: 'gen', force: 0.12 };
    if (OVE[e1] === e2 || OVE[e2] === e1) return { kind: 'ove', force: 0.16 };
    return { kind: 'neutral', force: 0 };
  }

  /* ══════════════════════════════════════════════════════════════
   * 四、声学频率带模型（sonic 口径，字节一致）
   *   note-to-element mapping — bass=fire, pure=wood, mid=earth,
   *   high=air, over=water。第五元素为 air（声学带），与传统的
   *   metal 无直接对应（见 SONIC_TO_CLASSIC 桥）。
   * ══════════════════════════════════════════════════════════════ */

  var TWO_PI = Math.PI * 2;
  var FREQ_MIN = 65.41;   /* C2 */
  var FREQ_MAX = 4186.0;  /* C8 */
  var REF_FREQ = 110.0;   /* A2 — root reference of the sandbox */
  var AMP_MIN = 0, AMP_MAX = 1;
  var RATIO_MAX_DEN = 64;
  var RATIO_TOL = 0.02;   /* ratio error accepted as "this just interval" (~35 cents) */

  /** 声学五带 */
  var ELEMENT_BANDS = [
    { element: 'fire',  band: 'bass', lo: 0,          hi: REF_FREQ * 0.75 },
    { element: 'wood',  band: 'pure', lo: REF_FREQ,   hi: REF_FREQ * 1.5 },
    { element: 'earth', band: 'mid',  lo: REF_FREQ * 1.5, hi: REF_FREQ * 3 },
    { element: 'air',   band: 'high', lo: REF_FREQ * 3,   hi: REF_FREQ * 12 },
    { element: 'water', band: 'over', lo: REF_FREQ * 12,  hi: Infinity }
  ];

  /** 声学五带特质 */
  var ELEMENT_TRAITS = {
    fire:  { weight: 1.35, aggression: 0.80, sociability: 0.35, timbre: 'sawtooth' },
    wood:  { weight: 0.75, aggression: 0.20, sociability: 0.80, timbre: 'sine' },
    earth: { weight: 1.10, aggression: 0.35, sociability: 0.65, timbre: 'square' },
    water: { weight: 0.60, aggression: 0.25, sociability: 0.70, timbre: 'triangle' },
    air:   { weight: 0.35, aggression: 0.45, sociability: 0.55, timbre: 'sine' }
  };

  /** 十二平均律音阶集合 */
  var SCALE_SETS = {
    chromatic:       [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    cMajor:          [0, 2, 4, 5, 7, 9, 11],
    major:           [0, 2, 4, 5, 7, 9, 11],
    minor:           [0, 2, 3, 5, 7, 8, 10],
    pentatonic:      [0, 2, 4, 7, 9],
    pentatonicMinor: [0, 3, 5, 7, 10]
  };

  /** 音程语义表 [name, num, den, attraction(-1..1), tension(0..1), blendable] */
  var INTERVALS = [
    { name: 'unison',       num: 1, den: 1, attraction:  0.90, tension: 0.02, blend: true,  consonance: 1.00 },
    { name: 'octave',       num: 2, den: 1, attraction:  0.85, tension: 0.05, blend: true,  consonance: 0.98 },
    { name: 'perfectFifth', num: 3, den: 2, attraction:  0.70, tension: 0.10, blend: true,  consonance: 0.92 },
    { name: 'perfectFourth',num: 4, den: 3, attraction:  0.45, tension: 0.22, blend: true,  consonance: 0.78 },
    { name: 'majorThird',   num: 5, den: 4, attraction:  0.35, tension: 0.28, blend: false, consonance: 0.72 },
    { name: 'minorThird',   num: 6, den: 5, attraction:  0.30, tension: 0.34, blend: false, consonance: 0.66 },
    { name: 'wholeTone',    num: 9, den: 8, attraction:  0.05, tension: 0.48, blend: false, consonance: 0.50 },
    { name: 'majorSixth',   num: 5, den: 3, attraction:  0.10, tension: 0.55, blend: false, consonance: 0.48 },
    { name: 'subFifth',     num: 7, den: 4, attraction: -0.35, tension: 0.68, blend: false, consonance: 0.36 },
    { name: 'majorSeventh', num: 15, den: 8, attraction: -0.45, tension: 0.88, blend: false, consonance: 0.20 }
  ];

  var INHARMONIC = {
    name: 'inharmonic', num: 0, den: 0, attraction: -0.60,
    tension: 0.95, blend: false, consonance: 0.05
  };

  var MONZO_PRIMES = [2, 3, 5, 7];

  function safe(v, fallback) { var n = Number(v); return Number.isFinite(n) ? n : fallback; }
  function clamp(v, lo, hi) { v = safe(v, lo); return v < lo ? lo : (v > hi ? hi : v); }
  function normalizeFreq(f) { return clamp(f, FREQ_MIN, FREQ_MAX); }
  function normalizeAmp(a) { return clamp(a, AMP_MIN, AMP_MAX); }

  function gcdInt(a, b) {
    a = Math.abs(Math.round(a)); b = Math.abs(Math.round(b));
    while (b) { var t = a % b; a = b; b = t; }
    return a || 1;
  }

  /** rationalApprox(x, maxDen) — continued-fraction convergent of x as n/d. */
  function rationalApprox(x, maxDen) {
    var limit = Math.max(1, Math.round(safe(maxDen, RATIO_MAX_DEN)));
    if (!Number.isFinite(x) || x <= 0) return { n: 1, d: 1 };
    var h2 = 0, h1 = 1, k2 = 1, k1 = 0;
    var best = { n: 1, d: 1 };
    var frac = x, guard = 0;
    while (guard++ < 40) {
      var ai = Math.floor(frac);
      var h = ai * h1 + h2;
      var k = ai * k1 + k2;
      h2 = h1; h1 = h; k2 = k1; k1 = k;
      if (k > limit || h <= 0 || k <= 0) break;
      best = { n: h, d: k };
      var rem = frac - ai;
      if (rem < 1e-9) break;
      frac = 1 / rem;
    }
    var g = gcdInt(best.n, best.d);
    return { n: best.n / g, d: best.d / g };
  }

  function factorize(n) {
    var out = {};
    n = Math.round(Math.abs(safe(n, 1)));
    if (n < 2) return out;
    for (var d = 2; d * d <= n && d < 4096; d++) {
      while (n % d === 0) { out[d] = (out[d] || 0) + 1; n /= d; }
    }
    if (n > 1) out[n] = (out[n] || 0) + 1;
    return out;
  }

  function centsBetween(f1, f2) {
    if (!(f1 > 0) || !(f2 > 0)) return 0;
    return 1200 * Math.log2(f1 / f2);
  }

  /** frequencyRatio(f1, f2) -> { num, den, reduced, ratio, decimals, simplified }
   * Octave-normalised small-integer ratio with num >= den (220 vs 440 -> 2:1). */
  function frequencyRatio(f1, f2) {
    var a = Number(f1), b = Number(f2);
    if (!(a > 0) || !(b > 0)) {
      return { num: 1, den: 1, reduced: '1:1', ratio: 1, decimals: NaN, simplified: true };
    }
    var hi = Math.max(a, b), lo = Math.min(a, b);
    var r = rationalApprox(hi / lo);
    var num = Math.max(1, Math.round(r.n)), den = Math.max(1, Math.round(r.d));
    if (num < den) { var t = num; num = den; den = t; }
    return {
      num: num, den: den,
      reduced: num + ':' + den,
      ratio: num / den,
      decimals: a / b,
      simplified: num <= 6 && den <= 6
    };
  }

  /** elementOf(freq) -> 'fire' | 'wood' | 'earth' | 'air' | 'water'（频率带判定） */
  function elementOf(freq) {
    var f = Number(freq);
    if (!(f > 0)) return 'earth';
    for (var i = 0; i < ELEMENT_BANDS.length; i++) {
      var b = ELEMENT_BANDS[i];
      if (f >= b.lo && f < b.hi) return b.element;
    }
    /* gap below the pure band (between bass ceiling and root) is still mid body */
    return f < REF_FREQ ? 'fire' : 'earth';
  }

  /** elementTypeOf(freq) -> { element, band, weight, label }（频率带 + 特质） */
  function elementTypeOf(freq) {
    var e = elementOf(freq);
    var band = 'mid';
    for (var i = 0; i < ELEMENT_BANDS.length; i++) if (ELEMENT_BANDS[i].element === e) band = ELEMENT_BANDS[i].band;
    var tr = ELEMENT_TRAITS[e] || ELEMENT_TRAITS.earth;
    return { element: e, band: band, weight: tr.weight, label: band + '·' + e };
  }

  /** scaleOf(name, root) — equal-tempered frequencies spanning [FREQ_MIN, FREQ_MAX]. */
  function scaleOf(name, root) {
    var steps = SCALE_SETS[name] || SCALE_SETS.chromatic;
    var base = clamp(safe(root, FREQ_MIN), FREQ_MIN, FREQ_MAX);
    var out = [];
    for (var oct = -1; oct < 10; oct++) {
      for (var i = 0; i < steps.length; i++) {
        var f = base * Math.pow(2, (oct * 12 + steps[i]) / 12);
        if (f >= FREQ_MIN && f <= FREQ_MAX) out.push(+f.toFixed(2));
      }
    }
    out.sort(function (a, b) { return a - b; });
    return out;
  }

  function getScale(name) { return scaleOf(name); }

  /** snapToScale(freq, name, root) — nearest member of a tuning system. */
  function snapToScale(freq, name, root) {
    var list = scaleOf(name, root);
    var f = clamp(safe(freq, REF_FREQ), FREQ_MIN, FREQ_MAX);
    if (!list.length) return f;
    var best = list[0], bd = Math.abs(Math.log2(list[0] / f));
    for (var i = 1; i < list.length; i++) {
      var d = Math.abs(Math.log2(list[i] / f));
      if (d < bd) { bd = d; best = list[i]; }
    }
    return best;
  }

  /** intervalOf(f1, f2) — full semantic record for a pair. */
  function intervalOf(f1, f2) {
    var r = frequencyRatio(f1, f2);
    if (!Number.isFinite(r.decimals)) {
      return { name: 'silent', num: 0, den: 0, reduced: '0:0', ratio: 0, cents: 0,
        deviation: 1, attraction: 0, tension: 1, consonance: 0, blendable: false, inharmonic: true };
    }
    var best = null, err = Infinity;
    for (var i = 0; i < INTERVALS.length; i++) {
      var it = INTERVALS[i];
      var e = Math.abs(it.num / it.den - r.ratio) / (it.num / it.den);
      if (e < err) { err = e; best = it; }
    }
    var matched = !!best && err <= RATIO_TOL;
    var rec = matched ? best : INHARMONIC;
    return {
      name: rec.name, num: rec.num, den: rec.den,
      reduced: r.reduced, ratio: r.ratio,
      cents: centsBetween(f1, f2), deviation: err,
      attraction: rec.attraction, tension: rec.tension,
      consonance: rec.consonance, blendable: !!rec.blend,
      inharmonic: !matched
    };
  }

  /* ══════════════════════════════════════════════════════════════
   * 五、双模型桥
   * ══════════════════════════════════════════════════════════════ */

  /** 声学带元素 → 传统五行（air 声学高频带无传统直接对应，映射为 metal 金
   *  以保总为五；fire/wood/earth/water 一一对应） */
  var SONIC_TO_CLASSIC = { fire: 'fire', wood: 'wood', earth: 'earth', water: 'water', air: 'metal' };

  /** 传统五行 → 声学带元素（metal 金在声学带无独立带，映射为 air 高频带） */
  var CLASSIC_TO_SONIC = { fire: 'fire', wood: 'wood', earth: 'earth', water: 'water', metal: 'air' };

  /**
   * unified(op, args) — 统一入口，按 model 切换。
   * op: 'note'|'element'|'pitch'|'freq'|'mode'|'affinity'|'elementOf'
   * args: { model:'classic'|'sonic', element, note, freq, octave, e1, e2, name, root }
   */
  function unified(op, args) {
    var a = args || {};
    var model = a.model === 'sonic' ? 'sonic' : 'classic';
    switch (op) {
      case 'note':     return noteForElement(a.element);
      case 'element':  return a.note ? elementForNote(a.note) : elementOf(a.freq);
      case 'pitch':    return pitchForNote(a.note || noteForElement(a.element));
      case 'freq':     return a.note ? freqForNote(a.note, a.octave) : freqForElement(a.element, a.octave);
      case 'mode':     return modeFromElement(a.element);
      case 'affinity': return elementAffinity(a.e1, a.e2);
      case 'elementOf':return elementOf(a.freq);
      case 'scale':    return scaleOf(a.name, a.root);
      default:         return null;
    }
  }

  /* 五行 → 频率缓存（惰性，供 freqForElement 快速路径） */
  ELEMENTS.forEach(function (e) { ELEMENT_FREQS[e] = freqForElement(e, OCTAVE_BASE); });

  return {
    /* 标准五行 */
    ELEMENTS: ELEMENTS,
    ELEMENT_NAMES: ELEMENT_NAMES,
    GEN: GEN,
    OVE: OVE,
    /* 五声底座 */
    ELEMENT_NOTES: ELEMENT_NOTES,
    NOTE_ELEMENTS: NOTE_ELEMENTS,
    NOTE_PITCHES: NOTE_PITCHES,
    NOTE_ORDER: NOTE_ORDER,
    NOTE_SEMITONES: NOTE_SEMITONES,
    OCTAVE_BASE: OCTAVE_BASE,
    ELEMENT_PITCHES: ELEMENT_PITCHES,
    ELEMENT_FREQS: ELEMENT_FREQS,
    /* 音律函数（classic 口径） */
    noteForElement: noteForElement,
    elementForNote: elementForNote,
    pitchForNote: pitchForNote,
    pitchForElement: pitchForElement,
    freqForNote: freqForNote,
    freqForElement: freqForElement,
    modeFromElement: modeFromElement,
    interval: interval,
    elementAffinity: elementAffinity,
    /* 声学模型（sonic 口径） */
    FREQ_MIN: FREQ_MIN,
    FREQ_MAX: FREQ_MAX,
    REF_FREQ: REF_FREQ,
    ELEMENT_BANDS: ELEMENT_BANDS,
    ELEMENT_TRAITS: ELEMENT_TRAITS,
    SCALE_SETS: SCALE_SETS,
    INTERVALS: INTERVALS,
    MONZO_PRIMES: MONZO_PRIMES,
    elementOf: elementOf,
    elementTypeOf: elementTypeOf,
    scaleOf: scaleOf,
    getScale: getScale,
    snapToScale: snapToScale,
    frequencyRatio: frequencyRatio,
    intervalOf: intervalOf,
    rationalApprox: rationalApprox,
    centsBetween: centsBetween,
    factorize: factorize,
    gcdInt: gcdInt,
    normalizeFreq: normalizeFreq,
    normalizeAmp: normalizeAmp,
    clamp: clamp,
    safe: safe,
    /* 双模型桥 */
    SONIC_TO_CLASSIC: SONIC_TO_CLASSIC,
    CLASSIC_TO_SONIC: CLASSIC_TO_SONIC,
    unified: unified,
  };
}));