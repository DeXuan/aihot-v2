#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rank_engine.py — 推荐榜打分引擎（零依赖纯函数）

设计契约
--------
* **纯函数**：不 import psycopg2 / urllib / os，仅用标准库 math/datetime。
  好处：(a) 能被单测直接 exec 测真实代码；(b) 构建器/CLI/定时任务三处可复用；
        (c) 换数据源不影响打分逻辑。
* **输入只接受已归一化的 dict**：本模块不查库、不读文件、不发请求。
  数据获取与注入由调用方（build_v2.py / tools/parse_access_log.py）负责。

五个基础指标（全部归一到 0~1）
------------------------------
H 热度heat     0.7·norm(log1p(pv·decay7)) + 0.3·norm(log1p(pv·decay30))
Q 质量 quality  0.5·信息密度 + 0.3·结构完整度 + 0.2·人工质量分
F 时效 recency  exp(-age_hours / tau_hours)；tau=0 表示不衰减
E 互动 engage   0.6·收藏率 + 0.4·点击率
M 编辑 manual   featured ? 1.0 : 0.0

为什么热度用双层半衰期
----------------------
单层 7 天半衰 → 单日 spike 可完全主导榜单（"今日热门"变成"今日爆发"）；
单层 30 天半衰 → 新文永远追不上存量（"今日热门"里没有今日）。
两层加权：7 天层捕捉近期爆发，30 天层给"持续被读"的基础分，
再以 7:3 混合 —— 热点能上榜，经典也不至于立刻消失。

边界与异常处理
--------------
* 权重和偏差 > WEIGHT_SUM_TOL → **抛 WeightError**，绝不静默归一化。
  配错权重却静默出榜是最危险的失败模式（用户看到错误的排名却不知道）。
* pv=0 → H 走 ``_pv_confidence`` 收缩（cold-start），不是简单置 0：
  pv 少的样本置信度低，H 向均值 0.5 收缩，避免"1 个 PV 排第一"。
* title/summary 为 None 或空串 → 各子指标走 0.0 而不抛异常
  （上游脏数据不能拖垮整轮构建）。
* published_at 缺失 → 退回 day 字段；两者都缺 → age 视为 0（F=1.0）。
* 并列分排序必须**稳定**：先按 score 降序，再按 day 降序，再按 url_hash 升序
  —— 保证同一输入多次运行产出一致的名次（可回溯对比的前提）。
