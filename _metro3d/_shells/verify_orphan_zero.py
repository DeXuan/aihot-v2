#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""孤岛归零复核：11 个原孤儿应用是否都已有「首页卡片 → 壳 → tab」可达链路。

判据（缺任一即为孤岛）：
  ① 首页 index.html 里有指向壳的卡片链接（href="/web/<壳>/"）；
  ② 壳页面的 URLS 字典里含该子应用；
  ③ 子应用自身 HTTP 200 且六条安全头齐全。
"""
import re
import subprocess
import io

HOME = "/var/www/aihot-v2/index.html"
BASE = "https://127.0.0.1:9006"

SHELL_OF = {
    "inquiry":   ["probe", "trial", "heresy"],
    "audit":     ["friction", "drift", "pacts", "halo"],
    "chronicle": ["saga", "fossil", "idiom", "proxy"],
}

home = io.open(HOME, encoding="utf-8").read()

print("%-10s %-10s %-8s %-8s %-8s %s" % ("子应用", "所属壳", "首页卡", "壳URLS", "子HTTP", "结论"))
print("-" * 64)

orphan = 0
for shell, apps in SHELL_OF.items():
    # ① 首页有壳卡
    home_card = ('href="/web/%s/"' % shell) in home
    shell_html = io.open("/var/www/aihot-v2/%s/index.html" % shell, encoding="utf-8").read()

    for a in apps:
        # ② 壳 URLS 里含该子应用
        in_urls = ("'%s'" % a) in shell_html and ("../%s/" % a) in shell_html
        # ③ 子应用 HTTP + 六条头
        r = subprocess.run(
            ["curl", "-skI", "-H", "Host: 恭喜发财888.cn", "%s/web/%s/" % (BASE, a)],
            capture_output=True, text=True)
        head = r.stdout.replace("\r", "")
        code = re.search(r"\b(\d{3})\b", head.split("\n")[0] if head else "")
        code = code.group(1) if code else "???"
        nh = len(re.findall(
            r"^(cache-control|x-content-type-options|referrer-policy|"
            r"x-frame-options|strict-transport-security|content-security-policy):",
            head, re.M | re.I))
        fa = ("frame-ancestors 'self'" in head)

        good = home_card and in_urls and code == "200" and nh == 6 and fa
        if not good:
            orphan += 1
        print("%-10s %-10s %-8s %-8s %-8s %s" % (
            a, shell,
            "✓" if home_card else "✗",
            "✓" if in_urls else "✗",
            "%s/%d头" % (code, nh),
            "✅ 已可达" if good else "❌ 仍孤岛"))

print("-" * 64)
print("孤岛数: %d  （期望 0）" % orphan)
print()

# 额外：确认 3 个壳本身也有首页入口
print("壳自身入口检查：")
for shell in SHELL_OF:
    print("  /web/%s/  首页卡片=%s" % (
        shell, "✓" if ('href="/web/%s/"' % shell) in home else "✗"))

raise SystemExit(0 if orphan == 0 else 1)