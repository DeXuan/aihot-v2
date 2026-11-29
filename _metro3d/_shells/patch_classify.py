#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 3 个新建聚合壳接入 diy_classify.json（数据唯一源）。

为什么改 JSON 而不是直接改 render.py：
  render.py 第 796 行注释明确「数据唯一源：build_v2/diy_classify.json
  （改动请改该文件后重跑补丁）」。直接改 render.py 会在下次重跑补丁时被覆盖。

注意 merges：
  DIY_APP_MERGES 是「专栏文章 url -> 主应用 url」的映射，只针对文章。
  新建的 3 个壳是「主应用」，必须进 cats[0].apps（跨应用整合与聚合工作台），
  且不能进 merges，否则会被 primary 过滤掉、导致断言失败。
"""
import json
import shutil
import sys
import time

PATH = "build_v2/diy_classify.json"

NEW = [
    "/web/inquiry/",
    "/web/audit/",
    "/web/chronicle/",
]

d = json.load(open(PATH, encoding="utf-8"))

c0 = d["cats"][0]
print("目标分类：%s" % c0["name"])

added = []
for u in NEW:
    if u in c0["apps"]:
        print("  skip（已存在）: %s" % u)
    else:
        c0["apps"].append(u)
        added.append(u)

if not added:
    print("无需改动")
    sys.exit(0)

# 校验：merges 里不能出现新壳（否则 primary 会过滤掉，断言失败）
bad = [u for u in NEW if u in d["merges"]]
if bad:
    print("ERROR: 新壳出现在 merges 中，会被 primary 过滤 → 断言失败: %s" % bad, file=sys.stderr)
    sys.exit(1)

shutil.copy2(PATH, "/root/diy_classify.json.bak-%s" % time.strftime("%Y%m%d-%H%M%S"))
json.dump(d, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("已追加：%s" % ", ".join(added))
print("cats[0].apps 现有 %d 条" % len(c0["apps"]))