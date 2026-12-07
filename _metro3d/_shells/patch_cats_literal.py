#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 3 个新聚合壳写入 render.py 的 DIY_APP_CATS 字面量（构建真正读取的那份）。

⚠️ 关键事实（2026-11-11 实测）：
  render.py 第 818 行注释写「数据唯一源：build_v2/diy_classify.json（改动请改该文件后重跑补丁）」，
  但**代码从不读该 json**（全文件仅此一处提到 diy_classify，是注释）。
  render_diy_all() 直接遍历 DIY_APP_CATS 字面量渲染分类分组，
  而 json 是 64 条 / 9 类、字面量是 46 条 / 7 类 —— 两者早已不同步，且那个「补丁」脚本不存在。
  → 所以必须直接改字面量，改 json 完全无效。

断言（第 583 行）：
  cat_urls == {a["url"] for a in primary}，primary = apps - DIY_APP_MERGES。
  新壳是「主应用」，既要在 DIY_ARTICLES 里当 apps、又要在 DIY_APP_CATS 里被覆盖，
  且**不能**进 DIY_APP_MERGES（否则被 primary 过滤 → 断言失败）。
"""
import re
import shutil
import sys
import time

PATH = "build_v2/render.py"
NEW = ["/web/inquiry/", "/web/audit/", "/web/chronicle/"]

src = open(PATH, encoding="utf-8").read()

# 第 1 类是「跨应用整合与聚合工作台」，新壳归此；其 apps 列表以 "/web/prism/" 收尾
anchor = '      "/web/prism/"\n    ],'
if src.count(anchor) != 1:
    print("ERROR: 锚点 %r 出现 %d 次（期望 1）" % (anchor, src.count(anchor)), file=sys.stderr)
    sys.exit(1)

add = ""
skipped = []
for u in NEW:
    # 幂等：DIY_APP_CATS 段内已含该 url 则跳过
    seg = src[src.index("DIY_APP_CATS = ["):src.index("DIY_APP_MERGES = {")]
    if ('"%s"' % u) in seg:
        skipped.append(u)
    else:
        add += '      "%s",\n' % u

if not add:
    print("无需改动（已全部存在）: %s" % ", ".join(skipped))
    sys.exit(0)

new_block = '      "/web/prism/",\n' + add + '    ],'
src = src.replace(anchor, new_block, 1)

shutil.copy2(PATH, "/root/render.py.bak-cats-%s" % time.strftime("%Y%m%d-%H%M%S"))
open(PATH, "w", encoding="utf-8").write(src)
print("已写入 DIY_APP_CATS：%s" % add.strip().replace('"', "").replace(",", " "))

import py_compile
try:
    py_compile.compile(PATH, doraise=True)
    print("py_compile: OK")
except Exception as e:
    print("py_compile FAILED: %s" % e, file=sys.stderr)
    sys.exit(2)

# 同步 json（保持副本与真实源一致，避免下次误改 json 又被覆盖）
try:
    import json
    d = json.load(open("build_v2/diy_classify.json", encoding="utf-8"))
    a0 = d["cats"][0]["apps"]
    for u in NEW:
        if u not in a0:
            a0.append(u)
    json.dump(d, open("build_v2/diy_classify.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("json 副本已同步")
except Exception as e:
    print("json 同步跳过: %s" % e)