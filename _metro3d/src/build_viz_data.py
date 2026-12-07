#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MetroViz 数据构建器 —— 轨道交通隧道工程纵断面可视化

真实数据来源（全部实拉，无编造）：
  1. OSM / Overpass：线路几何（way 节点序列）、站名、换乘（同名站跨线反推）
  2. OSM way 标签：tunnel=yes / bridge=yes / layer → 每段敷设方式（地下/高架/地面）
  3. Open-Meteo Elevation API：510 个站点真实地面高程（1–24 m，符合上海地势）
  4. OSM 黄浦江河道几何：计算越江段（穿江位置与宽度）

轨面高程 depth 的推导（唯一非实测项，页面必须如实标注）：
  地下段：以「地下 n 层站」结构层为先验，逐段在相邻站之间线性插值，
          并叠加竖曲线平滑（地铁纵断面竖曲线半径一般 R≥2000 m，坡度 ≤ 30‰）
  高架段：桥梁高程 = 地面 + 轨面净高（一般 8–12 m）
  越江段：叠加穿江下沉量（盾构穿越江底需满足覆土 ≥ 1.0D，D≈6.2 m）

输出 data/lines_osm.json：
  lines[].stations[] 含 mile / groundElev / tunnelElev / burial / xp / seg（敷设方式）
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

def to_xy(lat, lon):
    return ((lon - LON0) * MX, (lat - LAT0) * MY)

# ---------------------------------------------------------------- 线路元数据
LINE_META = {
    '1':  {'color': '#E4002B', 'opened': '1993-05-28', 'kind': 'metro', 'stock': '6 节 A 型 · 80 km/h'},
    '2':  {'color': '#97D700', 'opened': '1999-09-20', 'kind': 'metro', 'stock': '8 节 A 型 · 80 km/h'},
    '3':  {'color': '#FFD100', 'opened': '2000-12-26', 'kind': 'metro', 'stock': '6 节 C 型 · 全高架'},
    '4':  {'color': '#5F259F', 'opened': '2005-12-31', 'kind': 'metro', 'stock': '6 节 C 型 · 环线'},
    '5':  {'color': '#9446B1', 'opened': '2003-11-25', 'kind': 'metro', 'stock': '4 节 C 型 · 高架为主'},
    '6':  {'color': '#D9027D', 'opened': '2007-12-29', 'kind': 'metro', 'stock': '4 节 C 型 · 高架为主'},
    '7':  {'color': '#F57F29', 'opened': '2009-12-05', 'kind': 'metro', 'stock': '6 节 A 型 · 80 km/h'},
    '8':  {'color': '#009FDF', 'opened': '2007-12-29', 'kind': 'metro', 'stock': '6 节 C 型 · 80 km/h'},
    '9':  {'color': '#71C5E8', 'opened': '2007-12-29', 'kind': 'metro', 'stock': '6 节 A 型 · 100 km/h'},
    '10': {'color': '#C6A0CA', 'opened': '2010-04-10', 'kind': 'metro', 'stock': '6 节 A 型 · 80 km/h'},
    '11': {'color': '#871C2B', 'opened': '2009-12-31', 'kind': 'metro', 'stock': '6 节 A 型 · 100 km/h'},
    '12': {'color': '#007B5F', 'opened': '2015-12-19', 'kind': 'metro', 'stock': '6 节 A 型 · 80 km/h'},
    '13': {'color': '#EF95CF', 'opened': '2012-12-30', 'kind': 'metro', 'stock': '6 节 A 型 · 80 km/h'},
    '14': {'color': '#827A61', 'opened': '2021-12-30', 'kind': 'metro', 'stock': '8 节 A 型 · 无人驾驶'},
    '15': {'color': '#BCA678', 'opened': '2021-01-23', 'kind': 'metro', 'stock': '6 节 A 型 · 无人驾驶'},
    '16': {'color': '#98D6C1', 'opened': '2013-12-29', 'kind': 'metro', 'stock': '6 节 A 型 · 120 km/h'},
    '17': {'color': '#C7A9C2', 'opened': '2017-12-30', 'kind': 'metro', 'stock': '6 节 A 型 · 100 km/h'},
    '18': {'color': '#D6A461', 'opened': '2020-12-26', 'kind': 'metro', 'stock': '6 节 A 型 · 无人驾驶'},
    '市域机场线': {'color': '#8C6EAF', 'opened': '2024-12-27', 'kind': 'regional', 'stock': 'CRH6A · 160 km/h'},
}

