#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""移除 /web/metro3d/ 的 APP_ICONS 图标。

原因：「专栏文章」区（rest）不加载 .v2-apps 作用域下的 .v2-app-ico 尺寸样式，
      图标会以 SVG 原始尺寸铺满整张卡片。该区其余 29 张卡片均无图标，
      去掉后风格一致，且不动站点 CSS。
"""
import py_compile

P = "/opt/aihot-v2/build_v2/render.py"
s = open(P, encoding="utf-8").read()

BLOCK = '''    # 地铁三维：地面基准线 + 起伏线路 + 站点（深度剖面意象）
    "/web/metro3d/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8h24" opacity=".45"/>'
        '<path d="M4 8 L10 19 L16 13 L22 23 L28 15"/>'
        '<circle cx="16" cy="13" r="1.7" fill="currentColor" stroke="none"/>'
        '<circle cx="22" cy="23" r="1.7" fill="currentColor" stroke="none"/>'
        '</svg>'),
'''

n = s.count(BLOCK)
if n == 0:
    print("SKIP 图标块不存在（可能已移除）")
elif n == 1:
    s = s.replace(BLOCK, "", 1)
    open(P, "w", encoding="utf-8").write(s)
    py_compile.compile(P, doraise=True)
    print("REMOVED 图标块")
else:
    raise AssertionError("图标块出现 %d 次，异常" % n)

chk = open(P, encoding="utf-8").read()
assert chk.count('"/web/metro3d/"') == 1, "应只剩卡片 1 处引用: %d" % chk.count('"/web/metro3d/"')
print("py_compile OK，引用数=1（仅卡片）")
