#!/usr/bin/env python3
# a3_fix_overflow.py — A3 修复两页 320px 横向溢出（每处断言唯一匹配）
import sys, shutil

TS = '20261129'
DOCS = '/var/www/aihot-v2'

def patch(path, subs):
    p = DOCS + '/' + path
    src = open(p, encoding='utf-8').read()
    for old, new, cnt in subs:
        n = src.count(old)
        if n != cnt:
            print('ABORT %s: pattern x%d (expect %d): %r' % (path, n, cnt, old[:60]))
            sys.exit(1)
    bak = p + '.a3bak-' + TS
    shutil.copy2(p, bak)
    print('backup ->', bak)
    for old, new, cnt in subs:
        src = src.replace(old, new, cnt)
        print('  patched:', old[:70].replace('\n', '\\n'), '->', new[:70].replace('\n', '\\n'))
    with open(p, 'w', encoding='utf-8') as f:
        f.write(src)
    print('written', p, len(src), 'bytes')

# ── token-dashboard.html ──────────────────────────────────────────
# 溢出元素：header 右侧控件列（seg 分段 + 日期起止）inline white-space:nowrap
# 不换行 → 514px > 320；.tools（按会话/工作空间 chips+搜索+倍率）flex 不换行 → 336px
patch('token-dashboard.html', [
    # 1) .tools 允许换行（窄屏 chips/搜索/倍率折行；桌面空间充足不受影响）
    ('.tools{display:flex;gap:6px;align-items:center}',
     '.tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap}', 1),
    # 2) header 右侧控件列：去掉 nowrap（去掉后仅窄屏需要换行，桌面不换行）
    ('<div style="flex:none;white-space:nowrap">', '<div style="flex:none">', 1),
    # 3) 极窄屏（≤480px）header 允许两行：左标题块 + 右控件列各自成行
    ('@media (max-width:480px){\n  .macos-window{margin:6px;border-radius:10px;padding:0 8px 14px}\n  .macos-bar{height:40px;margin:0 -8px 12px;padding:0 10px}',
     '@media (max-width:480px){\n  .macos-window{margin:6px;border-radius:10px;padding:0 8px 14px}\n  .macos-bar{height:40px;margin:0 -8px 12px;padding:0 10px}\n  header{flex-wrap:wrap;gap:8px}', 1),
])

# ── mandate.html ─────────────────────────────────────────────────
# 溢出元素：.topbar 行（brand + balance-chip + topbar-actions 两按钮）在 ≤430px
# 不换行 → 363px > 320；820px 断点已隐藏 brand-sub 但仍差 ~43px
patch('mandate.html', [
    ('@media (max-width: 430px) {\n  body { font-size: 14px; }',
     '@media (max-width: 430px) {\n  body { font-size: 14px; }\n  .topbar { flex-wrap: wrap; }', 1),
])

print('ALL DONE')
