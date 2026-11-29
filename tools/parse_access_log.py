#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""parse_access_log.py — nginx access_log → aihot.news_stat（PV 采集）

为什么离线解析日志而不是 JS beacon
-----------------------------------
1. 站点是纯静态（nginx alias + try_files），beacon 需要新增接收端服务，
   引入新故障点；而日志本来就在记，零新增采集成本。
2. beacon 会被adblock /浏览器隐私模式拦，丢失率高且不可恢复。
3. 日志含真实 PV（含爬虫），过滤 UA 规则比事后补采容易。

运行方式
--------
    python3 tools/parse_access_log.py --dry-run          # 只统计不入库
    python3 tools/parse_access_log.py                    # 入库（默认昨天）
    python3 tools/parse_access_log.py --day 2026-10-08   # 指定日期

幂等性
------
UPSERT (url_hash, day) ON CONFLICT DO UPDATE SET pv = news_stat.pv + EXCLUDED.pv
→ **同一天重复跑会累加**，所以调度器必须保证一天只跑一次。
需要重跑某天时先手动清零：
    psql -d soulquad -c "DELETE FROM aihot.news_stat WHERE day='2026-10-08';"

健壮性（对齐 MEMORY「解析型管线静默失败」铁律）
----------------------------------------------
日志文件可能：不存在 / 被 logrotate 改名 / 是 GBK / 单行超长 / 行数上千万。
本脚本的判据是**「读到行 >0 但入库 0 条」= 失败**（不是「脚本退出码 0」）。
"""

import argparse
import collections
import datetime
import gzip
import hashlib
import io
import os
import re
import sys


def _load_pg_env():
    """从 /etc/aihot/pg.env 兜底加载 PG 凭据。

    用 setdefault 保证：手工跑时已 export 的变量优先，不被 pg.env 覆盖；
    systemd EnvironmentFile 因 ! 转义失效时，从这里读到完整密码。
    幂等，可多次调用。
    """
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
        # pg.env 不存在时静默失败 —— 保留原本从 systemd 拿 env 的路径
        pass

DEFAULT_LOG = "/var/log/nginx/aihot-v2.log"

# --------------------------------------------------------------------------
# 日志行解析
# --------------------------------------------------------------------------
# nginx 日志格式支持：
#   1) combined/default 格式（含双引号）：1.2.3.4 - [08/Oct/2026:14:22:31 +0800] "GET /web/xx HTTP/2.0" 200 ...
#   2) visitor 管道格式（无引号）：117.186.5.66|2026-10-10T00:03:29+08:00|GET /web/ HTTP/2.0|200|96269|...|Mozilla/5.0 ...
# ⚠️ 生产 aihot-v2 用 visitor 管道格式，不能假设引号或字段顺序。
REQ_RE = re.compile(r'"(?:GET|POST|HEAD)\s+(\S+)[^"]*"\s+(\d{3})')
# 管道格式：字段以 | 分隔，请求行在第 3 段（idx=2），状态码在第 4 段（idx=3）
REQ_PIPE_RE = re.compile(r"^\S+\|\S+\|\s*(?:GET|POST|HEAD)\s+(\S+)\s+[^\|]*\|(\d{3})\|")
# 引号段提取（仅 combined 格式用；UA 恒为最后一段）
QUOTED_RE = re.compile(r'"([^"]*)"')

MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
          "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
TS_RE = re.compile(r"\[(\d{2})/([A-Za-z]{3})/(\d{4}):")
# 管道格式的时间戳：ISO 8601，如 2026-10-10T00:03:29+08:00
TS_PIPE_RE = re.compile(r"\|(\d{4})-(\d{2})-(\d{2})T")

# --------------------------------------------------------------------------
# URL 归一化（与 build_v2.pg_ingest 的 norm() 保持一致）
# --------------------------------------------------------------------------
STRIP_PARAMS = frozenset(("utm_source", "utm_medium", "utm_campaign",
                           "utm_term", "utm_content", "from", "sn"))


def normalize_url(u):
    """去 utm_* 参数、scheme/host 小写、去掉末尾 /。失败时原样返回。"""
    try:
        from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
        p = urlsplit(u)
        q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if k not in STRIP_PARAMS]
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
    except Exception:                                          # noqa: BLE001
        return u


def url_hash(u):
    return hashlib.sha256(normalize_url(u).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# 机器人过滤
# --------------------------------------------------------------------------
# ⚠️ UA 匹配一律走**子串**，不用正则：UA 字符串格式千奇百怪，
#   正则写错一个转义就会漏过滤或误杀。
BOT_MARKERS = (
    "bot", "crawl", "spider", "slurp", "curl", "wget", "python-requests",
    "httpclient", "scrapy", "headlesschrome", "lighthouse", "monitor",
    "uptime", "pingdom", "ahrefs", "semrush", "mj12", "dotbot", "petalbot",
    "baiduspider", "yandex", "applebot", "facebookexternalhit", "feedfetcher",
    "axios", "okhttp", "go-http-client", "java/", "node-fetch", "postmanruntime",
)
# 静态资源不计入 PV（用户不会"读"一个 css）
SKIP_EXT = (".css", ".js", ".json", ".png", ".jpg", ".jpeg", ".gif", ".svg",
            ".webp", ".ico", ".woff", ".woff2", ".ttf", ".map", ".xml", ".txt")


def is_bot(ua):
    """单个字符串是否是机器人 UA。空 UA 视为机器人（正常浏览器都带 UA）。"""
    if not ua:
        return True
    low = ua.lower()
    return any(m in low for m in BOT_MARKERS)


def line_is_bot(line):
    """判断一条日志是否为机器人流量。

    支持两种格式：
    - 双引号 combined：字段用双引号包裹，UA 位置不固定（nginx 各 log_format
      惯例不同），需扫描所有引号段：任一段命中 bot 关键词即判爬虫；
      任一段含 Mozilla/ 即判真人（真人流量一定带 Mozilla/）。
    - 管道 visitor：字段以 | 分隔，UA 恒为最后一段，只判末段。

    保守原则：无 UA 时判为爬虫。
    """
    if '"' in line:
        segs = QUOTED_RE.findall(line)
        if segs:
            # 跳过第 0 段（请求行），只看 UA/referer 段
            fields = segs[1:] or segs
            for s in fields:
                if "mozilla/" in s.lower():
                    return False
            for s in fields:
                if is_bot(s):
                    return True
            return True
    if "|" in line:
        parts = line.split("|")
        if len(parts) >= 2:
            ua = parts[-1].strip()
            return _ua_judge(ua)
    return True


def _ua_judge(ua):
    """给定 UA 字符串，判断是否为真人流量（管道格式专用）。"""
    if not ua:
        return True
    low = ua.lower()
    if "mozilla/" in low:
        return False
    return is_bot(ua)


def should_count(path, status):
    """只统计「内容页 HTML 且 200」。"""
    if status != 200:
        return False
    p = path.split("?")[0]
    if not p.startswith("/web/"):
        return False
    if p.endswith(SKIP_EXT):
        return False
    # 首页 /web/ 与 /web 都算（两者的 html 路径不同但同内容）
    return True


# --------------------------------------------------------------------------
# 日志读取
# --------------------------------------------------------------------------

def _open_maybe_gzip(path):
    """按 .gz 后缀自动选 gzip / 纯文本；编码宽容（本地化站点常见 GBK）。"""
    if path.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return io.open(path, "r", encoding="utf-8", errors="replace")


def _sniff_first_date(path):
    """读文件首行，返回首行里的日期 'YYYY-MM-DD'；读不到返回 None。

    支持该站点两种日志格式：
    - 管道格式：`IP|2026-10-15T00:00:01+08:00|GET ...`
    - combined 格式：`... [14/Oct/2026:00:00:01 +0800] ...`
    只取首个非空行的首个可解析日期。
    """
    try:
        if path.endswith(".gz"):
            fh = gzip.open(path, "rt", encoding="utf-8", errors="replace")
        else:
            fh = io.open(path, "r", encoding="utf-8", errors="replace")
        with fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                m = re.search(r"\|(\d{4})-(\d{2})-(\d{2})T", line)
                if m:
                    return "%s-%s-%s" % (m.group(1), m.group(2), m.group(3))
                tm = re.search(r"\[(\d{2})/([A-Za-z]{3})/(\d{4}):", line)
                if tm:
                    MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5,
                              "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9,
                              "Oct": 10, "Nov": 11, "Dec": 12}
                    mon = MONTHS.get(tm.group(2), 0)
                    if mon:
                        return "%s-%02d-%s" % (tm.group(3), mon, tm.group(1))
                return None
    except Exception:                                          # noqa: BLE001
        return None
    return None


def resolve_log_path(day, explicit=None):
    """定位某天的日志文件。

    logrotate 会把旧日志命名：主日志=当天、.1=昨天(未压缩)、.2.gz~.14.gz=更早(已压缩)，另兼容横线式日期；
    候选全量枚举后用首行日期嗅探精确匹配（只试固定几个候选，回填历史日必漏）

    🔴 2026-10-15 修复：候选文件不一定属于目标天（主日志永远是「今天」）。
    旧实现看到 `os.path.exists` 就返回 → 昨天/前天的数据全被日期过滤丢弃，
    表现为 `other_day=2598, matched=0` —— 被 main() 误判为「格式变了」。
    现改为**嗅探首行日期**，返回首个与目标日一致的文件。
    找不到时抛 FileNotFoundError（由调用方降级为「跳过本轮」，不写库）。
    """
    if explicit:
        if os.path.exists(explicit):
            return explicit
        raise FileNotFoundError(explicit)
    base = DEFAULT_LOG
    cands = [base]
    # logrotate 常见重命名：无压缩 .1（当天滚动） + 带日期后缀 + 压缩 .gz
    for _n in range(1, 15):
        cands.append("%s.%d" % (base, _n))
        cands.append("%s.%d.gz" % (base, _n))
    stamp = day.strftime("%Y%m%d")
    day_dashed = day.strftime("%Y-%m-%d")
    cands.append(base + "-" + stamp)
    cands.append(base + "-" + stamp + ".gz")
    cands.append(base + "-" + day_dashed)
    cands.append(base + "-" + day_dashed + ".gz")
    target = day.strftime("%Y-%m-%d")
    for c in cands:
        if not os.path.exists(c):
            continue
        d = _sniff_first_date(c)
        if d == target:
            return c
    raise FileNotFoundError(
        "log not found for %s; tried: %s" % (day, ", ".join(cands)))


def parse_log(path, target_day):
    """扫日志，返回 Counter[url_hash] → pv 次数，以及诊断统计。"""
    counter = collections.Counter()
    diag = {"lines": 0, "matched": 0, "bot": 0, "non200": 0, "skip_ext": 0,
            "other_day": 0, "no_req": 0}
    target = target_day
    with _open_maybe_gzip(path) as fh:
        for line in fh:
            diag["lines"] += 1
            # 先试双引号 combined 格式，再试管道格式
            m = REQ_RE.search(line)
            is_pipe = False
            if not m:
                m = REQ_PIPE_RE.search(line)
                is_pipe = bool(m)
            if not m:
                diag["no_req"] += 1
                continue
            path_part, status = m.group(1), int(m.group(2))
            # 时间戳解析（两种格式）
            if is_pipe:
                tm = TS_PIPE_RE.search(line)
                if tm:
                    d = datetime.date(int(tm.group(1)),
                                      int(tm.group(2)),
                                      int(tm.group(3)))
                    if target is not None and d != target:
                        diag["other_day"] += 1
                        continue
            else:
                tm = TS_RE.search(line)
                if tm and target is not None:
                    try:
                        d = datetime.date(int(tm.group(3)),
                                          MONTHS.get(tm.group(2), 1),
                                          int(tm.group(1)))
                        if d != target:
                            diag["other_day"] += 1
                            continue
                    except ValueError:
                        pass
            if status != 200:
                diag["non200"] += 1
                continue
            if line_is_bot(line):
                diag["bot"] += 1
                continue
            if not should_count(path_part, status):
                diag["skip_ext"] += 1
                continue
            counter[url_hash(path_part)] += 1
            diag["matched"] += 1
    return counter, diag


# --------------------------------------------------------------------------
# 入库
# --------------------------------------------------------------------------

def upsert_stats(counter, day, dsn_env="AIHOT_PG_DSN", source="log"):
    """写入 news_stat。返回写入行数；失败抛异常（不静默）。

    UPSERT 用 ``pv = EXCLUDED.pv``（覆盖）而非 ``pv = news_stat.pv + EXCLUDED.pv``
    （累加）：**同一天重跑必须幂等**。累加会让调试时多跑一次就把 PV 翻倍，
    而 PV 是榜单第一输入，翻倍直接改变排名 —— 这种错误极难发现。
    真正需要累加的场景（跨多个日志分片）由调用方先合并 counter。
    """
    if not counter:
        return 0
    import psycopg2                                       # type: ignore

    def _conn():
        _load_pg_env()
        dsn = os.environ.get(dsn_env)
        if dsn:
            return psycopg2.connect(dsn, connect_timeout=10)
        return psycopg2.connect(
            host=os.environ.get("AIHOT_PG_HOST"),
            port=os.environ.get("AIHOT_PG_PORT", "5432"),
            user=os.environ.get("AIHOT_PG_USER"),
            password=os.environ.get("AIHOT_PG_PASSWORD"),
            dbname=os.environ.get("AIHOT_PG_DATABASE", "soulquad"),
            connect_timeout=10)

    schema = os.environ.get("AIHOT_PG_SCHEMA", "aihot")
    # 校验 schema 只允许字母数字下划线，避免 SQL 注入
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", schema):
        raise ValueError("illegal schema name: %r" % (schema,))
    conn = _conn()
    try:
        with conn.cursor() as cur:
            rows = [(h, day, n, 0, 0, source) for h, n in counter.items()]
            # ⚠️ 表名必须字符串拼接（psycopg2 不支持 %s 拼标识符）；
            # 列占位符全部走 params 传参。schema 已正则校验，安全。
            sql = (
                "INSERT INTO {schema}.news_stat "
                "  (url_hash, day, pv, click, bookmark, source) "
                "VALUES (%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (url_hash, day) DO UPDATE SET "
                "  pv = EXCLUDED.pv, source = EXCLUDED.source, "
                "  updated_at = now()"
            ).format(schema=schema)
            cur.executemany(sql, rows)
        conn.commit()
        return len(rows)
    finally:
        conn.close()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="解析 nginx 日志写入 news_stat")
    ap.add_argument("--day", help="统计哪一天（YYYY-MM-DD），默认昨天")
    ap.add_argument("--log", help="日志路径，默认 /var/log/nginx/aihot-v2.log")
    ap.add_argument("--dry-run", action="store_true", help="只统计不入库")
    ap.add_argument("--top", type=int, default=10, help="dry-run 时打印前 N 名")
    args = ap.parse_args(argv)

    if args.day:
        try:
            day = datetime.date.fromisoformat(args.day)
        except ValueError:
            print("ERROR: --day 需 YYYY-MM-DD，收到 %r" % args.day)
            return 2
    else:
        day = datetime.date.today() - datetime.timedelta(days=1)

    try:
        path = resolve_log_path(day, args.log)
    except FileNotFoundError as e:
        # 无日志 =今天没流量或 logrotate 还没滚。退出码 0 但明确告警：
        # 「跳过本轮」不是「失败」，但必须让人看见。
        print("WARN: 找不到日志，跳过本轮（%s）" % e)
        return 0

    counter, diag = parse_log(path, day)
    print("日志: %s" % path)
    print("日期: %s" % day)
    print("诊断: %s" % diag)

    # ⚠️ 判据：读到行 >0 但一条都没匹配上 → 格式变了或过滤太狠，必须报错。
    #    判「脚本退出码」是 MEMORY 里踩过的坑（解析型管线静默失败）。
    if diag["lines"] > 0 and not counter:
        print("FAIL: 读到 %d 行但 0 条计入 —— 日志格式可能已变，"
              "或 UA/扩展名过滤过严。请检查后重跑。" % diag["lines"])
        return 1

    if args.dry_run:
        print("命中 %d 个 URL，合计 %d PV" % (len(counter), sum(counter.values())))
        for h, n in counter.most_common(args.top):
            print("  %5d  %s" % (n, h[:16]))
        return 0

    try:
        n = upsert_stats(counter, day)
    except Exception as exc:                                # noqa: BLE001
        print("FAIL: 入库失败 %s: %s" % (type(exc).__name__, exc))
        return 1
    print("OK: 写入 %d 行 / %d PV" % (n, sum(counter.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())