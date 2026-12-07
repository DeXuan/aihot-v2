#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""daily_check.py — 每日构建后巡检（优化项 T3）

在 aihot-v2 每日构建之后运行，检查四项并落盘 /var/lib/aihot-v2/check.log：
  1. validate_v2.py（HTTP 层 33 项）
  2. style_audit.py（样式 30 项）
  3. 子页主题层完整性（全部子页含 v2themelayer，游戏页豁免）
  4. 首页可达（HTTP 200）
任一项失败 → 退出码非 0（systemd 可见失败），供运维告警。
"""
import datetime
import json
import os
import subprocess
import sys
import urllib.request

BASE = "/opt/aihot-v2"
WWW = "/var/www/aihot-v2"
LOG = "/var/lib/aihot-v2/check.log"
ALERT_ENV = "/etc/aihot/alert.env"
GAMES = {"melon-game.html", "mole-game.html", "starry-music.html"}
PY = sys.executable


def load_alert_cfg():
    """读取可选告警配置 /etc/aihot/alert.env（不存在返回 None，不阻塞巡检）。"""
    cfg = {}
    try:
        with open(ALERT_ENV, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    except OSError:
        return None
    return cfg


def send_alert(text):
    """检查失败时发送飞书机器人告警；未配置 webhook 时仅提示。"""
    cfg = load_alert_cfg()
    if not cfg or not cfg.get("ALERT_WEBHOOK_URL"):
        return "未配置飞书 webhook（/etc/aihot/alert.env ALERT_WEBHOOK_URL），跳过告警"
    url = cfg["ALERT_WEBHOOK_URL"]
    payload = json.dumps(
        {"msg_type": "text", "content": {"text": text}}).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return "告警已发送 http=%s" % resp.status
    except Exception as exc:                                   # noqa: BLE001
        return "告警发送失败: %s" % exc


def run(cmd, timeout=120):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           cwd=BASE)
        return r.returncode == 0, (r.stdout + r.stderr).strip()[-400:]
    except Exception as exc:                                  # noqa: BLE001
        return False, str(exc)


def main() -> int:
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    results = []

    ok, out = run([PY, os.path.join(BASE, "validate_v2.py"),
                   "--baseline", "/var/lib/aihot-v2/baseline.json"])
    results.append(("validate_v2 (33项)", ok, out))

    ok, out = run([PY, os.path.join(BASE, "style_audit.py")])
    results.append(("style_audit (30项)", ok, out))

    themed = missing = 0
    if os.path.isdir(WWW):
        for f in os.listdir(WWW):
            if not f.endswith(".html") or f in ("index.html",) or f in GAMES:
                continue
            try:
                h = open(os.path.join(WWW, f), encoding="utf-8",
                         errors="replace").read()
            except OSError:
                missing += 1
                continue
            if "v2themelayer" in h:
                themed += 1
            else:
                missing += 1
    ok3 = missing == 0
    results.append(("子页主题层", ok3, f"带层 {themed}，缺失 {missing}"))

    ok4 = False
    try:
        import urllib.request
        st = urllib.request.urlopen(
            "https://127.0.0.1:9006/web/", timeout=15,
            context=None).status if False else None
    except Exception:                                        # noqa: BLE001
        st = None
    # 走本机 HTTP（curl 方式更稳）
    r = subprocess.run(["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}",
                        "https://127.0.0.1:9006/web/"],
                       capture_output=True, text=True, timeout=30)
    ok4 = r.stdout.strip() == "200"
    results.append(("首页可达", ok4, f"http={r.stdout.strip() or r.stderr[:60]}"))

    all_ok = all(ok for _, ok, _ in results)
    lines = [f"[{ts}] {'PASS' if all_ok else 'FAIL'}"]
    for name, ok, out in results:
        lines.append(f"  {'✓' if ok else '✗'} {name}: {out[:160]}")
    if not all_ok:
        alert_txt = "【AI每日晨报巡检失败】%s\n" % ts + "\n".join(
            "✗ %s: %s" % (name, out[:120]) for name, ok, out in results if not ok)
        lines.append("  [!] " + send_alert(alert_txt))
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
