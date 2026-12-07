#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「上海地铁 9 号线 地下三维立体图」登记进 DIY 专栏。

三处改动：
  1) DIY_ARTICLES 首条新增卡片（chip=数据可视化 → 落在「专栏文章」区块）
  2) APP_ICONS 新增品牌图标（深度剖面折线）
  3) 「专栏文章」区块副标题补上「可视化」
幂等：已存在则跳过。
"""
import re
import sys

P = "/opt/aihot-v2/build_v2/render.py"
src = open(P, encoding="utf-8").read()
orig = src

CARD = '''DIY_ARTICLES = [
    # 2026-11-11：新增「上海地铁 9 号线 · 地下三维立体图」——自研 Canvas 3D，
    # 零依赖单文件，可旋转缩放、逐站查看埋深。chip 归「数据可视化」，
    # 与 AI 应用区分开（它不是 AI 应用，是前端可视化作品）。
    {
  "chip": "数据可视化",
  "name": "上海地铁 9 号线 · 地下三维立体图",
  "url": "/web/metro3d/",
  "desc": "35 站 / 64.4 km 全线走势与埋深起伏的三维呈现：拖拽旋转、滚轮缩放、点站看结构与换乘，深浅两级松江高架与宜山路 30.5 m 最深一目了然",
  "priority": 1
 },
'''

ICON = '''    # 地铁三维：地面基准线 + 起伏线路 + 站点（深度剖面意象）
    "/web/metro3d/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8h24" opacity=".45"/>'
        '<path d="M4 8 L10 19 L16 13 L22 23 L28 15"/>'
        '<circle cx="16" cy="13" r="1.7" fill="currentColor" stroke="none"/>'
        '<circle cx="22" cy="23" r="1.7" fill="currentColor" stroke="none"/>'
        '</svg>'),
'''

changed = []

# --- 1) DIY_ARTICLES 首条 ---
anchor = "DIY_ARTICLES = [\n"
n = src.count(anchor)
assert n == 1, "DIY_ARTICLES 定义处数量异常: %d" % n
if "/web/metro3d/" in src:
    print("SKIP 卡片已存在")
else:
    src = src.replace(anchor, CARD, 1)
    changed.append("DIY_ARTICLES")

# --- 2) APP_ICONS 图标 ---
icon_anchor = ("        '<circle cx=\"16\" cy=\"16\" r=\"1.3\" fill=\"currentColor\" stroke=\"none\"/>'\n"
               "        '</svg>'),\n}")
n = src.count(icon_anchor)
assert n == 1, "APP_ICONS 结尾锚点异常: %d" % n
if '"/web/metro3d/"' in src:
    print("SKIP 图标已存在")
else:
    src = src.replace(icon_anchor,
                      "        '<circle cx=\"16\" cy=\"16\" r=\"1.3\" fill=\"currentColor\" stroke=\"none\"/>'\n"
                      "        '</svg>'),\n" + ICON + "}")
    changed.append("APP_ICONS")

# --- 3) 副标题 ---
sub_old = '"手机 / 盒子 / 服务器 · 共 %d 篇" % len(items)'
sub_new = '"手机 / 盒子 / 服务器 / 可视化 · 共 %d 篇" % len(items)'
if src.count(sub_old) == 1:
    src = src.replace(sub_old, sub_new, 1)
    changed.append("副标题")
elif sub_new in src:
    print("SKIP 副标题已改")
else:
    raise AssertionError("副标题锚点未命中")

if src != orig:
    open(P, "w", encoding="utf-8").write(src)
    print("CHANGED:", ", ".join(changed))
else:
    print("NO-OP")

# --- 校验 ---
import py_compile
py_compile.compile(P, doraise=True)
print("py_compile OK")

chk = open(P, encoding="utf-8").read()
assert chk.count('"/web/metro3d/"') == 2, "metro3d 引用数应为 2（卡片+图标）: %d" % chk.count('"/web/metro3d/"')
tot = len(re.findall(r'"chip":\s*"', chk[chk.index("DIY_ARTICLES = ["):]))
print("DIY_ARTICLES 条目数:", tot)
