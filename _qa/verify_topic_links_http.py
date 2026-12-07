#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
专题页链接 HTTP 实测（#489 衍生回归）

不信任静态分析：把 6 个专题页里「主线 + 全部内容」的全部链接逐条走 HTTPS，
确认无 404。作为该缺陷的固化回归判据。
"""
import glob
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

WEB = "/var/www/aihot-v2"
BASE = "https://127.0.0.1:9006"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def fetch_code(path):
    try:
        req = urllib.request.Request(BASE + path, headers={"Host": "localhost"})
        r = urllib.request.urlopen(req, timeout=12, context=ctx)
        return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return "ERR:%s" % type(e).__name__


def main():
    total = 0
    bad = []
    for p in sorted(glob.glob(os.path.join(WEB, "topic-*.html"))):
        s = open(p, encoding="utf-8", errors="ignore").read()
        i = s.find("<h2>主线阅读")
        j = s.find("<h2>全部内容")
        th = s[i:j] if i >= 0 and j > i else ""
        k = s.find('<ul class="list">')
        body = s[k:] if k >= 0 else ""

        links = []
        for u in re.findall(r'href="(/web/[^"]+\.html)"', th):
            links.append(u)
        for u in re.findall(r'href="(/web/[^"]+\.html)"', body):
            links.append(u)

        # 去重后逐条实测（同一页面内相同链接只测一次）
        seen = []
        for u in links:
            if u not in seen:
                seen.append(u)

        page_bad = 0
        for u in seen:
            total += 1
            code = fetch_code(u)
            if code != 200:
                page_bad += 1
                bad.append((os.path.basename(p), u, code))
        print("%-26s 链接 %3d 条   非200 %d" % (os.path.basename(p), len(seen), page_bad))

    print()
    print("实测链接总数：%d" % total)
    print("非 200 条数：%d" % len(bad))
    for b in bad[:20]:
        print("  ✗ %s %s -> %s" % b)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())