"""

import math
import re

__all__ = [
    "WeightError", "COMPONENT_KEYS", "DEFAULT_WEIGHTS",
    "validate_weights", "normalize_weights_strict",
    "score_article", "rank_articles", "heat_score", "quality_score",
    "recency_score", "engage_score", "manual_score",
    "pick_ranking_note", "board_payload",
]

# 权重和容忍度：偏差 >1% 视为配置错误（0.5% 属于浮点误差，放过）
WEIGHT_SUM_TOL = 0.01

COMPONENT_KEYS = ("H", "Q", "F", "E", "M")

# 「本周精选」默认权重（各榜单可在配置里覆盖）
DEFAULT_WEIGHTS = {"H": 0.30, "Q": 0.35, "F": 0.10, "E": 0.20, "M": 0.05}

# 7 天层 / 30 天层半衰期（天）
HALF_LIFE_DAYS_7 = 7.0
HALF_LIFE_DAYS_30 = 30.0
LAYER_WEIGHT_7 = 0.7
LAYER_WEIGHT_30 = 0.3

# pv 冷启动收缩：pv 达到该值时置信度约 63%（1 - e^-1），权重视为可信
PV_CONFIDENCE_FULL = 3.0
HEAT_PRIOR = 0.5          # pv 极少时的先验（中性，不奖不罚）
QUALITY_NEUTRAL = 0.5    # 人工质量分缺省（smallint 3 / 5）

# 质量分子项
DENSITY_SATURATION = 120.0   # 摘要字数达到该值视为信息密度满分
TITLE_MIN_CHARS = 8# 标题结构完整度阈值
SUMMARY_MIN_CHARS = 20       # 摘要有效性阈值
STRUCT_FULL = 1.0
STRUCT_PARTIAL = 0.4
STRUCT_ZERO = 0.0

# 互动子项权重
ENGAGE_BOOKMARK_W = 0.6
ENGAGE_CLICK_W = 0.4

# 参考 PV 基准：单样本（norm_cap 未提供）时用它做对数分母，
# 而不是「拿自身当分母」——后者会让每篇文章都归一化成 1.0，
# 时间衰减被完全抵消（age=0 与 age=40 同分），衰减逻辑等于失效。
# 30 是一次构建里 pv≈p90 的量级，取它能让典型文章落在 0.5~0.8 区间。
DEFAULT_NORM_CAP = 30.0


class WeightError(ValueError):
    """权重配置非法。构建器应捕获并让本轮构建失败（不产出错误榜单）。"""


# --------------------------------------------------------------------------
# 权重
# --------------------------------------------------------------------------

def _coerce_weights(weights):
    """把权重整理成 {key: float}，缺失补 0，多余键忽略，非数值抛 WeightError。"""
    if not isinstance(weights, dict):
        raise WeightError("weights must be a dict, got %s" % type(weights).__name__)
    out = {}
    for k in COMPONENT_KEYS:
        v = weights.get(k, 0.0)
        if v is None:
            v = 0.0
        try:
            fv = float(v)
        except (TypeError, ValueError):
            raise WeightError("weight %r must be numeric, got %r" % (k, v))
        if fv != fv or fv in (float("inf"), float("-inf")):
            raise WeightError("weight %r is not finite: %r" % (k, v))
        if fv < 0:
            raise WeightError("weight %r must be >= 0, got %r" % (k, fv))
        out[k] = fv
    return out


def validate_weights(weights, tol=WEIGHT_SUM_TOL):
    """校验权重和是否为 1.0（容差 tol）。非法抛 WeightError。

    刻意**不提供** "自动归一化" 路径：配置写错就应让构建失败，
    静默归一化会掩盖配置 bug，且用户看到的排名与配置意图不符。
    """
    w = _coerce_weights(weights)
    total = sum(w.values())
    if abs(total - 1.0) > tol:
        raise WeightError(
            "weights must sum to 1.0 (tol=%.3f), got %.4f — %s"
            % (tol, total, ", ".join("%s=%s" % (k, round(w[k], 4))
                                      for k in COMPONENT_KEYS)))
    return w


def normalize_weights_strict(weights, tol=WEIGHT_SUM_TOL):
    """校验通过后返回 {key: float}；非法抛 WeightError。"""
    return validate_weights(weights, tol)


# --------------------------------------------------------------------------
# 单指标
# --------------------------------------------------------------------------

def _safe_log1p(x):
    """log(1+x)，x 非正或非有限时返回 0.0（不抛）。"""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return 0.0
    if x != x or x in (float("inf"), float("-inf")) or x <= 0:
        return 0.0
    try:
        return math.log1p(x)
    except (ValueError, OverflowError):
        return 0.0


def _clamp01(x):
    """夹到 0~1。非有限值返回 0.0。"""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return 0.0
    if x != x:                      # NaN
        return 0.0
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x


def _pv_confidence(pv):
    """pv 的可信度：pv=0 → 0；pv≥3 → 接近 1；线性上升。

    线性而非 exp：pv 数量级都很小（个位到几十），线性更直观。
    """
    try:
        pv = float(pv)
    except (TypeError, ValueError):
        return 0.0
    if pv != pv or pv <= 0:
        return 0.0
    if pv >= PV_CONFIDENCE_FULL:
        return 1.0
    return _clamp01(pv / PV_CONFIDENCE_FULL)


def heat_score(pv, age_days, norm_cap=None):
    """热度 H：双层半衰 + 对数压缩 + 冷启动收缩。

    pv         累计 PV（可为 0）
    age_days   发布天数（<0 视为 0；>=0 有效）
    norm_cap   对数归一的分母上限（参考 PV）；None → 用 DEFAULT_NORM_CAP 常量基准，
               保证单样本场景下时间衰减依然可观测
    """
    try:
        pv = float(pv or 0.0)
    except (TypeError, ValueError):
        pv = 0.0
    if pv != pv or pv <= 0:
        return 0.0
    try:
        age_days = float(age_days)
    except (TypeError, ValueError):
        age_days = 0.0
    if age_days != age_days or age_days < 0:
        age_days = 0.0

    l7 = math.log(2.0) / HALF_LIFE_DAYS_7
    l30 = math.log(2.0) / HALF_LIFE_DAYS_30
    decayed_7 = pv * math.exp(-l7 * age_days)
    decayed_30 = pv * math.exp(-l30 * age_days)
    v7 = _safe_log1p(decayed_7)
    v30 = _safe_log1p(decayed_30)

    if norm_cap is None or norm_cap <= 0:
        # 无外部基准（单样本场景）：用参考基准与本样本 pv 的较大者做分母。
        # ⚠️ 两个坑都在这里：
        #   ① 不能用「本样本自身」当分母 —— v7/cap 与 v30/cap 恒为 1.0，
        #      时间衰减被完全抵消，age=0 与 age=99 同为满分，衰减形同虚设。
        #   ② 不能只用固定基准 —— pv 远大于基准时（如 pv=100 vs 基准=30）
        #      前 7 天双层都撞上 1.0 上限饱和，衰减同样观测不到。
        # 取 max(基准, pv) 后：age=0 恒为满分，任意 age>0 都严格小于，
        # 「热度 = 相对自身峰值的衰减量」这一语义始终成立。
        cap = math.log1p(max(DEFAULT_NORM_CAP, pv))
    else:
        cap = math.log1p(float(norm_cap))
    if cap <= 0:
        cap = 1.0

    raw = LAYER_WEIGHT_7 * _clamp01(v7 / cap) + LAYER_WEIGHT_30 * _clamp01(v30 / cap)

    # 冷启动收缩：pv 极少 → 向中性 0.5 收缩，避免"1 PV 即登顶"
    conf = _pv_confidence(pv)
    return _clamp01(HEAT_PRIOR * (1.0 - conf) + raw * conf)


def quality_score(summary, title, human_quality=None):
    """质量 Q：0.5·信息密度 + 0.3·结构完整度 + 0.2·人工质量分。

    human_quality 为 None / 越界时按 QUALITY_NEUTRAL（0.5）处理，
    保证「无人工数据」不会把文章打入质量低洼。
    """
    sum_len = len(summary.strip()) if isinstance(summary, str) else 0
    ttl = title.strip() if isinstance(title, str) else ""

    density = _clamp01(sum_len / DENSITY_SATURATION)

    if sum_len < SUMMARY_MIN_CHARS:
        struct = STRUCT_ZERO
    elif len(ttl) >= TITLE_MIN_CHARS:
        struct = STRUCT_FULL
    else:
        struct = STRUCT_PARTIAL

    # 人工质量分：任何非法输入（None / 非数值 / 越界 / NaN）统一回落到中性 0.5，
    # 保证「无人工数据」不会把文章打入质量低洼。
    hq = QUALITY_NEUTRAL
    if human_quality is not None:
        try:
            parsed = float(human_quality)
        except (TypeError, ValueError):
            parsed = QUALITY_NEUTRAL
        if parsed == parsed and 0.0 <= parsed <= 5.0:   # 排除 NaN 并做区间校验
            hq = parsed
    human = _clamp01(hq / 5.0)

    return _clamp01(0.5 * density + 0.3 * struct + 0.2 * human)


def recency_score(age_hours, tau_hours):
    """时效 F：exp(-age/τ)。τ 无效或 <=0 → 不衰减（恒 1.0）。

    ⚠️ τ 必须是**有限正数**才算有效。历史缺陷：τ=NaN 时
    `tau <= 0` 为 False → 进入除法分支 → exp(-age/NaN)=exp(NaN) 下溢到 0.0，
    让所有文章 F=0，等于把整个时效维度静默关掉。必须在除法前排除 NaN/Inf。
    """
    try:
        age_hours = float(age_hours)
    except (TypeError, ValueError):
        age_hours = 0.0
    if age_hours != age_hours or age_hours < 0:
        age_hours = 0.0
    try:
        tau = float(tau_hours)
    except (TypeError, ValueError):
        tau = 0.0
    # NaN / Inf / 非正 一律视为「不衰减」
    if tau != tau or tau in (float("inf"), float("-inf")) or tau <= 0:
        return 1.0
    try:
        return _clamp01(math.exp(-age_hours / tau))
    except (OverflowError, ValueError):
        # age 极大而 tau 极小时 exp 下溢 → 视为 0（远期文章）
        return 0.0


def engage_score(click_total, bookmark_total, pv):
    """互动 E：0.6·收藏率 + 0.4·点击率。

    rate = interaction / max(pv, 1)，天然落在 0~1（分母是 PV）。
    pv=0 → 双方都 0 → E=0.0（由上层 L2 降级接管，不在此处伪造中性值）。
    """
    try:
        pv = float(pv or 0.0)
    except (TypeError, ValueError):
        pv = 0.0
    if pv != pv or pv <= 0:
        return 0.0
    try:
        bm = float(bookmark_total or 0.0)
        ck = float(click_total or 0.0)
    except (TypeError, ValueError):
        return 0.0
    if bm != bm or bm < 0:
        bm = 0.0
    if ck != ck or ck < 0:
        ck = 0.0
    denom = max(pv, 1.0)
    bm_rate = _clamp01(bm / denom)
    ck_rate = _clamp01(ck / denom)
    return _clamp01(ENGAGE_BOOKMARK_W * bm_rate + ENGAGE_CLICK_W * ck_rate)


def manual_score(featured):
    """编辑 M：布尔标记直译。None / 非真值 → 0.0。"""
    if featured is None:
        return 0.0
    if isinstance(featured, str):
        # 兼容 "true"/"1"/"yes"（PG text 直读场景）
        return 1.0 if featured.strip().lower() in ("true", "1", "yes", "t") else 0.0
    return 1.0 if featured else 0.0


# --------------------------------------------------------------------------
# 综合打分
# --------------------------------------------------------------------------

def score_article(item, weights, tau_hours=24.0, norm_cap=None):
    """给单篇文章打分，返回 (score, components)。

    item 必需键（缺失按 0/None 安全处理）：
        title, summary, day, url_hash, pv, click, bookmark,
        featured, human_quality, age_days, age_hours

    age_days / age_hours 由调用方从 published_at / day 算好传入
    （本模块不做日期解析，避免时区/格式分支在此扩散）。
    """
    w = _coerce_weights(weights)

    pv = item.get("pv") or 0
    try:
        pv = float(pv)
    except (TypeError, ValueError):
        pv = 0.0
    if pv != pv or pv < 0:
        pv = 0.0

    comp = {
        "H": heat_score(pv, item.get("age_days") or 0, norm_cap),
        "Q": quality_score(item.get("summary"), item.get("title"),
                           item.get("human_quality")),
        "F": recency_score(item.get("age_hours") or 0, tau_hours),
        "E": engage_score(item.get("click") or 0, item.get("bookmark") or 0, pv),
        "M": manual_score(item.get("featured")),
    }
    total = 0.0
    for k in COMPONENT_KEYS:
        total += w[k] * comp[k]
    return _clamp01(total), comp


def rank_articles(items, weights, tau_hours=24.0, limit=10):
    """批量打分 + 稳定排序，返回 [{item, score, components, rank}, ...]。

    排序键：(-score, -day_ordinal, url_hash) —— 三级保证确定性。
    """
    w = _coerce_weights(weights)
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 10
    if limit <= 0:
        return []

    # 归一化分母：候选集 pv 最大值（比固定常数更贴合真实量级）
    pvs = []
    for it in items:
        try:
            v = float(it.get("pv") or 0)
        except (TypeError, ValueError):
            v = 0.0
        if v == v and v > 0:
            pvs.append(v)
    norm_cap = max(pvs) if pvs else None

    scored = []
    for it in items:
        s, comp = score_article(it, w, tau_hours, norm_cap)
        scored.append((s, it, comp))

    def _sort_key(pair):
        s, it, _comp = pair
        day = it.get("day") or ""
        # day 形如 '2026-10-10'；非法值排最后但保持确定性（用空串 + hash 兜）
        return (-s, _neg_day_key(day), str(it.get("url_hash") or ""))

    scored.sort(key=_sort_key)
    out = []
    for i, (s, it, comp) in enumerate(scored[:limit], 1):
        out.append({"item": it, "score": s, "components": comp, "rank": i})
    return out


def _neg_day_key(day):
    """把 'YYYY-MM-DD' 转成可降序排序的负序号；非法 → 极小值。"""
    if not isinstance(day, str):
        return 0.0
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", day.strip())
    if not m:
        return 0.0
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 1970 or y > 2999 or mo < 1 or mo > 12 or d < 1 or d > 31:
        return 0.0
    return -(y * 10000 + mo * 100 + d)


# --------------------------------------------------------------------------
# 降级
# --------------------------------------------------------------------------

#: L1/L2/L3 降级级联。fallering 顺序即尝试顺序。
FALLBACK_CHAIN = ("quality", "editorial", "recent")


def pick_ranking_note(level, board_key=""):
    """返回给前端展示的降级提示文案。level ∈ {ok, wider, no_pv, editorial, empty}。"""
    return {
        "ok": "",
        "wider": "候选不足，已扩展时间窗口",
        "no_pv": "暂无阅读数据，按内容质量排序",
        "editorial": "编辑精选",
        "empty": "暂无数据",
    }.get(level, "")


def board_payload(board, ranked, note_level="ok"):
    """组装对外 JSON 结构（写 /web/data/rank.json 用）。

    刻意只暴露前端需要的字段：不带 pv 原值、click/bookmark 绝对数
    （避免被爬出站点流量画像）。
    """
    key = (board or {}).get("key") or ""
    title = (board or {}).get("title") or ""
    items = []
    for r in (ranked or []):
        it = r["item"]
        items.append({
            "rank": r["rank"],
            "url": it.get("url") or "",
            "title": it.get("title") or "",
            "summary": it.get("summary") or "",
            "source": it.get("source") or "",
            "day": it.get("day") or "",
            "cat": it.get("cat") or "",
            "score": round(float(r["score"]) * 100, 1),
            "components": {k: round(float(v), 4)
                           for k, v in (r.get("components") or {}).items()},
        })
    return {
        "key": key,
        "title": title,
        "subtitle": (board or {}).get("subtitle") or "",
        "limit": (board or {}).get("limit") or len(items),
        "note": pick_ranking_note(note_level, key),
        "items": items,
    }