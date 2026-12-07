#!/usr/bin/env python3
# a3_fix_overflow2.py — token-dashboard 剩余溢出补修
import sys, shutil

P = '/var/www/aihot-v2/token-dashboard.html'
TS = '20261129'

def patch(path, subs):
    src = open(path, encoding='utf-8').read()
    for old, new, cnt in subs:
        n = src.count(old)
        if n != cnt:
            print('ABORT: pattern x%d (expect %d): %r' % (n, cnt, old[:70]))
            sys.exit(1)
    bak = path + '.a3bak-' + TS + '-r2'
    shutil.copy2(path, bak)
    print('backup ->', bak)
    for old, new, cnt in subs:
        src = src.replace(old, new, cnt)
        print('  patched:', old[:60], '->', new[:80])
    with open(path, 'w', encoding='utf-8') as f:
        f.write(src)
    print('written', len(src), 'chars')

patch(P, [
    # 日期控件组容器：</div><input> 无空白无换行点，改 flex-wrap 布局
    # （桌面宽度足够一行放下，不换行，视觉不变）
    ('<div style="flex:none">',
     '<div style="flex:none;display:flex;flex-wrap:wrap;gap:6px;align-items:center">', 1),
    # band4（四段占比）：320px 下单个 .b4 内容放不下 → 窄屏 2 列换行
    ('header{flex-wrap:wrap;gap:8px}',
     'header{flex-wrap:wrap;gap:8px}\n  .band4{flex-wrap:wrap}\n  .b4{flex:1 1 44%}', 1),
])
print('DONE')