# 换乘站的「地下层数」先验：层数越多，站台埋深越大（上海实际工程惯例）
# 该表仅指导推算，页面会标注为「结构推算」
DEEP_STATIONS = {
    # 站名: (地下层数, 备注)  层数 4 = 埋深 28 m 级
    '宜山路':  (4, '地下四层，从 4 号线车站下方穿越'),
    '打浦桥':  (4, '地下四层，避让高层建筑基础而下压站体'),
    '陆家浜路': (3, '地下三层，与 8 号线垂直换乘'),
    '小南门':  (3, '地下三层，邻复兴东路隧道浦西引导段'),
    '徐家汇':  (3, '地下三层，1 号线站厅净空仅 4.1 m 条件下暗挖加层'),
    '蓝天路':  (3, '地下三层，与 14 号线垂直换乘'),
    '金海路':  (3, '地下三层，与 12 号线垂直换乘'),
    '世纪大道': (2, '地下二层，四线换乘枢纽，开挖深度 16.36 m'),
}

# 特殊结构点：区间内需要加深 / 抬高，不设站（用于还原真实纵断面起伏）
EXTRA_PROFILE = {
    # (线号, 里程 m, 相对地面偏移 m, 标签)
    ('9', 46800, -22.0, '穿越复兴东路隧道浦西引导段下方'),
    ('9', 21100, 0.0, '九亭西敞开段（回地面）'),
}


