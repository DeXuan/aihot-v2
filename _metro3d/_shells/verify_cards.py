#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证首页 3 张新壳卡的结构完整性与分类归属。"""
import io
import re

HTML = "/var/www/aihot-v2/index.html"
src = io.open(HTML, encoding="utf-8").read()

urls = ["/web/inquiry/", "/web/audit/", "/web/chronicle/"]

print("首页大小: %d B" % len(src.encode("utf-8")))
print()

# 找每张卡片所在的 article 块
for u in urls:
    m = re.search(r'href="%s"' % re.escape(u), src)
    if not m:
        print("%-18s ❌ 卡片缺失" % u)
        continue
    s = src.rfind("<article", 0, m.start())
    e = src.find("</article>", m.end())
    blk = src[s:e]

    has_ico = 'class="v2-app-ico"' in blk
    has_chip = "AI 应用" in blk
    has_sum = 'class="v2-sum' in blk
    has_svg = "<svg" in blk
    title = re.search(r'class="v2-title[^"]*"><a[^>]*>([^<]{0,40})', blk)

    print("%-18s 卡片=%s 图标=%s SVG=%s chip=%s 摘要=%s" % (
        u, True, has_ico, has_svg, has_chip, has_sum))
    print("                  标题: %s" % (title.group(1) if title else "?"))

# 分类归属：找到包含该 url 的 v2-diy-cat 块
print()
print("分类归属检查：")
cats = [(m.start(), m.group(1)) for m in
        re.finditer(r'class="v2-diy-cat-name">([^<]+)', src)]
for u in urls:
    m = re.search(r'href="%s"' % re.escape(u), src)
    if not m:
        continue
    own = "?"
    for start, name in cats:
        if start < m.start():
            own = name
    print("  %-18s → %s" % (u, own))

# v2-diy-cat 总数（应为 9）
print()
print("分类分组数:", len(re.findall(r'class="v2-diy-cat"', src)))
print("AI 应用卡总数:", len(re.findall(r'class="v2-app-ico"', src)))