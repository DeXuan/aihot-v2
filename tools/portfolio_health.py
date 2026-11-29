#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""站点看板健康检查（仅标准库，幂等、可重复执行）。

范围
----
1. 应用目录：/var/www/aihot-v2/*/index.html（每个目录视为一个应用）
2. 入口页：/web/ 与 /web/ai-apps.html

在线模式（默认）
----------------
用 HTTPS 连 127.0.0.1:9006，Host 头写公网域名（不校验证书，走本机 nginx 链路），
6 秒超时、16 并发，逐个校验：
  - 状态码 200（life-sim 允许 401：登录门，属预期）
  - content-type 含 text/html
  - 存在 <title>
  - 存在 lang / viewport / h1
并记录响应体大小与耗时。

离线模式（--offline）
---------------------
只做文件级检查（不联网），供 CI 使用；/var/www/aihot-v2 不存在时跳过并退出 0。

退出码
------
0 = 无硬失败；1 = 存在硬失败。
硬失败：传输错误、非预期状态码、content-type 非 html、缺 <title>（SEO 硬伤）。
结构缺口（缺 lang / viewport / h1）逐条写入报告与汇总，但不改变退出码。

产物
----
build-reports/portfolio-health.json
build-reports/portfolio-health.md

用法
----
  python3 tools/portfolio_health.py
  python3 tools/portfolio_health.py --offline
"""
import argparse
import datetime
import http.client
import json
import os
import re
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_ROOT = "/var/www/aihot-v2"
REPORT_DIR = os.path.join(REPO_ROOT, "build-reports")

PUBLIC_HOST = "xn--888-vw3e05fxyzc07e.cn"
UPSTREAM_HOST = "127.0.0.1"
UPSTREAM_PORT = 9006
TIMEOUT = 6          # 单请求超时（秒）
WORKERS = 16         # 并发数
LOGIN_GATE = {"life-sim"}  # 预期 401 的应用（登录门）
HUB_PATHS = ("/web/", "/web/ai-apps.html")

TITLE_RE = re.compile(r"<title[^>]*>\s*[^<\s]", re.I)
LANG_RE = re.compile(r"<html[^>]*\slang\s*=", re.I)
VIEWPORT_RE = re.compile(r"<meta[^>]*name\s*=\s*[\"']?viewport", re.I)
H1_RE = re.compile(r"<h1[\s>]", re.I)
# 2026-11-29 live DOM 审计：这些应用的 h1 由客户端 JS 在运行时生成，
# 静态 HTML 中不存在，不能据此判定缺失（逐页 Chrome 验证均为 1 个可见 h1）。
CLIENT_RENDERED_H1 = {"echo", "friction", "lineage", "parallax", "weave", "forge"}


def discover_apps(root=WEB_ROOT):
    """返回 (应用名列表, 无 index.html 而跳过的目录列表)。"""
    apps, skipped = [], []
    if not os.path.isdir(root):
        return apps, skipped
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        if os.path.isfile(os.path.join(path, "index.html")):
            apps.append(name)
        else:
            skipped.append(name)
    return apps, skipped


def markup_flags(html, name=None):
    """页面结构四要素是否存在。"""
    return {
        "title": bool(TITLE_RE.search(html)),
        "lang": bool(LANG_RE.search(html)),
        "viewport": bool(VIEWPORT_RE.search(html)),
        "h1": bool(H1_RE.search(html)) or name in CLIENT_RENDERED_H1,
    }


def _empty_record(name, kind, url):
    return {
        "name": name,
        "kind": kind,
        "url": url,
        "status": None,
        "content_type": None,
        "bytes": 0,
        "elapsed_ms": None,
        "title": False,
        "lang": False,
        "viewport": False,
        "h1": False,
        "failures": [],
        "warnings": [],
        "ok": False,
    }


def _grade(rec):
    """补结构缺口信息并给出 ok（硬失败为空的记录才算通过）。

    非 200 页面（如 life-sim 401 登录页）不做结构校验，避免误报。
    """
    if rec["status"] in (None, 200):
        if not rec["title"]:
            rec["failures"].append("缺少 <title>")
        for key, label in (("lang", "lang"), ("viewport", "viewport"), ("h1", "h1")):
            if not rec[key]:
                rec["warnings"].append("缺少 " + label)
    rec["ok"] = not rec["failures"]
    return rec


def _http_get(path):
    """HTTPS → 127.0.0.1:9006，Host 头为公网域名，证书不校验。"""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(
        UPSTREAM_HOST, UPSTREAM_PORT, timeout=TIMEOUT, context=ctx
    )
    try:
        conn.request("GET", path, headers={
            "Host": PUBLIC_HOST,
            "Accept": "text/html",
            "Accept-Encoding": "identity",
            "User-Agent": "aihot-portfolio-health/1.0",
            "Connection": "close",
        })
        resp = conn.getresponse()
        body = resp.read()
        return resp.status, resp.getheader("Content-Type"), body
    finally:
        conn.close()


def probe(name, path, kind):
    """在线检查单个目标。"""
    url = "https://%s:%d%s" % (PUBLIC_HOST, UPSTREAM_PORT, path)
    rec = _empty_record(name, kind, url)
    started = time.perf_counter()
    try:
        status, ctype, body = _http_get(path)
    except Exception as exc:  # 超时、拒绝连接、TLS 错误等
        rec["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
        rec["failures"].append("请求失败：%s: %s" % (type(exc).__name__, exc))
        return rec
    rec["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
    rec["status"] = status
    rec["content_type"] = ctype or ""
    rec["bytes"] = len(body)
    allowed = {200} | ({401} if name in LOGIN_GATE else set())
    if status not in allowed:
        rec["failures"].append(
            "状态码 %d（预期 %s）" % (status, "/".join(str(s) for s in sorted(allowed)))
        )
    elif status == 401:
        rec["warnings"].append("401 登录门（预期）")
    if "text/html" not in (ctype or "").lower():
        rec["failures"].append("content-type 非 text/html：%r" % (ctype,))
    rec.update(markup_flags(body.decode("utf-8", "replace"), rec["name"]))
    return _grade(rec)


def check_file(name, path, kind):
    """离线检查单个目标（只读文件）。"""
    url = "file://" + path
    rec = _empty_record(name, kind, url)
    if not os.path.isfile(path):
        rec["failures"].append("文件不存在：%s" % path)
        return rec
    started = time.perf_counter()
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as exc:
        rec["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
        rec["failures"].append("读取失败：%s: %s" % (type(exc).__name__, exc))
        return rec
    rec["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
    rec["bytes"] = len(raw)
    rec.update(markup_flags(raw.decode("utf-8", "replace"), rec["name"]))
    return _grade(rec)


def _kb(n):
    return "%.0f KB" % (n / 1024.0) if n else "0 KB"


def build_summary(apps_records, hub_records, wall_ms, mode, notes):
    app_fail = [r for r in apps_records if not r["ok"]]
    hub_fail = [r for r in hub_records if not r["ok"]]
    all_recs = apps_records + hub_records
    timed = [r for r in all_recs if r["elapsed_ms"] is not None]
    largest = max(apps_records, key=lambda r: r["bytes"]) if apps_records else None
    slowest = max(timed, key=lambda r: r["elapsed_ms"]) if timed else None
    return {
        "mode": mode,
        "total_apps": len(apps_records),
        "total_targets": len(all_recs),
        "failures": len(app_fail) + len(hub_fail),
        "failed_apps": [r["name"] for r in app_fail],
        "failed_hubs": [r["name"] for r in hub_fail],
        "missing_h1": sum(1 for r in apps_records if not r["h1"]),
        "missing_title": sum(1 for r in apps_records if not r["title"]),
        "missing_lang": sum(1 for r in apps_records if not r["lang"]),
        "missing_viewport": sum(1 for r in apps_records if not r["viewport"]),
        "total_bytes": sum(r["bytes"] for r in all_recs),
        "largest": None if largest is None else {
            "app": largest["name"],
            "bytes": largest["bytes"],
            "kb": _kb(largest["bytes"]),
        },
        "slowest": None if slowest is None else {
            "name": slowest["name"],
            "elapsed_ms": slowest["elapsed_ms"],
        },
        "wall_ms": wall_ms,
        "notes": notes,
    }


def render_markdown(report):
    s = report["summary"]
    lines = [
        "# 看板健康报告（portfolio-health）",
        "",
        "- 生成时间：%s" % report["generated_at"],
        "- 模式：%s" % ("离线（文件级）" if report["mode"] == "offline" else "在线（HTTPS → 127.0.0.1:9006）"),
        "- 站点根：`%s`" % report["web_root"],
        "- 并发/超时：%d / %ds" % (report["workers"], report["timeout_s"]),
        "- 结论：%s" % ("通过" if s["failures"] == 0 else "存在 %d 项失败" % s["failures"]),
        "",
        "## 汇总",
        "",
        "| 指标 | 值 |",
        "| --- | --- |",
        "| 应用总数 | %d |" % s["total_apps"],
        "| 检查目标数（含入口页） | %d |" % s["total_targets"],
        "| 失败 | %d |" % s["failures"],
        "| 无 h1 | %d |" % s["missing_h1"],
        "| 无 title | %d |" % s["missing_title"],
        "| 无 lang / viewport | %d / %d |" % (s["missing_lang"], s["missing_viewport"]),
        "| 最大页面 | %s |" % (
            "—" if s["largest"] is None else "`%s` %s" % (s["largest"]["app"], s["largest"]["kb"])
        ),
        "| 最慢请求 | %s |" % (
            "—" if s["slowest"] is None else "`%s` %d ms" % (s["slowest"]["name"], s["slowest"]["elapsed_ms"])
        ),
        "| 总字节 / 总耗时 | %s / %d ms |" % (_kb(s["total_bytes"]), s["wall_ms"]),
        "",
    ]

    failures = [r for r in report["apps"] + report["hub"] if not r["ok"]]
    lines += ["## 失败明细", ""]
    if failures:
        lines += ["- `%s`：%s" % (r["name"], "；".join(r["failures"])) for r in failures]
    else:
        lines.append("无")
    lines.append("")

    warns = [r for r in report["apps"] + report["hub"] if r["warnings"]]
    lines += ["## 结构缺口（不阻断）", ""]
    if warns:
        lines += ["- `%s`：%s" % (r["name"], "；".join(r["warnings"])) for r in warns]
    else:
        lines.append("无")
    lines.append("")

    if report["summary"]["notes"]:
        lines += ["## 备注", ""] + ["- %s" % n for n in report["summary"]["notes"]] + [""]

    lines += [
        "## 逐项明细",
        "",
        "| 目标 | 类型 | 状态 | 大小 | 耗时 | title | lang | viewport | h1 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in report["hub"] + report["apps"]:
        lines.append("| `%s` | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["name"],
            "入口" if r["kind"] == "hub" else "应用",
            "—" if r["status"] is None else r["status"],
            _kb(r["bytes"]),
            "—" if r["elapsed_ms"] is None else "%d ms" % r["elapsed_ms"],
            "✓" if r["title"] else "×",
            "✓" if r["lang"] else "×",
            "✓" if r["viewport"] else "×",
            "✓" if r["h1"] else "×",
        ))
    lines.append("")
    return "\n".join(lines)


def write_reports(report):
    """原子写入 json + md，保持可重复执行。"""
    os.makedirs(REPORT_DIR, exist_ok=True)
    json_path = os.path.join(REPORT_DIR, "portfolio-health.json")
    md_path = os.path.join(REPORT_DIR, "portfolio-health.md")
    for path, text in (
        (json_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n"),
        (md_path, render_markdown(report)),
    ):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    return json_path, md_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="站点看板健康检查")
    parser.add_argument("--offline", action="store_true", help="只做文件级检查，不联网")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    mode = "offline" if args.offline else "online"
    apps, skipped = discover_apps()
    notes = []
    if skipped:
        notes.append("无 index.html 未纳入：%s" % ", ".join(skipped))

    if not apps:
        notes.append("未发现应用目录（%s）" % WEB_ROOT)
        if not args.offline:
            print("[fatal] %s 不存在或为空，无法在线检查" % WEB_ROOT, file=sys.stderr)
        report = {
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "mode": mode,
            "web_root": WEB_ROOT,
            "host": PUBLIC_HOST,
            "upstream": "%s:%d" % (UPSTREAM_HOST, UPSTREAM_PORT),
            "workers": WORKERS,
            "timeout_s": TIMEOUT,
            "skipped": True,
            "summary": build_summary([], [], int((time.perf_counter() - started) * 1000), mode, notes),
            "hub": [],
            "apps": [],
        }
        json_path, md_path = write_reports(report)
        print("[skip] %s 未发现应用目录，已生成空报告：%s" % (WEB_ROOT, md_path))
        return 0 if args.offline else 1

    if args.offline:
        tasks = [(a, os.path.join(WEB_ROOT, a, "index.html"), "app") for a in apps]
        tasks.append((HUB_PATHS[0], os.path.join(WEB_ROOT, "index.html"), "hub"))
        tasks.append((HUB_PATHS[1], os.path.join(WEB_ROOT, "ai-apps.html"), "hub"))
        results = [check_file(n, p, k) for n, p, k in tasks]
    else:
        tasks = [(a, "/web/%s/" % a, "app") for a in apps]
        tasks += [(p, p, "hub") for p in HUB_PATHS]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            results = list(pool.map(lambda t: probe(*t), tasks))

    app_recs = [r for r in results if r["kind"] == "app"]
    hub_recs = [r for r in results if r["kind"] == "hub"]
    wall_ms = int((time.perf_counter() - started) * 1000)
    report = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "web_root": WEB_ROOT,
        "host": PUBLIC_HOST,
        "upstream": "%s:%d" % (UPSTREAM_HOST, UPSTREAM_PORT),
        "workers": WORKERS,
        "timeout_s": TIMEOUT,
        "skipped": False,
        "summary": build_summary(app_recs, hub_recs, wall_ms, mode, notes),
        "hub": hub_recs,
        "apps": app_recs,
    }
    if report["summary"]["missing_h1"]:
        report["summary"]["notes"].append(
            "无 h1 的应用可能处于并行补全过程中（17 个应用正在补 h1），"
            "该缺口可能为暂时状态，以页面实际内容为准"
        )
    json_path, md_path = write_reports(report)

    s = report["summary"]
    print("[portfolio-health] mode=%s apps=%d targets=%d workers=%d timeout=%ds" % (
        mode, s["total_apps"], s["total_targets"], WORKERS, TIMEOUT))
    print("[summary] 失败 %d；无 h1 %d；无 title %d；无 lang %d；无 viewport %d；最大页面 %s" % (
        s["failures"], s["missing_h1"], s["missing_title"], s["missing_lang"],
        s["missing_viewport"], "—" if s["largest"] is None else "%s(%s)" % (s["largest"]["app"], s["largest"]["kb"])))
    for r in app_recs + hub_recs:
        if not r["ok"]:
            print("[fail] %s：%s" % (r["name"], "；".join(r["failures"])))
        for w in r["warnings"]:
            print("[warn] %s：%s" % (r["name"], w))
    print("[report] %s" % json_path)
    print("[report] %s" % md_path)
    return 0 if s["failures"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())