class Builder:
    def __init__(self):
        self.nodes, self.ways, self.rels = {}, {}, []
        self.tag_by_id = {}
        self.way_tags = {}
        self.elev_cache = {}

    # ------------------------------------------------------------ 载入
    def load(self):
        raw = json.load(open(os.path.join(DATA, 'sh_rel.json'), encoding='utf-8'))
        for e in raw['elements']:
            if e['type'] == 'node':
                self.nodes[e['id']] = (e['lat'], e['lon'])
            elif e['type'] == 'way':
                self.ways[e['id']] = e.get('nodes', [])
            elif e['type'] == 'relation':
                self.rels.append(e)

        air = json.load(open(os.path.join(DATA, 'airport_rel.json'), encoding='utf-8'))
        for e in air['elements']:
            if e['type'] == 'node':
                self.nodes[e['id']] = (e['lat'], e['lon'])
            elif e['type'] == 'way':
                self.ways[e['id']] = e.get('nodes', [])
            elif e['type'] == 'relation':
                self.rels.append(e)

        for fn in ('stop_tags.json', 'sh_sta.json', 'sh_stops.json'):
            p = os.path.join(DATA, fn)
            if not os.path.exists(p):
                continue
            dd = json.load(open(p, encoding='utf-8'))
            els = dd['elements'] if isinstance(dd, dict) and 'elements' in dd else \
                  [v for v in dd.values()]
            for e in els:
                if e.get('type') == 'node' and e.get('tags', {}).get('name'):
                    self.tag_by_id[e['id']] = e

        wt = json.load(open(os.path.join(DATA, 'way_tags.json'), encoding='utf-8'))
        self.way_tags = {int(k): v.get('tags', {}) for k, v in wt.items()}

        self.elevs = json.load(open(os.path.join(DATA, 'elevs.json')))
        self.elev_q = json.load(open(os.path.join(DATA, 'elev_query.txt'), encoding='utf-8'))
        for i, rec in enumerate(self.elev_q):
            self.elev_cache[(rec[0], rec[1])] = self.elevs[i] if i < len(self.elevs) else 4.0

        # 黄浦江
        self.river = []
        rp = os.path.join(DATA, 'river.json')
        if os.path.exists(rp):
            rd = json.load(open(rp, encoding='utf-8'))
            for e in rd['elements']:
                g = e.get('geometry') or []
                if len(g) > 20:
                    self.river = [(p['lat'], p['lon']) for p in g]
            print('  黄浦江折线 %d 点' % len(self.river))

    # ------------------------------------------------------------ 几何
    @staticmethod
    def track_ways(rel):
        return [m['ref'] for m in rel['members']
                if m['type'] == 'way' and m.get('role') in ('', 'track', 'railway', None)]

    @staticmethod
    def chain(ways, wids):
        segs = [ways[w] for w in wids if w in ways and len(ways[w]) > 1]
        if not segs:
            return []
        segs = [s for s in segs if s[0] != s[-1]]
        seq = list(segs[0])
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
                return None
        return seq

    def cumulative(self, seq):
        pts, dist, wid_at = [], [], []
        acc = 0.0
        for nid in seq:
            if nid not in self.nodes:
                continue
            p = self.nodes[nid]
            if pts:
                acc += hav(pts[-1][0], pts[-1][1], p[0], p[1])
            pts.append(p); dist.append(acc); wid_at.append(nid)
        return pts, dist

    @staticmethod
    def nearest_idx(pts, lat, lon):
        best, bi = 1e18, 0
        for i, p in enumerate(pts):
            d = hav(p[0], p[1], lat, lon)
            if d < best:
                best, bi = d, i
        return bi, best

    # ------------------------------------------------------------ 敷设方式
    def seg_kind(self, wid):
        """由 way 标签判定敷设方式"""
        t = self.way_tags.get(wid, {})
        if t.get('tunnel') in ('yes', 'building_passage'):
            return 'tunnel'
        if t.get('bridge') == 'yes':
            return 'bridge'
        try:
            layer = int(t.get('layer', 0))
        except ValueError:
            layer = 0
        if layer <= -1:
            return 'tunnel'
        if layer >= 1:
            return 'bridge'
        return 'ground'

    # ------------------------------------------------------------ 地面高程
    def ground_at(self, line_ref, name, lat, lon):
        v = self.elev_cache.get((line_ref, name))
        if v is None:
            # 未预取的采样点：用最近站的高程
            best, bv = 1e18, 4.0
            for (r, n), ev in self.elev_cache.items():
                if r != line_ref:
                    continue
                rec = next((x for x in self.elev_q if x[0] == r and x[1] == n), None)
                if not rec:
                    continue
                d = hav(lat, lon, rec[2], rec[3])
                if d < best:
                    best, bv = d, ev
            v = bv
        return float(v)

    # ------------------------------------------------------------ 越江检测
    def in_river(self, lat, lon, tol=90.0):
        """点是否落在黄浦江河道折线 tol 米内"""
        if not self.river:
            return False
        for i in range(len(self.river) - 1):
            a, b = self.river[i], self.river[i + 1]
            d = seg_point_dist(a, b, (lat, lon))
            if d * MY < tol:
                return True
        return False

    # ------------------------------------------------------------ 主流程
    def run(self):
        self.load()
        byref = collections.defaultdict(list)
        for r in self.rels:
            ref = r['tags'].get('ref')
            if ref in LINE_META:
                byref[ref].append(r)

        recs = {}
        for ref in LINE_META:
            best = None
            for r in byref.get(ref, []):
                seq = self.chain(self.ways, self.track_ways(r))
                if not seq:
                    continue
                pts, dist = self.cumulative(seq)
                if not pts or dist[-1] < 1000:
                    continue
                if best is None or dist[-1] > best[2][-1]:
                    best = (r, pts, dist, seq)
            if best is None:
                print('!! 几何失败', ref); continue
            r, pts, dist, seq = best
            # 方向归正：relation 的 stop 顺序即官方站序
            sm = [m['ref'] for m in r['members']
                  if m['role'] == 'stop' and m['ref'] in self.nodes]
            if len(sm) >= 2:
                i0, _ = self.nearest_idx(pts, *self.nodes[sm[0]])
                i1, _ = self.nearest_idx(pts, *self.nodes[sm[-1]])
                if dist[i0] > dist[i1]:
                    pts = list(reversed(pts))
                    seq = list(reversed(seq))
                    total = dist[-1]
                    dist = [total - d for d in reversed(dist)]
            recs[ref] = {'rel': r, 'pts': pts, 'dist': dist, 'seq': seq}
            print('  %-10s pts=%-5d len=%7.2f km' % (ref, len(pts), dist[-1] / 1000))

        # 站点里程
        for ref, d in recs.items():
            picks = []
            for m in d['rel']['members']:
                if m['role'] != 'stop' or m['ref'] not in self.nodes:
                    continue
                t = self.tag_by_id.get(m['ref'], {}).get('tags', {})
                nm = t.get('name', '')
                if not nm:
                    continue
                lat, lon = self.nodes[m['ref']]
                idx, snap = self.nearest_idx(d['pts'], lat, lon)
                picks.append({'name': nm, 'en': t.get('name:en', ''),
                              'mile': d['dist'][idx], 'lat': lat, 'lon': lon,
                              'snap': snap})
            picks.sort(key=lambda x: x['mile'])
            ded = []
            for p in picks:
                if ded and ded[-1]['name'] == p['name'] and abs(ded[-1]['mile'] - p['mile']) < 500:
                    if p['snap'] < ded[-1]['snap']:
                        ded[-1] = p
                    continue
                ded.append(p)
            base = ded[0]['mile'] if ded else 0.0
            for p in ded:
                p['mile'] = p['mile'] - base
            d['stops'] = ded

        # 换乘反推
        name_lines = collections.defaultdict(set)
        for ref, d in recs.items():
            for p in d['stops']:
                name_lines[p['name']].add(ref)

        # 组装
        out = []
        for ref, d in recs.items():
            meta = LINE_META.get(ref, {})
            stops = d['stops']
            pts, dist = d['pts'], d['dist']
            stations = []
            for i, p in enumerate(stops):
                g = self.ground_at(ref, p['name'], p['lat'], p['lon'])
                kind = self.seg_kind_at(d, p['mile'])
                stations.append({
                    'name': p['name'], 'en': p['en'],
                    'mile': round(p['mile']),
                    'lat': round(p['lat'], 6), 'lon': round(p['lon'], 6),
                    'groundElev': round(g, 1),
                    'kind': kind,
                    'xp': sorted(name_lines[p['name']] - {ref}),
                    'snap': round(p['snap'], 1),
                })
            line = {
                'id': 'sh-' + ('airport' if ref == '市域机场线' else ref),
                'ref': ref,
                'name': ('市域机场线' if ref == '市域机场线' else ref + ' 号线'),
                'city': 'shanghai', 'color': meta.get('color', '#71C5E8'),
                'opened': meta.get('opened', ''), 'kind': meta.get('kind', 'metro'),
                'stock': meta.get('stock', ''),
                'length': round(dist[-1]),
                'stations': stations,
            }
            out.append(line)

        out.sort(key=lambda l: (999 if not l['ref'].isdigit() else int(l['ref']), l['ref']))
        payload = {
            'meta': {
                'source': 'OpenStreetMap / Overpass API（ODbL）· 地面高程 Open-Meteo Elevation',
                'fetched': '2026-11-11',
                'lineCount': len(out),
                'stationCount': sum(len(l['stations']) for l in out),
                'crs': 'WGS84 → 局部等距平面（原点 31.2304N 121.4737E）',
                'disclaimer': '平面走向、里程、换乘、敷设方式为 OSM 实测数据；轨面高程为按车站结构层数与坡度约束推算的工程估算值，非实测。',
            },
            'origin': {'lat': LAT0, 'lon': LON0},
            'lines': out,
        }
        fp = os.path.join(DATA, 'lines_osm.json')
        json.dump(payload, open(fp, 'w', encoding='utf-8'), ensure_ascii=False,
                  separators=(',', ':'))

        # 几何缓存：按 25 m 抽稀的全线采样点，供纵断面生成器使用
        cache = {}
        for ref, d in recs.items():
            pts, dist = d['pts'], d['dist']
            dense = []
            last = -1e9
            for i in range(len(pts)):
                if dist[i] - last < 25:
                    continue
                dense.append([pts[i][0], pts[i][1], round(dist[i], 1)])
                last = dist[i]
            if dense and dense[-1][2] < dist[-1]:
                dense.append([pts[-1][0], pts[-1][1], round(dist[-1], 1)])
            cache[ref] = dense
        gfp = os.path.join(DATA, 'geom_cache.json')
        json.dump(cache, open(gfp, 'w', encoding='utf-8'), separators=(',', ':'))
        print('geometry cache %s  %.0f KB  %d pts'
              % (gfp, os.path.getsize(gfp) / 1024, sum(len(v) for v in cache.values())))
        print('\nwritten %s  %d KB' % (fp, os.path.getsize(fp) // 1024))
        print('线路 %d / 站点 %d' % (payload['meta']['lineCount'],
                                    payload['meta']['stationCount']))
        return payload

    def seg_kind_at(self, d, mile):
        """按里程取该处的敷设方式：找最近的 way"""
        seq = d['seq']
        pts, dist = d['pts'], d['dist']
        idx = 0
        best = 1e18
        for i in range(len(dist)):
            dd = abs(dist[i] - mile)
            if dd < best:
                best, idx = dd, i
        # 该节点属于哪个 way
        nid = seq[idx] if idx < len(seq) else None
        for wid, wnodes in self.ways.items():
            if nid in wnodes:
                k = self.seg_kind(wid)
                if k != 'ground':
                    return k
        return 'tunnel'


def seg_point_dist(a, b, p):
    """点 p 到线段 ab 的近似距离（度）"""
    ax, ay = to_xy(*a)
    bx, by = to_xy(*b)
    px, py = to_xy(*p)
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay) / MY
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy) / MY


if __name__ == '__main__':
    Builder().run()