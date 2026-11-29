#!/usr/bin/env python3
# a3_fix_source_sync.py — 把 token-dashboard 修复守卫同步进 diy_apps 源快照
# （协调者确认：docroot 产物由该源部署，重建会以旧源覆盖 docroot → 源必须带同样的守卫）
import sys, shutil

S = '/opt/aihot-v2/diy_apps/token-dashboard.index.html'
TS = '20261129'

def patch(path, subs):
    src = open(path, encoding='utf-8').read()
    for old, new, cnt in subs:
        n = src.count(old)
        if n != cnt:
            print('ABORT: pattern x%d (expect %d): %r' % (n, cnt, old[:80]))
            sys.exit(1)
    bak = path + '.a3bak-' + TS
    shutil.copy2(path, bak)
    print('backup ->', bak)
    for old, new, cnt in subs:
        src = src.replace(old, new, cnt)
        print('  patched:', old[:58], '->', new[:64].replace('\n', '\\n'))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(src)
    print('written', len(src), 'chars')

patch(S, [
    # 1) .tools 行允许换行
    ('.tools{display:flex;gap:6px;align-items:center}',
     '.tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap}', 1),
    # 2) header 右侧日期控件组：去 nowrap（inline 流无换行点），挂 hdrtools 类
    ('<div style="flex:none;white-space:nowrap">',
     '<div class="hdrtools" style="flex:none">', 1),
    # 3) ≤480px：header 两行 + band4 两列 + hdrtools 可收缩换行（!important 压 inline flex:none）
    ('@media (max-width:480px){\n  .macos-window{margin:6px;border-radius:10px;padding:0 8px 14px}\n  .macos-bar{height:40px;margin:0 -8px 12px;padding:0 10px}',
     '@media (max-width:480px){\n  .macos-window{margin:6px;border-radius:10px;padding:0 8px 14px}\n  .macos-bar{height:40px;margin:0 -8px 12px;padding:0 10px}\n  header{flex-wrap:wrap;gap:8px}\n  .band4{flex-wrap:wrap}\n  .b4{flex:1 1 44%}\n  .hdrtools{flex:1 1 auto!important;min-width:0!important;display:flex!important;flex-wrap:wrap!important;gap:6px!important;align-items:center!important}', 1),
])
print('SOURCE SYNC DONE')
