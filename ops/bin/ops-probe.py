#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ops-probe — 全线探活与状态变化告警（T1）

设计要点：
- 巡检项覆盖『事故同款』：域名可达（aihot/pose/bigfish）、PG TCP、
  PG 查询、rank.json 数据非空、search-index 结构正确
- 状态机告警：只在 OK→FAIL / FAIL→OK 变化时发告警（防刷屏）
- 通知通道：复用 WECOM_WEBHOOK / DING_WEBHOOK / TELEGRAM_BOT 环境变量；
  未配置时写结构化日志（保证脚本可安全运行）
- 用法：ops-probe.py           正常巡检（cron 每 5 分钟）
        ops-probe.py --test-fail  模拟一个必败项（验收用）
"""
import json
import os
import socket
import ssl
import sys
import urllib.request
from datetime import datetime

LOG = "/var/log/ops-alert.log"
STATE = "/var/run/ops-probe.state"
TIMEOUT = 12

DOMAINS = [
    ("aihot", "https://xn--888-vw3e05fxyzc07e.cn:9006/web/", 200),
    ("pose", "https://pose.xn--888-vw3e05fxyzc07e.cn/", 200),
    ("bigfish3d", "https://dafeiyu.xn--888-vw3e05fxyzc07e.cn/bigfish-3d/", 200),
]
PG_HOST, PG_PORT = "<YOUR_TAILSCALE_IP_A>", 5432
# 【v24.1】Cloudflare 前置的站点对无 UA 请求会拒绝（403）→ 探活必须带 UA，
# 否则正常站点被误判 DOWN（首轮巡检即踩到）。
UA = {"User-Agent": "Mozilla/5.0 (ops-probe/1.0 +https://aihot)"}


def log(msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line)


def http_ok(url, expect):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
            return r.status == expect
    except Exception:  # noqa: BLE001
        return False


def pg_tcp_ok():
    try:
        with socket.create_connection((PG_HOST, PG_PORT), timeout=6):
            return True
    except OSError:
        return False


def pg_query_ok():
    """业务级：select 1 + rank 表有数据（上次事故同款检查）。"""
    try:
        import psycopg2  # type: ignore

        env = {}
        with open("/etc/aihot/pg.env", encoding="utf-8") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, _, v = line.strip().partition("=")
                    env[k.strip()] = v.strip().strip('"').strip("'")
        # 用 127.0.0.1 避免 Tailscale 绑定问题影响探活结论
        conn = psycopg2.connect(
            host="127.0.0.1", port=env.get("AIHOT_PG_PORT", "5432"),
            user=env.get("AIHOT_PG_USER"), password=env.get("AIHOT_PG_PASSWORD"),
            dbname=env.get("AIHOT_PG_DATABASE", "soulquad"), connect_timeout=6,
        )
        cur = conn.cursor()
        cur.execute("select 1")
        cur.execute("select count(*) from aihot.news_item")
        n = cur.fetchone()[0]
        conn.close()
        return n > 100
    except Exception:  # noqa: BLE001
        return False


def rank_json_ok():
    """rank.json 四榜合计条目 > 0（空榜事故同款检查）。"""
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        url = "https://xn--888-vw3e05fxyzc07e.cn:9006/web/data/rank.json"
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
            d = json.load(r)
        total = sum(len(v.get("items", [])) for v in d.values() if isinstance(v, dict))
        return total >= 20
    except Exception:  # noqa: BLE001
        return False


def search_index_ok():
    """search-index 可取且结构为压缩键（v/n/i）。"""
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        url = "https://xn--888-vw3e05fxyzc07e.cn:9006/web/data/search-index.json"
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
            d = json.load(r)
        return isinstance(d.get("i"), list) and len(d["i"]) > 1000
    except Exception:  # noqa: BLE001
        return False


def checks(fail_inject=False):
    out = {}
    for name, url, expect in DOMAINS:
        out[f"domain:{name}"] = http_ok(url, expect)
    out["pg:tcp"] = pg_tcp_ok()
    out["pg:query+news_item"] = pg_query_ok()
    out["data:rank_json"] = rank_json_ok()
    out["data:search_index"] = search_index_ok()
    if fail_inject:
        out["__injected_failure__"] = False
    return out


def notify(text):
    """复用既有 webhook 约定；未配置则仅日志。"""
    try:
        import urllib.parse

        body = {"msgtype": "text", "text": {"content": text}}
        wecom = os.environ.get("WECOM_WEBHOOK")
        ding = os.environ.get("DING_WEBHOOK")
        tg_bot, tg_chat = os.environ.get("TELEGRAM_BOT"), os.environ.get("TELEGRAM_CHAT_ID")
        ctx = ssl.create_default_context()
        if wecom:
            req = urllib.request.Request(wecom, json.dumps(body).encode(), {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=8, context=ctx).read()
        elif ding:
            dbody = {"msgtype": "text", "text": {"content": text}}
            req = urllib.request.Request(ding, json.dumps(dbody).encode(), {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=8, context=ctx).read()
        elif tg_bot and tg_chat:
            u = f"https://api.telegram.org/bot{tg_bot}/sendMessage"
            data = urllib.parse.urlencode({"chat_id": tg_chat, "text": text}).encode()
            urllib.request.urlopen(u, data=data, timeout=8, context=ctx).read()
    except Exception:  # noqa: BLE001
        pass


def main():
    fail_inject = "--test-fail" in sys.argv
    cur = checks(fail_inject)
    prev = {}
    if os.path.exists(STATE):
        try:
            with open(STATE, encoding="utf-8") as f:
                prev = json.load(f)
        except Exception:  # noqa: BLE001
            prev = {}

    alerts = []
    for k, ok in cur.items():
        was = prev.get(k)
        if was is True and not ok:
            alerts.append(f"DOWN  {k}")
        elif was is False and ok:
            alerts.append(f"RECOVERED  {k}")
        elif was is None and not ok:
            alerts.append(f"DOWN  {k}（首次即失败）")

    # 汇总状态行（每轮都记，便于追溯）
    bad = [k for k, v in cur.items() if not v]
    status = "ALL-OK" if not bad else "FAIL:" + ",".join(bad)
    log(f"probe {status}")

    if alerts:
        msg = "【ops-probe】" + datetime.now().strftime("%m-%d %H:%M") + "\n" + "\n".join(alerts)
        for a in alerts:
            log("ALERT " + a)
        notify(msg)

    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(cur, f)
    except OSError:
        pass
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())