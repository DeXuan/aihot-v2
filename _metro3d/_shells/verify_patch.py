#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 3 个新壳在 render.py 三处是否都已就位（按行号范围判断，不靠字符串切分）。"""
import io
import json
import re

R = "build_v2/render.py"
J = "build_v2/diy_classify.json"

lines = io.open(R, encoding="utf-8").read().splitlines()

def find_def(name):
    for i, ln in enumerate(lines):
        if ln.startswith(name + " = "):
            return i
    return None

i_icons = find_def("APP_ICONS")
i_arts = find_def("DIY_ARTICLES")
print("APP_ICONS 行号: %d | DIY_ARTICLES 行号: %d" % (i_icons + 1, i_arts + 1))

urls = ["/web/inquiry/", "/web/audit/", "/web/chronicle/"]

print("\n① APP_ICONS（行 %d~%d）" % (i_icons + 1, i_arts))
for u in urls:
    hit = [i + 1 for i, ln in enumerate(lines[i_icons:i_arts], start=i_icons)
           if ('"%s":' % u) in ln]
    print("   %-18s %s  line=%s" % (u, "OK" if hit else "MISSING", hit))

print("\n③ DIY_ARTICLES（行 %d 起）" % (i_arts + 1))
for u in urls:
    hit = [i + 1 for i, ln in enumerate(lines[i_arts:], start=i_arts)
           if ('"url": "%s"' % u) in ln]
    print("   %-18s %s  line=%s" % (u, "OK" if hit else "MISSING", hit))

d = json.load(io.open(J, encoding="utf-8"))
apps0 = d["cats"][0]["apps"]
print("\n② diy_classify.json cats[0]（%s）条目 %d" % (d["cats"][0]["name"], len(apps0)))
for u in urls:
    print("   %-18s cat=%s merge=%s" % (u, u in apps0, u in d["merges"]))

# 断言预演：cats 覆盖的 url 集合 必须等于 primary（apps 减去 merges）
arts_urls = re.findall(r'"url":\s*"(/web/[^"]+)"', "\n".join(lines[i_arts:]))
primary = [u for u in dict.fromkeys(arts_urls) if u not in d["merges"]]
cat_urls = {u for c in d["cats"] for u in c["apps"]}
print("\n【断言预演】primary=%d  cat_urls=%d" % (len(primary), len(cat_urls)))
miss = sorted(set(primary) - cat_urls)
extra = sorted(cat_urls - set(primary))
print("  primary 有但分类缺:", miss if miss else "无")
print("  分类有但 primary 无:", extra if extra else "无")
print("  断言结果:", "将通过" if not miss and not extra else "将失败")