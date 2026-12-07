#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测各线路跨黄浦江的真实区段（用于纵断面越江下沉叠加）"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
R_EARTH = 6371008.8
LAT0, LON0 = 31.2304, 121.4737
MX = R_EARTH * math.cos(math.radians(LAT0)) * math.pi / 180.0
MY = R_EARTH * math.pi / 180.0

rv = json.load(open(os.path.join(DATA, 'river.json')))['elements'][0]['geometry']
RP = [(p['lat'], p['lon']) for p in rv]


def dist_to_river(la, lo):
    """点到黄浦江中心线的最短平面距离（米）"""
    px, py = 0.0, 0.0
    bd = 1e18
    for i in range(len(RP) - 1):
        a, b = RP[i], RP[i + 1]
        ax, ay = (a[1] - lo) * MX, (a[0] - la) * MY
        bx, by = (b[1] - lo) * MX, (b[0] - la) * MY
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-9:
            d = math.hypot(ax, ay)
        else:
            t = max(0.0, min(1.0, (-ax * dx - ay * dy) / L2))
            d = math.hypot(ax + t * dx, ay + t * dy)
        if d < bd:
            bd = d
    return bd


def to_ll(p):
    return LAT0 + p[2] / MY, LON0 + p[1] / MX


d = json.load(open(os.path.join(DATA, 'lines_viz.json'), encoding='utf-8'))
print('%-10s %-8s %-8s %-8s %s' % ('line', 'minD(m)', 'mile0', 'mile1', 'stations in span'))
for line in sorted(d['lines'], key=lambda x: x['ref']):
    path = line['path']
    if len(path) < 2:
        continue
    ds = [dist_to_river(*to_ll(p)) for p in path]
    mn = min(ds)
    if mn > 900:
        print('%-10s %8.0f  --' % (line['ref'], mn))
        continue
    # 找出 < 500 m 的连续区间
    hit = [i for i, x in enumerate(ds) if x < 500]
    if not hit:
        hit = [ds.index(mn)]
    m0, m1 = path[hit[0]][0], path[hit[-1]][0]
    names = [s['name'] for s in line['stations'] if m0 - 700 <= s['mile'] <= m1 + 700]
    print('%-10s %8.0f %8.0f %8.0f  %s' % (
        line['ref'], mn, m0, m1, ' / '.join(names)))


def seg_dist(la, lo, a, b):
    px, py = 0.0, 0.0
    ax, ay = (a[1] - lo) * MX, (a[0] - la) * MY
    bx, by = (b[1] - lo) * MX, (b[0] - la) * MY
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 < 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def seg_min(la, lo):
    bd = 1e18
    for i in range(len(RP) - 1):
        dd = seg_dist(la, lo, RP[i], RP[i + 1])
        if dd < bd:
            bd = dd
    return bd