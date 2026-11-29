#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch qa_buttons_e2e.js test A: nav has 6 seg-btns since the 6th「更多」tab was
added back (2026-10-20). Old assertion hard-coded 5 and never got updated.
"""
import io

path = "/opt/aihot-v2/_qa/qa_buttons_e2e.js"
with io.open(path, "r", encoding="utf-8") as f:
    src = f.read()

old = """      rec('A', '分区导航：5 个 seg-btn 点击后面板激活+aria 同步',
        arr.length === 5 && bad.length === 0,"""

new = """      rec('A', '分区导航：6 个 seg-btn 点击后面板激活+aria 同步',
        arr.length === 6 && bad.length === 0,"""

if old in src:
    src = src.replace(old, new, 1)
    print("OK: test A now expects 6 seg-btns (6th tab 'more' restored 2026-10-20)")
else:
    print("WARN: test A assertion not matched")

# Also fix the stale comment above
old_c = """      // P2-1a：主导航由 7 降为 5（stats/more 降级到抽屉，见 verify_nav5）"""
new_c = """      // 2026-10-20：more 已恢复为第 6 个主导航 tab（stats 仍走抽屉/页脚）"""
if old_c in src:
    src = src.replace(old_c, new_c, 1)
    print("OK: updated stale comment")

with io.open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("PATCH COMPLETE")
