#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
专题页「全部内容」链接前缀缺失扫描

根因：topics_pages.py 的 build_page 里 rows 用 r.get("url") 直接拼 href，
而索引里的 url 是不带 /web/ 前缀的裸文件名（如 mp-xxx.html）。
站点部署在 /web/ 子路径下，根路径 /mp-xxx.html 必然 404。

本脚本统计 6 个专题页受影响的链接数，并用 HTTP 实测确认 404。
"""
import glob
import json
import os
import re
import urllib.request
import ssl

WEB = "/var/www/aihot-v2"


def main():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    total_bad = 0
    for p in sorted(glob.glob(os.path.join(WEB, "topic-*.html"))):
        s = open(p, encoding="utf-8", errors="ignore").read()
        # 只取 ul.list 区段内的 href
        k = s.find('<ul class="list">')
        seg = s[k:] if k >= 0 else ""
        hrefs = re.findall(r'<a href="(mp-[^"]+\.html)"', seg)
        ok = re.findall(r'<a href="/web/(mp-[^"]+\.html)"', seg)
        if hrefs:
            total_bad += len(hrefs)
        print("%-28s 缺前缀 %3d 条   正确 %3d 条"
              % (os.path.basename(p), len(hrefs), len(ok)))

    print()
    print("合计缺 /web/ 前缀的链接：%d 条" % total_bad)

    # HTTP 实测 3 条
    print()
    print("== HTTP 实测（任取专题页第一条）==")
    p = os.path.join(WEB, "topic-d11.html")
    s = open(p, encoding="utf-8", errors="ignore").read()
    k = s.find('<ul class="list">')
    seg = s[k:]
    sample = re.findall(r'<a href="(mp-[^"]+\.html)"', seg)[:3]
    for u in sample:
        for path, label in (("/" + u, "根路径（现状）"),
                            ("/web/" + u, "正确路径")):
            try:
                req = urllib.request.Request(
                    "https://127.0.0.1:9006" + path,
                    headers={"Host": "localhost"})
                r = urllib.request.urlopen(req, timeout=10, context=ctx)
                code = r.status
            except urllib.error.HTTPError as e:
                code = e.code
            except Exception as e:
                code = "ERR:%s" % e
            print("  %-46s %-14s -> %s" % (path, label, code))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())