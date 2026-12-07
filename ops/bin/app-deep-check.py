#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""app-deep-check — pose / bigfish 深度页面校验（T6）

与 ops-probe（HTTP 200 + 数据层）互补：本脚本通过真实 HTML 抓取，
校验『关键交互元素』存在性——可捕获：
- 服务进程活着但返回错误页（HTTP 200 假活）
- 部署了旧版前端（双实例事故同款）
- 关键按钮/功能面板丢失

用法：
  app-deep-check.py            全部应用巡检
  app-deep-check.py --json     结构化输出（供 ops-probe 集成）
"""
import json
import re
import ssl
import sys
import urllib.request
from datetime import datetime

LOG = "/var/log/app-deep-check.log"
UA = {"User-Agent": "Mozilla/5.0 (app-deep-check/1.0)"}
TIMEOUT = 15

APPS = {
    "pose": {
        "url": "https://pose.xn--888-vw3e05fxyzc07e.cn/",
        "expect": [
            ("title", r"澜姿[^<]*姿势参考生图"),
            ("settings", r'aria-label="生图设置"'),
            ("gallery", r'aria-label="图库"'),
            ("pose-search", r'aria-label="搜索姿势"'),
            ("model-nav", r'aria-label="下一个模特"'),
        ],
    },
    "bigfish-3d": {
        "url": "https://dafeiyu.xn--888-vw3e05fxyzc07e.cn/bigfish-3d/",
        "expect": [
            ("title", r"Bigfish 3D[^<]*"),
            ("webgl-canvas", r'id="gl"'),
            ("style-sheet", r'data-style="sheet"'),
            ("style-doll", r'data-style="doll"'),
        ],
    },
    "bigfish-pet": {
        "url": "https://dafeiyu.xn--888-vw3e05fxyzc07e.cn/bigfish-pet/",
        "expect": [
            ("title", r"[^<]*大肥鱼|Bigfish|桌宠"),
        ],
    },
}


def log(msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line)


def fetch(url):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
        return r.status, r.read().decode("utf-8", errors="replace")


def check():
    results = {}
    for name, cfg in APPS.items():
        try:
            status, html = fetch(cfg["url"])
            missing = []
            if status != 200:
                missing.append(f"HTTP:{status}")
            for label, pattern in cfg["expect"]:
                if not re.search(pattern, html):
                    missing.append(label)
            results[name] = {"ok": not missing, "missing": missing, "bytes": len(html)}
        except Exception as e:  # noqa: BLE001
            results[name] = {"ok": False, "missing": [f"EXC:{type(e).__name__}"], "bytes": 0}
    return results


def main():
    r = check()
    bad = [k for k, v in r.items() if not v["ok"]]
    if "--json" in sys.argv:
        print(json.dumps({"at": datetime.now().isoformat(), "results": r, "bad": bad}, ensure_ascii=False))
    else:
        for k, v in r.items():
            log(f"{k}: {'OK' if v['ok'] else 'FAIL ' + ','.join(v['missing'])} ({v['bytes']} bytes)")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
