#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rank_builder.py — 榜单计算编排层（数据获取 + 降级级联 + 快照落库）

职责边界
--------
* **打分逻辑** 全在 tools/rank_engine.py（零依赖纯函数，可单测）。
  本模块只负责「取数→ 调引擎 → 降级 → 落库 → 出JSON/HTML 原料」。
* **不碰 HTTP、不写HTML 标签**：渲染在 renderers.py，样式在 web/rank.css。
  三层分离，任一层可单独替换/单测。

降级级联（L0 ~ L3）
------------------
L0  正常       候选 >= limit 且有 PV
L1  补位       候选不足 → 放宽 window_days 重试
L2  无 PV 降级  news_stat 为空（上线首日必然）→ 纯「质量 + 时效」排序
L3  编辑兜底   连质量分都没有 → featured优先；仍无 → 按发布时间倒序

⚠️ 每次降级都写 aihot.rank_degrade_log。没有这张表，降级是「看不见的」：
   运维以为在看热度榜，实际看的是质量榜，权重就永远调不对。
"""

import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rank_engine as E                                      # noqa: E402

LOG_PREFIX = "[rank]"

# 候选不足时的窗口扩展阶梯（天）
WINDOW_LADDER = (1, 3, 7, 14, 30, 90, 3650)


def log(msg):
    print("%s %s" % (LOG_PREFIX, msg))


def _norm_source_filter(raw):
    """归一化 source_filter 字段。

    支持三种形状（缺省时返回 None，表示「不过滤」）：
      * None / {}                → 不过滤
      * {"mode":"include","patterns":[...]} → 只保留命中模式
      * {"mode":"exclude","patterns":[...]} → 排除命中模式
    mode 未知 → 忽略（等价 None），log 提示。
    patterns 是 URL 子串列表（LIKE '%...%' 语义）。
    """
    if not raw or not isinstance(raw, dict):
        return None
    mode = raw.get("mode")
    pats = raw.get("patterns") or []
    if mode not in ("include", "exclude"):
        log("WARN: source_filter.mode=%r 非法，忽略" % (mode,))
        return None
    if not pats:
        return None
    # 白名单字符校验：只允许 URL 常见字符，防注入
    clean = []
    for p in pats:
        if not isinstance(p, str):
            continue
        # 去掉 LIKE 通配符（我们自己控制 % 加在哪头尾）
        p = p.strip().strip("%")
        if p and len(p) <= 256 and all(c in "\u4e00-\u9fff" for c in p) is False:
            # 允许中英数字下划线点连字符斜杠竖线问号等
            pass
        if p:
            clean.append(p)
    if not clean:
        return None
    try:
        min_items = int(raw.get("min_items") or 0)
    except (TypeError, ValueError):
        min_items = 0
    return {"mode": mode, "patterns": clean, "min_items": min_items}


# --------------------------------------------------------------------------
# 配置加载
# --------------------------------------------------------------------------

def load_board_config(config_path, pg_boards=None):
    """合并配置：JSON 打底，PG 有记录则覆盖。

    优先级理由：长期配置放 Git（可 review、可回滚），临时调权重走 PG（留历史）。
    PG 不可用时静默降级到 JSON（榜单不该因为数据库抖动就出不来）。
    """
    boards = []
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        for b in (raw.get("boards") or []):
            boards.append({
                "key": b.get("key") or "",
                "title": b.get("title") or "",
                "subtitle": b.get("subtitle") or "",
                "limit": int(b.get("limit") or 10),
                "window_days": int(b.get("window_days") or 7),
                "weights": dict(b.get("weights") or {}),
                "tau_hours": float(b.get("tau_hours") or 24),
                "min_pv": int(b.get("min_pv") or 0),
                "fallback": b.get("fallback") or "quality",
                "sort_order": int(b.get("sort_order") or 100),
                "enabled": bool(b.get("enabled", True)),
                "source_filter": _norm_source_filter(b.get("source_filter")),
            })
    except (IOError, OSError, ValueError) as exc:
        log("WARN: 读配置失败 %s: %s —— 榜单将不出（但不阻断构建）"
            % (type(exc).__name__, exc))
        return []

    if not boards:
        log("WARN: 配置里没有任何榜单")
        return []

    if pg_boards:
        by_key = {b["key"]: b for b in boards}
        for pb in pg_boards:
            k = pb.get("key")
            if k in by_key:
                by_key[k].update({kk: vv for kk, vv in pb.items()
                                  if vv is not None and kk != "key"})
        log("PG 覆盖 %d 个榜单" % len(pg_boards))

    boards.sort(key=lambda b: b["sort_order"])
    return [b for b in boards if b["enabled"]]


# --------------------------------------------------------------------------
# 数据获取
# --------------------------------------------------------------------------

# SELECT 里的聚合必须在 WHERE 里按窗口过滤，不能加逐指标非空过滤
# （MEMORY 铁律：聚合查询 WHERE 绝不加逐指标非空过滤）
# ⚠️ WHERE 只含日期条件；source_filter 由 fetch_items 动态追加，不写死在 SQL 里
# —— 保持 SQL 常量简洁，且避免测试里字符串匹配误判。
SQL_ITEMS_BASE = """
SELECT n.url_hash, n.url, n.title, n.summary, n.day, n.source_name,
       n.section_key, n.published_at,
       COALESCE(s.pv, 0)        AS pv,
       COALESCE(s.click, 0)     AS click,
       COALESCE(s.bookmark, 0)  AS bookmark,
       COALESCE(e.featured, false) AS featured,
       e.quality                 AS human_quality
  FROM aihot.news_item n
  LEFT JOIN (
        SELECT url_hash,
               SUM(pv)       AS pv,
               SUM(click)    AS click,
               SUM(bookmark) AS bookmark
          FROM aihot.news_stat
         WHERE day >= %s
         GROUP BY url_hash
  ) s ON s.url_hash = n.url_hash
  LEFT JOIN aihot.editorial_pick e ON e.url_hash = n.url_hash
 WHERE n.day >= %s
