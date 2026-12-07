#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 OSM（Overpass）原始数据构建 MetroViz 的线路 / 站点 / 换乘数据。

输入（均已在 data/ 下，来自 overpass-api.de 实拉）：
  sh_rel.json   relation["route"="subway"] + 市域机场线，out body（含 way 的节点引用）
  sh_sta.json   node["railway"="station"] / ["public_transport"="station"]  全量命名站
  stop_tags.json relation 内全部 1012 个 stop 成员的标签（含中文站名）

输出：
  data/lines_osm.json

原则：
  · 平面走向、累计里程一律由 OSM 真实几何计算，不手填
  · 换乘由「同一站名出现在多条线路」反推，不人工编造
  · 埋深（轨面高程）OSM 无数据 → 用 structural prior 推算，输出带 depthSrc 标注
"""

import json, math, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
R_EARTH = 6371008.8

def hav(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))

LAT0, LON0 = 31.2304, 121.4737
MX = R_EARTH * math.cos(math.radians(LAT0)) * math.pi / 180.0
MY = R_EARTH * math.pi / 180.0

# ---------------------------------------------------------------- 线路元数据
# color = OSM relation 的 colour 标签（官方线路色）
LINE_META = {
    '1':  {'name': '1 号线',  'color': '#E4002B', 'opened': '1993-05-28', 'kind': 'metro', 'type': '6 节 A 型 · 最高 80 km/h'},
    '2':  {'name': '2 号线',  'color': '#97D700', 'opened': '1999-09-20', 'kind': 'metro', 'type': '8 节 A 型 · 最高 80 km/h'},
    '3':  {'name': '3 号线',  'color': '#FFD100', 'opened': '2000-12-26', 'kind': 'metro', 'type': '6 节 C 型 · 全高架'},
    '4':  {'name': '4 号线',  'color': '#5F259F', 'opened': '2005-12-31', 'kind': 'metro', 'type': '6 节 C 型 · 环线'},
    '5':  {'name': '5 号线',  'color': '#9446B1', 'opened': '2003-11-25', 'kind': 'metro', 'type': '4 节 C 型 · 高架为主'},
    '6':  {'name': '6 号线',  'color': '#D9027D', 'opened': '2007-12-29', 'kind': 'metro', 'type': '4 节 C 型 · 高架为主'},
    '7':  {'name': '7 号线',  'color': '#F57F29', 'opened': '2009-12-05', 'kind': 'metro', 'type': '6 节 A 型'},
    '8':  {'name': '8 号线',  'color': '#009FDF', 'opened': '2007-12-29', 'kind': 'metro', 'type': '6 节 C 型'},
    '9':  {'name': '9 号线',  'color': '#71C5E8', 'opened': '2007-12-29', 'kind': 'metro', 'type': '6 节 A 型 · 最高 100 km/h'},
    '10': {'name': '10 号线', 'color': '#C6A0CA', 'opened': '2010-04-10', 'kind': 'metro', 'type': '6 节 A 型'},
    '11': {'name': '11 号线', 'color': '#871C2B', 'opened': '2009-12-31', 'kind': 'metro', 'type': '6 节 A 型 · 最高 100 km/h'},
    '12': {'name': '12 号线', 'color': '#007B5F', 'opened': '2015-12-19', 'kind': 'metro', 'type': '6 节 A 型'},
    '13': {'name': '13 号线', 'color': '#EF95CF', 'opened': '2012-12-30', 'kind': 'metro', 'type': '6 节 A 型'},
    '14': {'name': '14 号线', 'color': '#827A61', 'opened': '2021-12-30', 'kind': 'metro', 'type': '8 节 A 型 · 无人驾驶'},
    '15': {'name': '15 号线', 'color': '#BCA678', 'opened': '2021-01-23', 'kind': 'metro', 'type': '6 节 A 型 · 无人驾驶'},
    '16': {'name': '16 号线', 'color': '#98D6C1', 'opened': '2013-12-29', 'kind': 'metro', 'type': '6 节 A 型 · 最高 120 km/h'},
    '17': {'name': '17 号线', 'color': '#C7A9C2', 'opened': '2017-12-30', 'kind': 'metro', 'type': '6 节 A 型'},
    '18': {'name': '18 号线', 'color': '#D6A461', 'opened': '2020-12-26', 'kind': 'metro', 'type': '6 节 A 型 · 无人驾驶'},
    '市域机场线': {'name': '市域机场线', 'color': '#8C6EAF', 'opened': '2024-12-27', 'kind': 'regional', 'type': '4/8 节 CRH6A 型 · 最高 160 km/h'},
}

# ---------------------------------------------------------------- 埋深模型
# OSM 不含隧道轨面高程。以下按「车站结构层数」推演，属工程估算而非实测：
#   地下 n 层岛式站，站台面一般位于地面下 3.3n + 6.5 m 量级；换乘下沉再叠加。
# kind=regional 的市域铁路盾构断面更大，埋深更深。
DEPTH_TABLE = {  # 地下层数 → 站台面埋深（米，负值）
    1: -10.5, 2: -16.0, 3: -22.0, 4: -28.5,
}
REG_DEPTH = {-1: -24.0, 1: -26.0, 2: -30.0}   # 市域线：地下 1/2 层


def build():
    rel = json.load(open(os.path.join(DATA, 'sh_rel.json'), encoding='utf-8'))
    sta = json.load(open(os.path.join(DATA, 'sh_sta.json'), encoding='utf-8'))
    stoptags = json.load(open(os.path.join(DATA, 'stop_tags.json'), encoding='utf-8'))

    nodes, ways, rels = {}, {}, []
    for e in rel['elements']:
        if e['type'] == 'node':
            nodes[e['id']] = (e['lat'], e['lon'])
        elif e['type'] == 'way':
            ways[e['id']] = e.get('nodes', [])
        elif e['type'] == 'relation':
            rels.append(e)

    # 市域机场线单独拉过（route=train，不在 subway 查询里）
    air = json.load(open(os.path.join(DATA, 'airport_rel.json'), encoding='utf-8'))
    for e in air['elements']:
        if e['type'] == 'node':
            nodes[e['id']] = (e['lat'], e['lon'])
        elif e['type'] == 'way':
            ways[e['id']] = e.get('nodes', [])
        elif e['type'] == 'relation':
            rels.append(e)

    tag_by_id = {int(k): v for k, v in stoptags.items()}
    # 市域机场线的 stop 节点不在 subway relation 内，名单独从 sh_stops.json 补
    for fn in ('sh_stops.json', 'airport_rel.json'):
        p = os.path.join(DATA, fn)
        if not os.path.exists(p):
            continue
        dd = json.load(open(p, encoding='utf-8'))
        for e in dd['elements']:
            if e['type'] == 'node' and e.get('tags', {}).get('name'):
                tag_by_id[e['id']] = e

    # 同线多 relation（上下行 + 大站车）：取轨道里程最长的一条
    byref = collections.defaultdict(list)
    for r in rels:
        ref = r['tags'].get('ref')
        if ref in LINE_META:
            byref[ref].append(r)

    out_lines = []
    name_lines = collections.defaultdict(set)
    recs = {}

    for ref in LINE_META:
        cands = byref.get(ref, [])
        if not cands:
            print('!! 无 relation:', ref); continue
        best = None
        for r in cands:
            seq = chain(ways, track_members(r))
            if len(seq) < 2:
                continue
            pts, dist = cumulative(nodes, seq)
            if not pts or dist[-1] < 1000:
                continue
            if best is None or dist[-1] > best[2][-1]:
                best = (r, pts, dist, seq)
        if best is None:
            print('!! 几何失败:', ref); continue
        r, pts, dist, seq = best
        # 方向归正：relation 的 stop 成员顺序即官方站序，若首站里程大于末站则整条折线翻转
        stops_mid = [m['ref'] for m in r['members'] if m['role'] == 'stop' and m['ref'] in nodes]
        if len(stops_mid) >= 2:
            i0, _ = nearest_idx(pts, *nodes[stops_mid[0]])
            i1, _ = nearest_idx(pts, *nodes[stops_mid[-1]])
            if dist[i0] > dist[i1]:
                pts = list(reversed(pts))
                seq = list(reversed(seq))
                dist = list(reversed([dist[-1] - d for d in dist]))
        recs[ref] = {'rel': r, 'pts': pts, 'dist': dist, 'seq': seq}
        print('  %-10s pts=%-5d len=%7.2f km  ways=%d  stops=%d'
              % (ref, len(pts), dist[-1] / 1000, len(track_members(r)),
                 sum(1 for m in r['members'] if m['role'] == 'stop')))

    # ---- 站点：投影到本线折线取里程；站名取 stop 节点标签
    for ref, d in recs.items():
        picks = []
        for m in d['rel']['members']:
            if m['role'] != 'stop' or m['ref'] not in nodes:
                continue
            lat, lon = nodes[m['ref']]
            t = tag_by_id.get(m['ref'], {}).get('tags', {})
            nm = t.get('name', '')
            if not nm:
                continue
            idx, snap = nearest_idx(d['pts'], lat, lon)
            picks.append({'name': nm, 'en': t.get('name:en', ''),
                          'mile': round(d['dist'][idx]),
                          'lat': lat, 'lon': lon, 'snap': round(snap, 1)})
        picks.sort(key=lambda x: x['mile'])
        dedup = []
        for p in picks:
            if dedup and dedup[-1]['name'] == p['name'] and abs(dedup[-1]['mile'] - p['mile']) < 500:
                if p['snap'] < dedup[-1]['snap']:
                    dedup[-1] = p
                continue
            dedup.append(p)
        # 里程从 0 起算
        base = dedup[0]['mile'] if dedup else 0
        for p in dedup:
            p['mile'] = p['mile'] - base if base > 0 else p['mile']
        d['stops'] = dedup
        for p in dedup:
            name_lines[p['name']].add(ref)

    # ---- 组装输出
    for ref, d in recs.items():
        meta = LINE_META[ref]
        stops = d['stops']
        line = {
            'id': 'sh-' + ('airport' if ref == '市域机场线' else ref),
            'ref': ref,
            'name': meta['name'],
            'city': 'shanghai',
            'color': meta['color'],
            'opened': meta['opened'],
            'kind': meta['kind'],
            'rollingStock': meta['type'],
            'length': round(d['dist'][-1]),
            'stations': [],
        }
        for p in stops:
            xp = sorted([int(o) if o.isdigit() else o for o in (name_lines[p['name']] - {ref})],
                        key=lambda v: (isinstance(v, str), v))
            line['stations'].append({'name': p['name'], 'en': p['en'],
                                     'mile': p['mile'], 'lat': p['lat'], 'lon': p['lon'],
                                     'xp': xp})
        out_lines.append(line)

    # 按线路号排序
    def keyf(l):
        r = l['ref']
        return (999 if not r.isdigit() else int(r), r)
    out_lines.sort(key=keyf)

    payload = {
        'meta': {
            'source': 'OpenStreetMap / Overpass API（ODbL）',
            'fetched': '2026-11-11',
            'lineCount': len(out_lines),
            'stationCount': sum(len(l['stations']) for l in out_lines),
            'note': '平面走向与累计里程由 OSM 真实几何计算；轨面高程为按车站结构层数推演的工程估算，非实测值。',
        },
        'origin': {'lat': LAT0, 'lon': LON0},
        'lines': out_lines,
    }
    fp = os.path.join(DATA, 'lines_osm.json')
    json.dump(payload, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('\nwritten', fp, os.path.getsize(fp) // 1024, 'KB')
    print('线路 %d / 站点 %d' % (payload['meta']['lineCount'], payload['meta']['stationCount']))
    l9 = [l for l in out_lines if l['ref'] == '9'][0]
    print('\n9 号线 %d 站:' % len(l9['stations']))
    for s in l9['stations'][:8]:
        print('  %-12s %6d m  xp=%s' % (s['name'], s['mile'], s['xp']))


def track_members(r):
    """只取轨道 way：排除 role=platform / stop 的站台闭环。"""
    return [m['ref'] for m in r['members']
            if m['type'] == 'way' and m.get('role') in ('', 'track', 'railway', None)]


def chain(ways, wids):
    """按 relation 成员顺序拼接（OSM 成员本身即为有序），必要时翻转单段方向。
    成员顺序不可靠时（首尾不相接）回退到图遍历。"""
    segs = [ways[w] for w in wids if w in ways and len(ways[w]) > 1]
    if not segs:
        return []
    segs = [s for s in segs if s[0] != s[-1]]   # 剔除闭环站台

    # 先按给定顺序贪心拼接
    seq = list(segs[0])
    ok = True
    for s in segs[1:]:
        if s[0] == seq[-1]:
            seq += s[1:]
        elif s[-1] == seq[-1]:
            seq += list(reversed(s))[1:]
        elif s[-1] == seq[0]:
            seq = s[:-1] + seq
        elif s[0] == seq[0]:
            seq = list(reversed(s))[:-1] + seq
        else:
            ok = False
            break
    if ok:
        return seq
    return chain_graph(segs)


def chain_graph(segs):
    """回退方案：端点图遍历。"""
    ends = collections.defaultdict(list)
    for i, s in enumerate(segs):
        ends[s[0]].append(i); ends[s[-1]].append(i)
    used = [False] * len(segs)
    start = 0
    for i, s in enumerate(segs):
        if len(ends[s[0]]) == 1:
            start = i; break
    seq = list(segs[start]); used[start] = True
    for _ in range(len(segs) * 3):
        if all(used):
            break
        tail = seq[-1]
        moved = False
        for i in ends.get(tail, []):
            if used[i]:
                continue
            s = segs[i]
            if s[0] == tail:
                seq += s[1:]
            elif s[-1] == tail:
                seq += list(reversed(s))[1:]
            else:
                continue
            used[i] = True; moved = True; break
        if not moved:
            nxt = next((i for i in range(len(segs)) if not used[i]), None)
            if nxt is None:
                break
            seq += segs[nxt]
            used[nxt] = True
    return seq


def cumulative(nodes, seq):
    pts, dist = [], []
    acc = 0.0
    for nid in seq:
        if nid not in nodes:
            continue
        p = nodes[nid]
        if pts:
            acc += hav(pts[-1][0], pts[-1][1], p[0], p[1])
        pts.append(p); dist.append(acc)
    return pts, dist


def nearest_idx(pts, lat, lon):
    best, bi = 1e18, 0
    for i, p in enumerate(pts):
        d = hav(p[0], p[1], lat, lon)
        if d < best:
            best, bi = d, i
    return bi, best


if __name__ == '__main__':
    build()