#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_stats.py — 从 aihot.news_stat 聚合出站点统计数据 JSON。

产出 /var/www/aihot-v2/data/stats.json，供首页「站点统计」tab 读取。
由 systemd timer aihot-v2-build-stats.timer 每日 0:10 触发（build_v2 之后 5 min）。

数据三块：
  1. top — 累计 PV TOP 50（标题 / 累计 PV / 首末访问日 / URL / 分类）
  2. daily — 最近 30 天按天 PV 折线
  3. by_cat — 按分类（section_key）分布

零外部依赖，纯 psycopg2 + json。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

SCHEMA_DEFAULT = "aihot"
OUTPUT = "/var/www/aihot-v2/data/stats.json"


def _load_pg_env():
    """从 /etc/aihot/pg.env 兜底加载 PG 凭据（对齐 parse_access_log.py）。"""
    p = "/etc/aihot/pg.env"
    try:
        with open(p, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k.startswith("AIHOT_PG_"):
                    os.environ.setdefault(k, v)
    except OSError:
        pass


def _conn():
    import psycopg2
    dsn = os.environ.get("AIHOT_PG_DSN")
    if dsn:
        return psycopg2.connect(dsn, connect_timeout=10)
    return psycopg2.connect(
        host=os.environ.get("AIHOT_PG_HOST", "127.0.0.1"),
        port=os.environ.get("AIHOT_PG_PORT", "5432"),
        user=os.environ.get("AIHOT_PG_USER", "soulquad_user"),
        password=os.environ.get("AIHOT_PG_PASSWORD", ""),
        dbname=os.environ.get("AIHOT_PG_DATABASE", "soulquad"),
        connect_timeout=10,
    )


def _url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _iso_day(d):
    return d.strftime("%Y-%m-%d")


def build_stats(conn, schema=SCHEMA_DEFAULT, top_n=50, days=30):
    """聚合三块数据，返回 dict。"""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", schema):
        raise ValueError("illegal schema: %r" % schema)

    # 1. TOP N 累计榜（含首末访问日、分类）
    top_sql = f"""
        SELECT
            ni.url,
            ni.title,
            ni.section_key,
            SUM(ns.pv) AS pv,
            SUM(ns.click) AS clicks,
            SUM(ns.bookmark) AS saves,
            MIN(ns.day) AS first_day,
            MAX(ns.day) AS last_day
        FROM {schema}.news_stat ns
        JOIN {schema}.news_item ni ON ni.url_hash = ns.url_hash
        GROUP BY ni.url, ni.title, ni.section_key
        ORDER BY pv DESC
        LIMIT {int(top_n)}
    """
    top = []
    with conn.cursor() as cur:
        cur.execute(top_sql)
        for row in cur.fetchall():
            top.append({
                "url": row[0],
                "title": row[1],
                "cat": row[2] or "",
                "pv": int(row[3] or 0),
                "click": int(row[4] or 0),
                "save": int(row[5] or 0),
                "first": _iso_day(row[6]) if row[6] else "",
                "last": _iso_day(row[7]) if row[7] else "",
            })

    # 2. 按天 PV 折线（最近 N 天，缺天补 0）
    daily_sql = f"""
        SELECT day, SUM(pv) AS pv, COUNT(DISTINCT url_hash) AS urls
        FROM {schema}.news_stat
        WHERE day >= CURRENT_DATE - INTERVAL '{int(days)} days'
        GROUP BY day
        ORDER BY day
    """
    day_map = {}
    with conn.cursor() as cur:
        cur.execute(daily_sql)
        for row in cur.fetchall():
            day_map[_iso_day(row[0])] = {
                "pv": int(row[1] or 0),
                "urls": int(row[2] or 0),
            }

    today = datetime.date.today()
    daily = []
    for i in range(days - 1, -1, -1):
        d = _iso_day(today - datetime.timedelta(days=i))
        entry = day_map.get(d, {"pv": 0, "urls": 0})
        daily.append({"day": d, **entry})

    # 3. 按分类分布（section_key）
    cat_sql = f"""
        SELECT ni.section_key, SUM(ns.pv) AS pv, COUNT(DISTINCT ni.url_hash) AS articles
        FROM {schema}.news_stat ns
        JOIN {schema}.news_item ni ON ni.url_hash = ns.url_hash
        GROUP BY ni.section_key
        ORDER BY pv DESC
    """
    by_cat = []
    with conn.cursor() as cur:
        cur.execute(cat_sql)
        for row in cur.fetchall():
            by_cat.append({
                "key": row[0] or "",
                "pv": int(row[1] or 0),
                "articles": int(row[2] or 0),
            })

    # 4. 汇总统计（供 header KPI 用）
    total_pv = sum(x["pv"] for x in by_cat)
    total_articles = len(set((x["url"], x["title"]) for x in top)) if top else 0
    total_rows = 0
    total_days = len(daily)
    # 精确总文章数（TOP 之外可能还有）
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT COUNT(DISTINCT url_hash), COUNT(DISTINCT day)
            FROM {schema}.news_stat
        """)
        r = cur.fetchone()
        total_articles = int(r[0] or 0)
        total_days = int(r[1] or 0)

    summary = {
        "total_pv": total_pv,
        "total_articles": total_articles,
        "total_days": total_days,
        "built_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    return {
        "summary": summary,
        "top": top,
        "daily": daily,
        "by_cat": by_cat,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=OUTPUT)
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    _load_pg_env()
    schema = os.environ.get("AIHOT_PG_SCHEMA", SCHEMA_DEFAULT)

    print("构建站点统计数据 →", args.output)
    conn = _conn()
    try:
        stats = build_stats(conn, schema=schema, top_n=args.top, days=args.days)
    finally:
        conn.close()

    print("摘要：%s" % stats["summary"])
    print("TOP %d / 天 %d / 分类 %d"
          % (len(stats["top"]), len(stats["daily"]), len(stats["by_cat"])))

    if args.dry_run:
        return 0

    # 原子写：先写 tmp 再 rename
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    tmp = args.output + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, args.output)
    print("OK 写入 %s" % args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
