#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补丁 2：补 APP_ICONS 图标 + 优化卡片文案。"""
import re
import py_compile

P = "/opt/aihot-v2/build_v2/render.py"
src = open(P, encoding="utf-8").read()
orig = src

# --- 1) 文案微调 ---
old_desc = '"desc": "35 站 / 64.4 km 全线走势与埋深起伏的三维呈现：拖拽旋转、滚轮缩放、点站看结构与换乘，深浅两级松江高架与宜山路 30.5 m 最深一目了然",'
new_desc = '"desc": "35 站 / 64.4 km 全线走势与埋深起伏的三维呈现：拖拽旋转、滚轮缩放、点站看结构与换乘；从松江高架 +15 m 到宜山路 -30.5 m 全线最深，高差一目了然",'
assert src.count(old_desc) == 1, "文案锚点未命中"
src = src.replace(old_desc, new_desc, 1)

# --- 2) 图标 ---
ICON = '''    # 地铁三维：地面基准线 + 起伏线路 + 站点（深度剖面意象）
    "/web/metro3d/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8h24" opacity=".45"/>'
        '<path d="M4 8 L10 19 L16 13 L22 23 L28 15"/>'
        '<circle cx="16" cy="13" r="1.7" fill="currentColor" stroke="none"/>'
        '<circle cx="22" cy="23" r="1.7" fill="currentColor" stroke="none"/>'
        '</svg>'),
'''
anchor = ("        '<circle cx=\"16\" cy=\"16\" r=\"1.3\" fill=\"currentColor\" stroke=\"none\"/>'\n"
          "        '</svg>'),\n}")
assert src.count(anchor) == 1, "APP_ICONS 结尾锚点异常"

if '"/web/metro3d/": (' in src:
    print("SKIP 图标已存在")
else:
    src = src.replace(
        anchor,
        "        '<circle cx=\"16\" cy=\"16\" r=\"1.3\" fill=\"currentColor\" stroke=\"none\"/>'\n"
        "        '</svg>'),\n" + ICON + "}")
    print("ICON ADDED")

open(P, "w", encoding="utf-8").write(src)
py_compile.compile(P, doraise=True)
print("py_compile OK")

chk = open(P, encoding="utf-8").read()
assert chk.count('"/web/metro3d/"') == 2, "引用数应为 2: %d" % chk.count('"/web/metro3d/"')
print("引用数 OK = 2（卡片 + 图标）")
# 图标必须落在 APP_ICONS 字典内、render_diy_all 之前
i_icon = chk.index('"/web/metro3d/": (')
i_fn = chk.index("def render_diy_all")
i_dict = chk.index("APP_ICONS = {")
assert i_dict < i_icon < i_fn, "图标位置异常"
print("图标位置 OK")