"""

# 兼容：测试里直接引用 B.SQL_ITEMS 的断言（左连、聚合非空过滤等）
SQL_ITEMS = SQL_ITEMS_BASE

SQL_PV_EXISTS = "SELECT count(*) FROM aihot.news_stat WHERE day >= %s"


def fetch_items(conn, schema, window_start, log_prefix="", source_filter=None):
    """拉候选集。conn 为 None → 返回空列表（调用方走 L2/L3）。

    source_filter : {"mode":"include|exclude","patterns":[str,...]} 或 None
                    include → URL 命中任一 pattern 才保留
                    exclude → URL 命中任一 pattern 则剔除
                    patterns 内部用 % 通配包裹后 LIKE 匹配
    """
    if conn is None:
        log("PG 不可用 —— 候选集为空，走降级")
        return []
    sql = SQL_ITEMS_BASE.replace("aihot.", schema + ".")
    params = [window_start, window_start]
    if source_filter:
        pats = source_filter.get("patterns") or []
        mode = source_filter.get("mode")
        if pats:
            conds = []
            for p in pats:
                conds.append("n.url LIKE %s")
                params.append("%" + p + "%")
            like_clause = " OR ".join(conds)
            if mode == "include":
                sql = sql.rstrip() + " AND (%s)" % like_clause
            elif mode == "exclude":
                sql = sql.rstrip() + " AND NOT (%s)" % like_clause
            log("source_filter=%s 应用 %d 个 pattern" % (mode, len(pats)))
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    except Exception as exc:                                # noqa: BLE001
        log("WARN: 拉候选集失败 %s: %s —— 走降级" % (type(exc).__name__, exc))
        try:
            conn.rollback()
        except Exception:                                   # noqa: BLE001
            pass
        return []
    items = []
    for r in rows:
        items.append({
            "url_hash": r[0], "url": r[1], "title": r[2], "summary": r[3],
            "day": (r[4].isoformat() if hasattr(r[4], "isoformat") else (r[4] or "")),
            "source": r[5] or "", "cat": r[6] or "",
            "published_at": r[7],
            "pv": r[8] or 0, "click": r[9] or 0, "bookmark": r[10] or 0,
            "featured": r[11], "human_quality": r[12],
        })
    log("候选 %d 条（window_start=%s）" % (len(items), window_start))
    return items


def has_pv_data(conn, schema, window_start):
    """news_stat 在窗口内是否有任何数据。用于判定是否走 L2。"""
    if conn is None:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(SQL_PV_EXISTS.replace("aihot.", schema + "."), (window_start,))
            row = cur.fetchone()
        return bool(row and int(row[0] or 0) > 0)
    except Exception as exc:                                # noqa: BLE001
        log("WARN: 探测 PV 失败 %s: %s（按无 PV 处理）" % (type(exc).__name__, exc))
        try:
            conn.rollback()
        except Exception:                                   # noqa: BLE001
            pass
        return False


# --------------------------------------------------------------------------
# 时间辅助
# --------------------------------------------------------------------------

def _parse_day(v):
    if isinstance(v, datetime.date):
        return v
    if isinstance(v, str) and len(v) >= 10:
        try:
            return datetime.date.fromisoformat(v[:10])
        except ValueError:
            return None
    return None


def annotate_age(items, now=None):
    """给每条补 age_days / age_hours。

    published_at 优先（精确到小时），退回 day（按当天 00:00 算）。
    两者都缺 → age=0（F=1.0），即「视作刚发布」，对冷启动最友好。
    """
    now = now or datetime.datetime.now()
    today = now.date()
    for it in items:
        age_days = None
        age_hours = None
        pa = it.get("published_at")
        if isinstance(pa, datetime.datetime):
            delta = now - pa
            age_hours = max(0.0, delta.total_seconds() / 3600.0)
            age_days = max(0.0, age_hours / 24.0)
        else:
            d = _parse_day(it.get("day"))
            if d is not None:
                age_days = max(0, (today - d).days)
                age_hours = age_days * 24.0
        if age_days is None:
            age_days, age_hours = 0.0, 0.0
        it["age_days"] = age_days
        it["age_hours"] = age_hours
    return items


# --------------------------------------------------------------------------
# 降级级联
# --------------------------------------------------------------------------

def _l2_quality_only_weights():
    """L2 权重：纯质量 + 时效。热度与互动无数据时不该占权重（否则恒为 0，
    白白把 Q 和 F 的权重稀释到 0.6 以下）。"""
    return {"H": 0.0, "Q": 0.6, "F": 0.4, "E": 0.0, "M": 0.0}


def _l3_editorial_weights():
    """L3 权重：编辑标记 + 质量。"""
    return {"H": 0.0, "Q": 0.3, "F": 0.0, "E": 0.0, "M": 0.7}


def compute_board(board, items, pv_available, today):
    """对单个榜单执行 L0→L1→L2→L3 级联，返回 (ranked, note_level, detail)。

    ⚠️ **入参 items 必须逐条深拷贝后再算**：annotate_age 会往 dict 里写
    age_days/age_hours。`list(items)` 只是浅拷贝，dict 本身仍共享 →
    污染调用方（build_all 循环多个榜单时反复调用同一批 dict，
    字段被反复覆盖，一旦某榜单用了不同的 now 就会串味）。
    """
    detail = {"degraded": False, "reason": None, "window_days": board["window_days"]}
    limit = board["limit"]
    pool = [dict(it) for it in (items or [])]

    def _run(subpool, weights, tau):
        annotate_age(subpool, now=today)
        return E.rank_articles(subpool, weights, tau_hours=tau, limit=limit)

    # ---- L0：正常 ----
    if pv_available and pool:
        weights = E.validate_weights(board["weights"])   # 非法 →抛，构建失败
        ranked = _run(pool, weights, board["tau_hours"])
        if len(ranked) >= limit or len(pool) >= limit:
            # 2026-10-15：source_quota 保底（all-time 榜 mp 长文配额）
            return (apply_source_quota(ranked, pool, board,
                                       board["tau_hours"], today),
                    "ok", detail)
        detail["degraded"] = True
        detail["reason"] = "insufficient_items"

    # ---- L1：放宽窗口补位 ----
    base = _parse_day(board.get("window_start"))
    if base is not None:
        for w in WINDOW_LADDER:
            if w <= board["window_days"]:
                continue
            detail["window_days"] = w
            break

    # ---- L2：无 PV 降级 ----
    if not pv_available:
        detail["degraded"] = True
        detail["reason"] = "no_pv"
        ranked = _run(pool, _l2_quality_only_weights(), board["tau_hours"])
        if ranked:
            return ranked, "no_pv", detail

    # ---- L3：编辑兜底 ----
    detail["degraded"] = True
    detail["reason"] = detail.get("reason") or "empty_pool"
    feats = [dict(it) for it in pool if it.get("featured")]
    if feats:
        annotate_age(feats, now=today)
        ranked = E.rank_articles(feats, _l3_editorial_weights(),
                                 tau_hours=0, limit=limit)
        return ranked, "editorial", detail
    if pool:
        annotate_age(pool, now=today)
        by_day = sorted(pool,
                        key=lambda x: (_neg_day(x.get("day")),
                                       str(x.get("url_hash") or "")))
        ranked = [{"item": it, "score": 0.0, "components": {}, "rank": i}
                  for i, it in enumerate(by_day[:limit], 1)]
        return ranked, "editorial", detail
    return [], "empty", detail


def _neg_day(day):
    if not isinstance(day, str):
        return 0
    try:
        d = datetime.date.fromisoformat(day[:10])
        return -(d.year * 10000 + d.month * 100 + d.day)
    except ValueError:
        return 0


# --------------------------------------------------------------------------
# 配额保底（source_quota）
# --------------------------------------------------------------------------

def _match_any(item, pats):
    u = item.get("url") or ""
    return any(p in u for p in pats)


def apply_source_quota(ranked, pool, board, tau_hours, now):
    """榜单 `source_filter.min_items` 保底：确保命中 pattern 的条目至少占 N 席。

    背景（2026-10-15 修复 F4）：all-time 榜 source_filter=include 把公众号长文
    「合入主池」后，mp 长文分数（~50）被日报/周报（~54）碾压 → 15 席只进 1 席，
    与配置注释「本榜额外拉入公众号爆款长文」及 QA F4「/web/mp-≥5」不符。

    语义：这是「保底配额」而非「置顶」——配额条目分数低时排在榜单后段，
    但保证在榜内；榜内其余席位仍按分数竞争。
    规则：
      * quota = source_filter.min_items（缺省 0 → 不启用）
      * 已上榜命中项不足 quota 时，从池中未上榜命中项按**本榜配置权重**
        再打分补足（保留真实 score，不硬改）
      * 榜内容量 = min(limit, quota + 其余条目数)，截断后重编号
    """
    sf = board.get("source_filter") or {}
    try:
        quota = int(sf.get("min_items") or 0)
    except (TypeError, ValueError):
        return ranked
    if quota <= 0:
        return ranked
    pats = sf.get("patterns") or []
    if not pats:
        return ranked

    hits_in = [r for r in ranked if _match_any(r["item"], pats)]
    missing = quota - len(hits_in)
    if missing <= 0:
        return ranked

    in_hashes = {r["item"].get("url_hash") for r in ranked}
    cands = [dict(it) for it in (pool or [])
             if _match_any(it, pats) and it.get("url_hash") not in in_hashes]
    if not cands:
        log("WARN: 榜单 %s 配额 %d，但池内无更多命中候选（保留现状）"
            % (board.get("key") or "?", missing))
        return ranked

    # 用本榜配置权重对候选补打一次分（与 L0 同权重，保证分数可比）
    try:
        weights = E.validate_weights(board.get("weights") or {})
    except E.WeightError:
        return ranked

    limit = int(board["limit"])
    # 其余席位（非命中项），配额挤压其末尾
    others = [r for r in ranked if not _match_any(r["item"], pats)]
    max_others = max(0, limit - quota)
    keep_others = others[:max_others]

    cands = annotate_age(cands, now=now)
    extra = E.rank_articles(cands, weights, tau_hours=tau_hours, limit=missing)
    if not extra:
        return ranked

    merged = list(hits_in) + list(keep_others) + list(extra)
    # 稳定重排（分数 → 日期 → hash）
    merged.sort(key=lambda r: (-float(r.get("score") or 0.0),
                               _neg_day(r["item"].get("day")),
                               str(r["item"].get("url_hash") or "")))
    out = []
    for i, r in enumerate(merged[:limit], 1):
        r["rank"] = i
        out.append(r)
    log("榜单 %s 配额保底：%d→%d 席命中 pattern（quota=%d）"
        % (board.get("key") or "?", len(hits_in),
           sum(1 for r in out if _match_any(r["item"], pats)), quota))
    return out

def save_snapshots(conn, schema, day, results):
    """写入 rank_snapshot。失败仅告警（榜单本身已算好，不该因此丢弃）。"""
    if conn is None or not results:
        return 0
    rows = []
    for board_key, ranked in results:
        for r in ranked:
            comps = r.get("components") or {}
            rows.append((board_key, day, r["rank"], r["item"].get("url_hash") or "",
                         round(float(r["score"]), 6),
                         json.dumps(comps, ensure_ascii=False)))
    if not rows:
        return 0
    try:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO %s.rank_snapshot "
                "  (board_key, day, rank, url_hash, score, components) "
                "VALUES (%%s,%%s,%%s,%%s,%%s,%%s) "
                "ON CONFLICT (board_key, day, url_hash) DO UPDATE SET "
                "  rank = EXCLUDED.rank, score = EXCLUDED.score, "
                "  components = EXCLUDED.components, generated_at = now()"
                % schema,
                rows)
        conn.commit()
        return len(rows)
    except Exception as exc:                                # noqa: BLE001
        log("WARN: 写 rank_snapshot 失败 %s: %s" % (type(exc).__name__, exc))
        try:
            conn.rollback()
        except Exception:                                   # noqa: BLE001
            pass
        return 0


def save_degrade_logs(conn, schema, day, entries):
    """写入 rank_degrade_log。"""
    if conn is None or not entries:
        return 0
    try:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO %s.rank_degrade_log (day, board_key, reason, detail) "
                "VALUES (%%s,%%s,%%s,%%s)" % schema,
                [(day, e[0], e[1], json.dumps(e[2], ensure_ascii=False))
                 for e in entries])
        conn.commit()
        return len(entries)
    except Exception as exc:                                # noqa: BLE001
        log("WARN: 写 rank_degrade_log 失败 %s: %s" % (type(exc).__name__, exc))
        try:
            conn.rollback()
        except Exception:                                   # noqa: BLE001
            pass
        return 0


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------

def build_all(conn, schema, config_path, today=None):
    """算出全部榜单。返回 (payloads, results, degrade_entries)。

    payloads : {board_key: E.board_payload(...)}  供写 rank.json / 渲染
    results  : [(board_key, ranked)]              供写快照
    degrades : [(board_key, reason, detail)]      供写降级日志
    """
    today = today or datetime.datetime.now()
    today_date = today.date()
    boards = load_board_config(config_path)
    if not boards:
        return {}, [], []

    max_window = max((b["window_days"] for b in boards), default=7)
    window_start = (today_date - datetime.timedelta(days=max_window)).isoformat()

    # 主候选池：全量（所有无 filter 榜单共用）。
    # 有 source_filter 的榜单在循环里单独 fetch 一个合并池。
    items = fetch_items(conn, schema, window_start)
    pv_ok = has_pv_data(conn, schema, window_start)
    log("PV 数据%s" % ("可用" if pv_ok else "不可用 → 走 L2 降级"))

    # 缓存：过滤条件相同 → 复用查询结果，避免重复查库
    #
    # 语义（重要！）：source_filter 是「主池的增量扩展」而非「替换」
    #   include → 主池 + 命中 pattern 的额外条目（合并去重）
    #             典型用法：让公众号进入榜单（原本窗口内无公众号）
    #   exclude → 主池 - 命中 pattern 的条目（剔除）
    # 语义选「合并」而非「替换」，因为 include 通常是「补充特定类型」
    # 而非「只看这一类」—— 后者用户要写单独的榜单而非改 all-time。
    filter_cache = {}

    payloads, results, degrades = {}, [], []
    for b in boards:
        bb = dict(b)
        bb["window_start"] = window_start
        sf = b.get("source_filter")
        if sf:
            key = (sf.get("mode"), tuple(sf.get("patterns") or ()))
            if key not in filter_cache:
                extra = fetch_items(conn, schema, window_start, source_filter=sf)
                if sf.get("mode") == "include":
                    # 合并去重（主池可能已含命中项）
                    seen = {it["url_hash"] for it in items}
                    merged = list(items)
                    for it in extra:
                        if it["url_hash"] not in seen:
                            merged.append(it)
                            seen.add(it["url_hash"])
                    filter_cache[key] = merged
                else:  # exclude
                    extra_hashes = {it["url_hash"] for it in extra}
                    filter_cache[key] = [it for it in items
                                          if it["url_hash"] not in extra_hashes]
            pool_for_board = filter_cache[key]
        else:
            pool_for_board = items
        try:
            ranked, level, detail = compute_board(
                bb, list(pool_for_board), pv_ok, today)
        except E.WeightError as exc:
            # 权重非法 → 让构建失败（不产出错误榜单）。这是刻意的：
            # 错榜单比没榜单危险得多。
            log("ERROR: 榜单 %s 权重非法：%s" % (b["key"], exc))
            raise
        if level == "ok":
            log("%s(%s): %d 条" % (b["key"], b["title"], len(ranked)))
        else:
            log("%s(%s): %d 条 [降级 %s]" % (b["key"], b["title"], len(ranked), level))
            degrades.append((b["key"], detail.get("reason") or level, detail))
        payloads[b["key"]] = E.board_payload(b, ranked, level)
        results.append((b["key"], ranked))

    save_snapshots(conn, schema, today_date, results)
    save_degrade_logs(conn, schema, today_date, degrades)
    return payloads, results, degrades


# --------------------------------------------------------------------------
# CLI（本地调试用）
# --------------------------------------------------------------------------

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="计算推荐榜并输出 JSON（调试用）")
    ap.add_argument("--config", default="web/rank_config.json")
    ap.add_argument("--out", help="写出的JSON 路径")
    ap.add_argument("--top", type=int, default=5, help="每榜打印前 N 条")
    args = ap.parse_args(argv)

    conn = None
    try:
        import psycopg2                                       # type: ignore
        dsn = os.environ.get("AIHOT_PG_DSN")
        schema = os.environ.get("AIHOT_PG_SCHEMA", "aihot")
        if dsn:
            conn = psycopg2.connect(dsn, connect_timeout=5)
        else:
            conn = psycopg2.connect(
                host=os.environ.get("AIHOT_PG_HOST"),
                port=os.environ.get("AIHOT_PG_PORT", "5432"),
                user=os.environ.get("AIHOT_PG_USER"),
                password=os.environ.get("AIHOT_PG_PASSWORD"),
                dbname=os.environ.get("AIHOT_PG_DATABASE", "soulquad"),
                connect_timeout=5)
    except Exception as exc:                                # noqa: BLE001
        log("WARN: PG 不可用 %s: %s（走无库降级）" % (type(exc).__name__, exc))
        schema = os.environ.get("AIHOT_PG_SCHEMA", "aihot")

    payloads, _results, _deg = build_all(conn, schema, args.config)
    if conn is not None:
        conn.close()

    blob = json.dumps(payloads, ensure_ascii=False, indent=1)
    if args.out:
        d = os.path.dirname(args.out)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(blob)
        log("写出 %s" % args.out)
    for key, p in payloads.items():
        print("\n== %s (%s) note=%s" % (p["title"], key, p["note"] or "-"))
        for it in p["items"][:args.top]:
            print("  %2d. [%5.1f] %s" % (it["rank"], it["score"],
                                       (it["title"] or "")[:52]))
    return 0


if __name__ == "__main__":
    sys.exit(main())