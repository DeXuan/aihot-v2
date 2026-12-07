#!/usr/bin/env python3
"""状态页生成器（Uptime Kuma 借鉴）：探针/SRE 运行数据 → 公开 status.html。
挂接在 sre_alerts.py 的 cron（*/15）末尾自动刷新。公开页只含运行状态，无 IP/拓扑。"""
import json, os, datetime

PROBE_STATE = "/var/run/ops-probe.state"
SRE_STATE = "/var/run/sre-alerts.state"
OUT = "/var/www/aihot-v2/status.html"

PROBE_LABELS = {
    "domain:aihot": "AI 每日晨报", "domain:pose": "姿势生图", "domain:bigfish3d": "Bigfish 3D",
    "pg:tcp": "数据库监听", "pg:query+news_item": "数据库查询",
    "data:rank_json": "推荐榜数据", "data:search_index": "搜索索引",
}

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def main():
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    # 探针
    probe = {}
    try:
        probe = json.load(open(PROBE_STATE, encoding="utf-8"))
    except Exception:
        pass
    # SRE
    sre = {}
    try:
        sre = json.load(open(SRE_STATE, encoding="utf-8"))
    except Exception:
        pass
    rows = []
    ok_n = 0
    for k in ["domain:aihot", "domain:pose", "domain:bigfish3d", "pg:tcp", "pg:query+news_item", "data:rank_json", "data:search_index"]:
        v = probe.get(k)
        ok = bool(v)
        ok_n += 1 if ok else 0
        rows.append('<tr><td>%s</td><td class="st %s">%s</td></tr>'
                    % (esc(PROBE_LABELS.get(k, k)), "ok" if ok else "err", "正常" if ok else "异常"))
    cert = sre.get("cert_days")
    disk = sre.get("disk_pct")
    build_bad = sre.get("build", False)
    quota = sre.get("quota_today") or {}
    meta_rows = [
        ("TLS 证书剩余", ("%d 天" % cert) if isinstance(cert, int) else "—", "warn" if isinstance(cert, int) and cert < 30 else "ok"),
        ("磁盘使用率", ("%d%%" % disk) if isinstance(disk, int) else "—", "err" if isinstance(disk, int) and disk >= 90 else ("warn" if isinstance(disk, int) and disk >= 80 else "ok")),
        ("构建/QA 门禁", "异常" if build_bad else "正常", "err" if build_bad else "ok"),
        ("/ai/v1/ 今日请求", str(quota.get("total", "—")), "ok"),
    ]
    total = len(rows)
    page = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>系统状态 · AI 每日晨报</title>
<style>
:root{--bg:#0b1120;--panel:#111a2e;--edge:#243455;--hi:#e6f0ff;--mid:#94a8cf;--dim:#5a6b8c;--ok:#4ade80;--err:#f87171;--warn:#fbbf24}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--hi);font-family:system-ui,"PingFang SC",sans-serif;padding:28px;max-width:720px;margin:0 auto}
h1{font-size:18px;margin-bottom:6px}
.sub{color:var(--dim);font-size:12px;margin-bottom:20px}
.big{font-size:34px;font-weight:700;margin-bottom:4px}
.big.ok{color:var(--ok)}.big.err{color:var(--err)}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--edge);border-radius:10px;overflow:hidden;font-size:14px;margin-bottom:20px}
td{padding:10px 16px;border-bottom:1px solid rgba(255,255,255,.05)}
.st{font-weight:700;text-align:right}
.st.ok{color:var(--ok)}.st.err{color:var(--err)}.st.warn{color:var(--warn)}
h2{font-size:13px;color:var(--mid);margin:16px 0 8px}
</style></head><body>
<h1>系统状态</h1>
<div class="sub">每 15 分钟自动刷新 · 数据源：探针 + SRE 观测</div>
<div class="big OKCLASS">OKN/TOTAL 核心服务正常</div>
<table id="probe">ROWS</table>
<h2>运行指标</h2>
<table>META</table>
<div class="sub">更新于 NOW</div>
</body></html>"""
    page = page.replace("OKCLASS", "ok" if ok_n == total else "err")
    page = page.replace("OKN", str(ok_n)).replace("TOTAL", str(total))
    page = page.replace("ROWS", "\n".join(rows))
    page = page.replace("META", "\n".join(
        '<tr><td>%s</td><td class="st %s">%s</td></tr>' % (esc(k), c, esc(v))
        for k, v, c in meta_rows))
    page = page.replace("NOW", now)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(page)
    os.replace(tmp, OUT)
    print("status.html 已刷新:", now, "| 探针 %d/%d" % (ok_n, total))

if __name__ == "__main__":
    main()
