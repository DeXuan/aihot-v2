#!/usr/bin/env python3
# a3_fix_overflow3.py — token-dashboard 日期组容器窄屏可收缩（桌面原样）
import sys, shutil

P = '/var/www/aihot-v2/token-dashboard.html'
TS = '20261129'

def patch(path, subs):
    src = open(path, encoding='utf-8').read()
    for old, new, cnt in subs:
        n = src.count(old)
        if n != cnt:
            print('ABORT: pattern x%d (expect %d): %r' % (n, cnt, old[:80]))
            sys.exit(1)
    bak = path + '.a3bak-' + TS + '-r3'
    shutil.copy2(path, bak)
    print('backup ->', bak)
    for old, new, cnt in subs:
        src = src.replace(old, new, cnt)
        print('  patched:', old[:60], '->', new[:80])
    with open(path, 'w', encoding='utf-8') as f:
        f.write(src)
    print('written', len(src), 'chars')

patch(P, [
    # 恢复容器桌面原样（inline 流 + flex:none），改挂 class
    ('<div style="flex:none;display:flex;flex-wrap:wrap;gap:6px;align-items:center">',
     '<div class="hdrtools" style="flex:none">', 1),
    # 窄屏（≤480px）：容器允许收缩并换行，否则 flex:none 宽 471px 撑爆视口
    ('  .band4{flex-wrap:wrap}\n  .b4{flex:1 1 44%}',
     '  .band4{flex-wrap:wrap}\n  .b4{flex:1 1 44%}\n  .hdrtools{flex:1 1 auto;min-width:0;display:flex;flex-wrap:wrap;gap:6px;align-items:center}', 1),
])
print('DONE')
