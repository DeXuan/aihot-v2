#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""层位求解结果的硬指标验收（对 lines_viz.json 实测，不复算求解逻辑）"""
import json, os, collections, math

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, 'data', 'lines_viz.json'), encoding='utf-8'))
opened = {l['ref']: (l.get('opened') or '9999') for l in d['lines']}

rows = collections.defaultdict(list)
for l in d['lines']:
    for i, s in enumerate(l['stations']):
        if s.get('xp'):
            rows[s['name']].append((l, i, s))

fail = []
print('=' * 84)
print('① 跨线高差：所有换乘枢纽必须逐层分离（不再有任何几何重合）')
print('=' * 84)
diffs = collections.Counter()
zero = []
for nm, v in rows.items():
    tun = [s for _, _, s in v if s['kind'] == 'tunnel']
    if len(tun) < 2:
        continue
    els = [s['tunnelElev'] for s in tun]
    dd = round(max(els) - min(els), 1)
    diffs[dd] += 1
    if dd < 6.0:
        zero.append((nm, dd, [(l['ref'], s['tunnelElev']) for l, _, s in v]))
print('跨线【轨面高程】高差 → 枢纽数:', dict(sorted(diffs.items())))
print('高差 <6 m 的枢纽数:', len(zero))
for z in zero:
    print('  ', z)
if zero:
    fail.append('跨线高差不足')

print()
print('=' * 84)
print('② 层间净距：同枢纽内任意两线【轨面高程】差必须 ≥ 6.5 m')
print('=' * 84)
print('  ⚠️ 判据必须是轨面高程，不是埋深：各线在同站的 DEM 地面高程不同')
print('     （实测虹桥2号航站楼 2 号线 9.1 m、市域机场线 4.0 m），')
print('     按埋深差判定会把 7.0 m 的层距误报成 3.4 m。')
worst = []
for nm, v in rows.items():
    tun = [(l, s) for l, _, s in v if s['kind'] == 'tunnel']
    if len(tun) < 2:
        continue
    bs = sorted(s['tunnelElev'] for _, s in tun)
    for a, b in zip(bs, bs[1:]):
        worst.append((round(b - a, 2), nm))
worst.sort()
print('最小层间净距 %.2f m（%s）；共 %d 对' % (worst[0][0], worst[0][1], len(worst)))
bad = [w for w in worst if w[0] < 6.5 - 1e-6]
print('净距 <6.5 m 的对数:', len(bad), bad[:5])
if bad:
    fail.append('层间净距不足')

print()
print('=' * 84)
print('③ 层序与开通年份一致性（先建线在上）')
print('=' * 84)
mis = []
for nm, v in rows.items():
    tun = [(l, s) for l, _, s in v if s['kind'] == 'tunnel']
    if len(tun) < 2:
        continue
    tun.sort(key=lambda x: (opened[x[0]['ref']], x[0]['ref']))
    bs = [s['tunnelElev'] for _, s in tun]
    if any(b2 >= b1 for b1, b2 in zip(bs, bs[1:])):
        mis.append((nm, [(l['ref'], s['tunnelElev']) for l, s in tun]))
print('层序与开通年份不一致的枢纽数:', len(mis))
for m in mis[:5]:
    print('  ', m)
if mis:
    fail.append('层序不一致')

print()
print('=' * 84)
print('④ layerOrder / layerSpan 字段完整性')
print('=' * 84)
print('  ⚠️ 只要求「同一枢纽有 ≥2 条隧道线」的行必须有层位字段；')
print('     高架/隧道混合枢纽（如中山公园 2 号隧道 + 3/4 号高架）只有 1 条隧道线，')
print('     不存在上下叠落问题，属正常豁免。')
miss_f, exempt, cnt = [], 0, 0
for nm, v in rows.items():
    tun = [s for _, _, s in v if s['kind'] == 'tunnel']
    if len(tun) < 2:
        exempt += len(tun)
        continue
    for s in tun:
        cnt += 1
        if 'layerOrder' not in s or 'layerSpan' not in s:
            miss_f.append((nm, s['name']))
print('需分层的隧道行 %d 个，缺字段 %d 个' % (cnt, len(miss_f)), miss_f[:5])
print('单隧道线枢纽豁免行 %d 个（高架换乘站，无叠落需求）' % exempt)
if miss_f:
    fail.append('字段缺失')
span = collections.Counter()
for l in d['lines']:
    for s in l['stations']:
        if s.get('layerSpan'):
            span[s['layerSpan']] += 1
print('layerSpan 分布（行数）:', dict(sorted(span.items())))

print()
print('=' * 84)
print('⑤ 坡度（含 smoothstep 峰值 ×1.5）')
print('=' * 84)
viol, tot, mx = [], 0, (0, None)
for l in d['lines']:
    st = l['stations']
    for i in range(1, len(st)):
        a, b = st[i - 1], st[i]
        if a['kind'] != 'tunnel' or b['kind'] != 'tunnel':
            continue
        tot += 1
        dx = max(50.0, b['mile'] - a['mile'])
        lin = abs((b['tunnelElev'] - a['tunnelElev']) / dx)
        peak = lin * 1.5
        if peak > mx[0]:
            mx = (peak, (l['ref'], a['name'], b['name']))
        if peak > 0.045 + 1e-6:
            viol.append((round(peak * 1000, 1), l['ref'], a['name'], b['name']))
print('最大峰值坡度 %.1f‰（%s %s→%s）' % (mx[0] * 1000, *mx[1]))
print('峰值超 45‰ 段数:', len(viol), viol[:5])
if viol:
    fail.append('坡度超限')

print()
print('=' * 84)
print('⑥ 埋深区间与越界')
print('=' * 84)
allb = [s['burial'] for l in d['lines'] for s in l['stations']]
print('全站埋深 min=%.1f max=%.1f' % (min(allb), max(allb)))
oob = [(l['ref'], s['name'], s['burial']) for l in d['lines'] for s in l['stations']
       if s['burial'] > 34.0 + 1e-6]
print('埋深 >34 m 的站:', len(oob), oob[:5])
paths = [p[3] for l in d['lines'] for p in l['path']]
print('路径点埋深 min=%.1f max=%.1f' % (min(paths), max(paths)))

print()
print('=' * 84)
print('⑦ 几何重合检测（3D 世界坐标下同站多线是否仍重叠）')
print('=' * 84)
K3 = 2.8e-4
# 同站各线在 3D 中的 (x, z) 本来就差 ~200 m（OSM 各线独立标注），y 必须分开
coinc = []
for nm, v in rows.items():
    tun = [(l, s) for l, _, s in v if s['kind'] == 'tunnel']
    if len(tun) < 2:
        continue
    ys = [(s['groundElev'] - s['burial']) for _, s in tun]
    for i in range(len(ys)):
        for j in range(i + 1, len(ys)):
            if abs(ys[i] - ys[j]) < 3.0:
                coinc.append((nm, round(abs(ys[i] - ys[j]), 2)))
print('轨面高程差 <3 m 的线对数:', len(coinc), coinc[:8])
if coinc:
    fail.append('3D 仍存在重合')

print()
print('=' * 84)
print('结论：', '全部通过 ✓' if not fail else '存在未通过项 → ' + ' / '.join(fail))
print('=' * 84)