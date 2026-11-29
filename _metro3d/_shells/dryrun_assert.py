#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建前断言预演：直接导入 render 模块，检查 cat_urls == primary 是否成立。

不真跑构建（构建要几分钟且会改写产物），先把能静态判定的失败点排掉。
"""
import sys

sys.path.insert(0, ".")

from build_v2.render import DIY_APP_CATS, DIY_ARTICLES, DIY_APP_MERGES

apps = [a for a in DIY_ARTICLES if a.get("chip") == "AI 应用"]
merged_urls = set(DIY_APP_MERGES)
primary = [a for a in apps if a["url"] not in merged_urls]
cat_urls = {u for c in DIY_APP_CATS for u in c["apps"]}
pri_urls = {a["url"] for a in primary}

print("DIY_ARTICLES 总数:", len(DIY_ARTICLES))
print("chip=AI 应用:", len(apps))
print("merged_urls:", len(merged_urls))
print("primary:", len(primary))
print("DIY_APP_CATS: %d 类, %d 个 url" % (len(DIY_APP_CATS), len(cat_urls)))
print()

miss = sorted(pri_urls - cat_urls)
extra = sorted(cat_urls - pri_urls)
if miss:
    print("❌ primary 有但分类缺（%d）:" % len(miss))
    for u in miss:
        print("   ", u)
if extra:
    print("❌ 分类有但 primary 无（%d）:" % len(extra))
    for u in extra:
        print("   ", u)

print()
if not miss and not extra:
    print("✅ 断言将通过：cat_urls == primary")
else:
    print("❌ 断言将失败")

# 新壳核查
print()
for u in ["/web/inquiry/", "/web/audit/", "/web/chronicle/"]:
    in_art = any(a["url"] == u and a.get("chip") == "AI 应用" for a in apps)
    in_cat = u in cat_urls
    in_mg = u in merged_urls
    print("%-18s 卡片=%s 分类=%s 合并=%s %s" % (
        u, in_art, in_cat, in_mg,
        "OK" if (in_art and in_cat and not in_mg) else "❌"))

sys.exit(0 if (not miss and not extra) else 1)