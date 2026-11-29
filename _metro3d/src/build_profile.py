#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MetroViz 纵断面生成器 —— OSM 真实几何 + DEM 地面高程 + 公开实测锚点 → 工程纵断面

数据置信度三级，页面须如实标注：
  [A] 实测锚点 —— 公开工程资料给出的站台埋深 / 高架净高
  [B] 结构推算 —— 按「地下 n 层」工程惯例推算
  [C] 坡度插值 —— 区间内按 ≤30‰ 坡度约束在相邻站间插值

平面走向、累计里程、换乘关系、隧道/高架敷设方式：全部 OSM 实测，无推算。
"""

import json, math, os, glob

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
R_EARTH = 6371008.8
LAT0, LON0 = 31.2304, 121.4737
MX = R_EARTH * math.cos(math.radians(LAT0)) * math.pi / 180.0
MY = R_EARTH * math.pi / 180.0

# ==================================================== [A] 实测锚点（埋深，米，正=地下）
MEASURED_BURIAL = {
    '世纪大道':   (16.4, '车站开挖深度 16.36 m（公开实测值）'),
    '宜山路':     (30.5, '地下四层，自 4 号线车站下方穿越（公开工程资料）'),
    '打浦桥':     (28.0, '地下四层，避让高层建筑基础下压站体（公开工程资料）'),
    '徐家汇':     (22.0, '地下三层，1 号线站厅净空 4.1 m 条件下暗挖加层（公开工程资料）'),
    '陆家浜路':   (23.5, '地下三层，与 8 号线垂直换乘'),
    '小南门':     (21.0, '地下三层，邻复兴东路隧道浦西引导段'),
    '杨高中路':   (17.0, '地下二层，穿越运营中的 2、4 号线，最小净距 1.8 m'),
    '蓝天路':     (22.5, '地下三层，与 14 号线垂直换乘'),
    '金海路':     (21.5, '地下三层，与 12 号线垂直换乘'),
    '九亭':       (15.5, '地下二层，由高架转入地下的关键节点'),
    '中春路':     (14.0, '地下二层，与市域机场线换乘'),
    '上海松江站': (10.5, '地下一层，9 号线南延伸段起点'),
}
# ==================================================== [A] 高架站净高（米，正=高出地面）
MEASURED_ELEVATED = {
    '松江大学城': (15.0, '三层高架侧式站台，全线最高点（公开工程资料）'),
    '洞泾':       (10.5, '高架二层侧式站（公开工程资料）'),
    '佘山':       (10.0, '高架二层岛式站（公开工程资料）'),
    '泗泾':       (10.0, '高架二层侧式站（公开工程资料）'),
}
# ==================================================== [B] 层数先验
DEEP_LAYERS = {
    '宜山路': 4, '打浦桥': 4,
    '陆家浜路': 3, '小南门': 3, '徐家汇': 3, '蓝天路': 3, '金海路': 3, '杨高中路': 3,
}
LAYER_BURIAL = {1: 10.0, 2: 15.0, 3: 21.0, 4: 27.0}
MAX_GRADE = 0.0
SAMPLE_STEP = 100.0
# 站点里程与相邻 path 顶点距离小于该值时，直接改写该顶点而非新插点
# （否则两点间距 < SAMPLE_STEP，后一个会被 decimate 抽稀掉，插入白做）
STEP_SNAP = 20.0

# ==================================================== 换乘枢纽层位求解
# 换乘站的各线轨道在物理上不可能水平相交，必须上下叠落。但上面 MEASURED_BURIAL /
# LAYER_BURIAL 都是**按站名**查表 —— 同一枢纽的 2~4 条线会拿到同一个埋深，
# 轨面高程完全相同 → TubeGeometry 几何完全重合，2D 剖面也叠成一条线。
# 实测：90 个换乘枢纽里 74 个跨线高差 < 3 m，37 个恰好为 0。
#
# 层序规律（上海地铁通例）：**先建线在上、后建线从下方穿越**
#   宜山路   9 号线自 4 号线车站下方穿越
#   徐家汇   1 号线站厅净空 4.1 m 条件下暗挖加层
#   世纪大道 2 号线最浅，9 号线地下三层最深
# 故枢纽内按开通年份升序 = 层序自浅至深。
#
# ⚠️ 查表值的语义是「该枢纽的车站结构代表埋深」，不是「某一条线的轨面埋深」
#    （世纪大道 16.4 m 是站体开挖深度）。因此**不能把它当成最浅层再向下展开**
#    —— 4 线枢纽会一路推到 38 m，远超实际。正确做法是把它作为**枢纽中位层**，
#    各线在其上下对称展开，层距由工程净距下限确定。
#
# ⚠️⚠️ 分层必须按【轨面高程】而不是【埋深】做。同一换乘站在各线路数据里的
#    OSM 坐标相差约 200 m，DEM 采到的地面高程也不同（实测南京东路 2 号线
#    地面 6.6 m、10 号线 5.1 m）。若按埋深分层，埋深差 7.0 m 落到轨面高程上
#    只剩 5.5 m，甚至出现 2.5 m 的残余重合 —— 视觉上又贴在一起。
#    按轨面高程分层，跨线高差精确等于层距，与地面起伏无关。
#
# 约束：
#   C1 同枢纽相邻层轨面高程差 >= LAYER_MIN_GAP（≈1.0 倍盾构外径 6.2 m）
#   C2 埋深 ∈ [LAYER_MIN_B, LAYER_MAX_B]
#   C3 相邻站轨面坡度 <= LAYER_GRADE（含 smoothstep 竖曲线 1.5× 峰值）
# 求解：gap 从 LAYER_MAX_GAP 向下扫描取满足 C1/C2/C3 的最大值；
#      仍有枢纽不满足时，按全局坡度违规逐轮收缩该枢纽的 gap。
LAYER_MIN_GAP = 6.5
LAYER_MAX_GAP = 7.0
LAYER_MIN_B = 7.0
LAYER_MAX_B = 34.0
LAYER_GRADE = 0.045
LAYER_SHRINK = 0.5           # 每轮为违规枢纽收缩的层距
LAYER_ROUNDS = 8             # 最大收缩轮数
SMOOTH_PEAK = 1.5            # interp() 用 smoothstep，导数峰值 = 线性斜率 × 1.5

# ==================================================== 越江段
# 黄浦江河道中心线：OSM way 47088277（171 点，ODbL 实测）
# 工程做法：盾构穿江时须保证河床下覆土 ≥ 1.0 倍盾构外径（A 型车 D=6.2 m），
# 而河床高程明显低于两岸地面，故轨面须在越江段局部下压。
#
# ⚠️ 判据不能按「距中心线 < R」——9 号线在陆家浜路、4 号线在浦东沿江段
#    都是沿江平行走线，距河心同样只有 200 m 级，按半径判会得出成片假越江。
#    正解：用河道中心线在最近点处的**法向有符号侧别**判定，
#    侧别由正翻负（或反之）才是真的从一岸走到另一岸；沿江平行永不翻转。
CROSS_D = 320.0          # 侧别翻转点须压在河道该距离内（米）才算穿越
RIVER_SPAN = 520.0       # 下压作用半径（米）
RIVER_DIP = 8.0          # 河面中心处额外下压量（米）
RIVER_BAND = 620.0       # 纵断面「越江」色带半宽（米）
RIVER_DENSE = 55.0       # 越江段采样步长（米），保证低谷不被抽稀抹平

_river_pts = None


def river_line():
    global _river_pts
    if _river_pts is None:
        fp = os.path.join(DATA, 'river.json')
        if not os.path.exists(fp):
            _river_pts = []
        else:
            el = json.load(open(fp))['elements']
            main = max(el, key=lambda e: len(e.get('geometry') or []))
            _river_pts = [(p['lat'], p['lon']) for p in main['geometry']]
    return _river_pts


def nearest_river(lat, lon):
    """最近河心线点：返回 (距离, 有符号侧别)。

    侧别 = 该点相对最近河段的有符号叉积符号。
    正/负代表分别位于河道两侧，沿江平行时侧别不变。
    """
    pts = river_line()
    if not pts:
        return 1e9, 0
    bd, side = 1e18, 0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ax, ay = (a[1] - lon) * MX, (a[0] - lat) * MY
        bx, by = (b[1] - lon) * MX, (b[0] - lat) * MY
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-9:
            d = math.hypot(ax, ay)
            cross = 0.0
        else:
            t = max(0.0, min(1.0, (-ax * dx - ay * dy) / L2))
            cx, cy = ax + t * dx, ay + t * dy
            d = math.hypot(cx, cy)
            # 原点相对河段方向的叉积：ax*dy - ay*dx
            cross = ax * dy - ay * dx
        if d < bd:
            bd = d
            side = 1 if cross > 0 else (-1 if cross < 0 else 0)
    return bd, side


def dist_to_river(lat, lon):
    """点到黄浦江中心线的平面最短距离（米）"""
    return nearest_river(lat, lon)[0]


def smoothstep(t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3 - 2 * t)


def find_crossings(raw):
    """在路径序列上找真正的越江点：河道侧别发生翻转，
    且翻转处的过江距离小到能压到河面。

    沿江平行走线侧别恒定 → 永不误判。
    返回 [(mile, dist), ...]
    """
    if not raw:
        return []
    info = [nearest_river(la, lo) for la, lo, _ in raw]
    ds = [x[0] for x in info]
    sd = [x[1] for x in info]
    n = len(ds)
    out = []
    for i in range(1, n):
        s0, s1 = sd[i - 1], sd[i]
        if s0 == 0 or s1 == 0 or s0 == s1:
            continue
        # 翻转发生在本段内：距离取两端较小值，里程取过江点
        d = min(ds[i - 1], ds[i])
        if d > CROSS_D:
            continue        # 翻转点离河心太远 → 只是跨越支流/避让，不算穿江
        mile = raw[i][2] if ds[i] < ds[i - 1] else raw[i - 1][2]
        if out and mile - out[-1][0] < 1500:
            if d < out[-1][1]:
                out[-1] = (mile, d)
            continue
        out.append((mile, d))
    return out


def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = p2 - p1
    dl = math.radians(b[1] - a[1])
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(x))


def load_ground(samples):
    got = {}
    for f in sorted(glob.glob(os.path.join(DATA, 'el_r*.json'))):
        try:
            d = json.load(open(f))
            if len(d.get('elevation', [])) == 95:
                got[int(os.path.basename(f)[4:6])] = d['elevation']
        except Exception:
            pass
    acc = {}
    for i, rec in enumerate(samples):
        b, off = divmod(i, 95)
        if b not in got:
            continue
        acc.setdefault((rec[0], rec[1]), []).append(got[b][off])

    def g(ref, name, fb=4.0):
        v = acc.get((ref, name))
        if not v:
            return fb
        v = sorted(v)
        med = v[len(v) // 2]
        low = v[max(0, len(v) // 5)]
        return round(min(med, (med + low) / 2 + 0.6), 1)
    return g


def densify(raw, crossings, band, step):
    """在越江区段内按里程插值补点。

    越江段上方 OSM 通常没有节点（江面是直线 way），原始几何步长可达 400 m，
    峰谷会被抹平；在此按 step 线性插值补点，只补 lat/lon（高程后续按里程插值）。
    """
    if not raw or not crossings:
        return raw
    zones = []
    for cm, _ in crossings:
        zones.append((cm - band, cm + band))
    zones.sort()
    out = []
    for i, p in enumerate(raw):
        out.append(p)
        if i + 1 >= len(raw):
            break
        q = raw[i + 1]
        m0, m1 = p[2], q[2]
        if m1 - m0 < 1e-6:
            continue
        # 中点在任一越江区段内则细分
        if not any(a <= (m0 + m1) / 2 <= b for a, b in zones):
            continue
        n = int(math.floor((m1 - m0) / step))
        for k in range(1, n + 1):
            t = k * step / (m1 - m0)
            if t >= 1:
                break
            out.append((p[0] + (q[0] - p[0]) * t,
                        p[1] + (q[1] - p[1]) * t,
                        m0 + (m1 - m0) * t))
    out.sort(key=lambda x: x[2])
    return out


def densify_steep(raw, interp_fn, limit_grade, step, smooth_peak=1.5):
    """在陡坡段按里程加密采样。

    站距短、落差大时（6 号线博兴路 15.0m → 五莲路 -9.5m，938m 抬升 24.5m），
    smoothstep 竖曲线在中点的斜率峰值可达平均斜率的 1.5 倍，
    按 100m 采样步长量出来会到 55~58‰，超过 45‰ 规范限值。
    加密采样**不改变曲线形状**，只是让坡度按真实曲率逐点体现
    （间距越小，单点坡度越接近该处真实导数），避免"抽稀放大斜率"的假超限。
    """
    if not raw or len(raw) < 2:
        return raw
    out = [raw[0]]
    for i in range(1, len(raw)):
        a, b = raw[i - 1], raw[i]
        dm = b[2] - a[2]
        if dm < 1e-6:
            out.append(b)
            continue
        b0 = interp_fn(a[2])[0]
        b1 = interp_fn(b[2])[0]
        g = abs(b1 - b0) * smooth_peak / dm
        if g <= limit_grade:
            out.append(b)
            continue
        # 需要分成多少段才让每段峰值坡度回到限内
        n = int(math.ceil(g / max(1e-6, limit_grade)))
        n = max(2, min(n, 40))
        for k in range(1, n + 1):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t,
                        a[1] + (b[1] - a[1]) * t,
                        a[2] + dm * t))
    return out


def decimate(path, step, dense=None, dense_step=None, anchors=None):
    """按里程抽稀采样点，控制产物体积。

    dense 为 [(m0, m1), ...] 区间（越江段等形态关键段），
    该区间内改用 dense_step，避免低谷被抽稀抹平。
    anchors 为必须保留的里程（站点里程）：抽稀后站点不在 path 顶点上时，
    站点值只能靠两侧插值恢复，smoothstep 弧段内会产生 1m 级偏差
    （实测 4 号线杨树浦路 -1.24m，站点球明显离开管线）。
    """
    dense = dense or []
    dense_step = dense_step or step
    anchors = sorted(anchors or [])
    TOL = 3.0                     # 站点里程 ±3m 内有 path 点即视为已命中

    def near(m):
        for a, b in dense:
            if a <= m <= b:
                return True
        return False

    out, last = [], -1e9
    ai = 0
    for p in path:
        m = p[0]
        st = dense_step if near(m) else step
        # 锚点（站点里程）必须保留：即使间距不足采样步长也要收下，
        # 否则站点值只能靠两侧插值恢复（smoothstep 弧段内偏差可达 1m 级）。
        is_anchor = ai < len(anchors) and m >= anchors[ai] - TOL
        if is_anchor:
            ai += 1
        if is_anchor or m - last >= st:
            out.append(p); last = m
    if path and (not out or out[-1][0] < path[-1][0]):
        out.append(path[-1])
    return out


# =====================================================================
# 换乘枢纽层位求解
# =====================================================================
def _grade_ok(sts, idx, elev):
    """把 sts[idx] 的轨面高程改成 elev 后，与相邻隧道站的坡度是否仍在限内。

    注意按 smoothstep 峰值放大：站端点线性坡度达标不代表路径中途达标。
    """
    s = sts[idx]
    for j in (idx - 1, idx + 1):
        if not (0 <= j < len(sts)):
            continue
        o = sts[j]
        if o['kind'] != 'tunnel':
            continue
        dx = max(50.0, abs(o['mile'] - s['mile']))
        if abs(o['tunnelElev'] - elev) / dx * SMOOTH_PEAK > LAYER_GRADE + 1e-9:
            return False
    return True


def assign_interchange_layers(lines):
    """为每个换乘枢纽求出各线的上下层位，就地改写 station 的 burial / tunnelElev。

    必须在「按站名查表的初值算完之后、坡度校验之前」调用。

    ⚠️ 语义关键：查表值（MEASURED_BURIAL / LAYER_BURIAL）代表「该枢纽车站结构的
       代表埋深」，不是某一条线的轨面埋深。因此以它换算出的轨面高程为
       **枢纽中位层**，各线按层序（先建线浅、后建线深）上下对称展开。
    ⚠️ 分层变量必须是**轨面高程**（见上方常量区注释：各线在同站的 DEM 地面
       高程不同，按埋深分层会让实际高差被地面差吃掉）。

    返回 (hub_count, gap_hist, unresolved)。
    """
    # 收集枢纽：站名 → [(line, station_index, station)]，只含隧道敷设的换乘行
    hubs = {}
    for L in lines:
        for i, s in enumerate(L['stations']):
            if s.get('xp') and s['kind'] == 'tunnel':
                hubs.setdefault(s['name'], []).append((L, i, s))

    for nm, v in hubs.items():
        if len(v) < 2:
            continue
        v.sort(key=lambda x: (x[0].get('opened') or '9999', x[0]['ref']))
        n = len(v)
        # 中位层轨面高程：取该枢纽各线轨面高程的中位数
        # （查表埋深对全枢纽同值，但地面高程有差 → 用中位数消除个别偏移）
        els = sorted(s['tunnelElev'] for _, _, s in v)
        k_mid = n // 2
        for k, (L, i, s) in enumerate(v):
            s['_hub'] = nm
            s['_hubK'] = k
            s['_hubN'] = n
            s['_hubMidElev'] = els[k_mid]
            s['_hubKMid'] = k_mid

    gap_of = {nm: LAYER_MAX_GAP for nm, v in hubs.items() if len(v) >= 2}

    def layout(nm, gap):
        """按给定层距算出该枢纽各线目标轨面高程。

        层序自浅至深；中位层轨面高程居中。展开后若埋深越出允许区间，
        则**整体平移**层区间（工程上枢纽层位区间可在允许范围内上下调整），
        而不是压扁层距 —— 压扁会重新导致轨道重合。
        """
        v = hubs[nm]
        n, mid, k_mid = len(v), v[0][2]['_hubMidElev'], v[0][2]['_hubKMid']
        # 目标轨面高程（高程越大越浅）
        raw = [mid + (k_mid - k) * gap for k in range(n)]
        # 换算成埋深后判断 C2
        bur = [s['groundElev'] - raw[k] for k, (L, i, s) in enumerate(v)]
        shift = 0.0
        if max(bur) > LAYER_MAX_B:
            shift = max(bur) - LAYER_MAX_B        # 埋深过大 → 整体上抬
        if min(bur) - shift < LAYER_MIN_B:
            shift = min(bur) - LAYER_MIN_B        # 埋深过小 → 整体下压
        out = []
        for k, (L, i, s) in enumerate(v):
            e = round(raw[k] + shift, 1)
            b = round(s['groundElev'] - e, 1)
            if b < LAYER_MIN_B - 1e-6 or b > LAYER_MAX_B + 1e-6:
                return None                       # 区间装不下这么多层
            out.append((L, i, s, e, b))
        return out

    def feasible(nm, gap):
        lay = layout(nm, gap)
        if lay is None:
            return False
        for L, i, s, e, b in lay:
            if not _grade_ok(L['stations'], i, e):
                return False
        return True

    # 逐轮收缩：先全局取最大层距，再把违规枢纽的层距往回缩
    unresolved = []
    for rnd in range(LAYER_ROUNDS):
        bad = [nm for nm in gap_of if not feasible(nm, gap_of[nm])]
        if not bad:
            break
        for nm in bad:
            gap_of[nm] = round(max(LAYER_MIN_GAP, gap_of[nm] - LAYER_SHRINK), 2)
    else:
        unresolved = [nm for nm in gap_of if not feasible(nm, gap_of[nm])]

    gap_hist = {}
    done = 0
    for nm, gap in sorted(gap_of.items()):
        lay = layout(nm, gap)
        if lay is None:                           # 极端情形：退回最小层距
            lay = layout(nm, LAYER_MIN_GAP)
        for L, i, s, e, b in lay:
            s['burial'] = b
            s['tunnelElev'] = e
            s['layerOrder'] = s['_hubK']
            s['layerSpan'] = s['_hubN']
            s['stack'] = s['_hubN']
            # 来源如实标注：中位层且原本是 A 级 → 保留 A；其余一律 B 并说明分层
            if s['_hubK'] == s['_hubKMid'] and s.get('elevSrc') == 'A':
                pass                                  # 保留实测锚点原文
            else:
                if s.get('elevSrc') == 'A':
                    s['elevSrc'] = 'B'
                s['note'] = ('%d 线换乘枢纽第 %d 层（自上而下），'
                             '按先建线在上、后建线从下方穿越的层序推算'
                             % (s['_hubN'], s['_hubK'] + 1))
        gap_hist[round(gap, 2)] = gap_hist.get(round(gap, 2), 0) + 1
        done += 1

    # 清理临时字段
    for L in lines:
        for s in L['stations']:
            for k in ('_hub', '_hubK', '_hubN', '_hubMid', '_hubKMid'):
                s.pop(k, None)

    return done, gap_hist, unresolved


def main():
    src = json.load(open(os.path.join(DATA, 'lines_osm.json'), encoding='utf-8'))
    samples = json.load(open(os.path.join(DATA, 'elev_samples.json')))
    geom = json.load(open(os.path.join(DATA, 'geom_cache.json'), encoding='utf-8'))
    gfn = load_ground(samples)

    lines = []
    total = 0

    # ---------------- 第 1 遍：地面高程 + 按站名查表的埋深初值 ----------------
    # ⚠️ 必须先把 19 线全部算完初值，才能做换乘枢纽层位求解 ——
    #    层位是「跨线路」的约束，逐线处理时看不到别条线在同一站的埋深。
    for line in src['lines']:
        ref = line['ref']
        sts = line['stations']
        for s in sts:
            nm, kind = s['name'], s['kind']
            s['groundElev'] = gfn(ref, nm)
            if kind == 'bridge':
                if nm in MEASURED_ELEVATED:
                    h, note = MEASURED_ELEVATED[nm]
                    s['elevSrc'], s['note'] = 'A', note
                else:
                    h = 9.5
                    s['elevSrc'], s['note'] = 'B', '高架站，按桥梁净高推算'
                s['tunnelElev'] = round(s['groundElev'] + h, 1)
                s['burial'] = round(-h, 1)
                s['layer'] = 0
            else:
                if nm in MEASURED_BURIAL:
                    dep, note = MEASURED_BURIAL[nm]
                    s['elevSrc'], s['note'] = 'A', note
                    s['layer'] = DEEP_LAYERS.get(nm, 2)
                else:
                    layer = DEEP_LAYERS.get(nm, 2)
                    dep = LAYER_BURIAL[layer]
                    if s['xp'] and dep < 20:
                        dep += 1.5
                    s['elevSrc'] = 'B'
                    s['layer'] = layer
                    s['note'] = '地下 %d 层，按结构层数推算' % layer
                s['burial'] = round(dep, 1)
                s['tunnelElev'] = round(s['groundElev'] - dep, 1)
        lines.append(line)

    # ---------------- 第 1.5 遍：换乘枢纽层位求解（跨线路） ----------------
    hub_n, gap_hist, unresolved = assign_interchange_layers(lines)
    print('换乘枢纽分层：%d 个枢纽，层距分布 %s，未解 %d 个'
          % (hub_n, dict(sorted(gap_hist.items())), len(unresolved)))
    if unresolved:
        print('  ⚠️ 未能满足全部约束的枢纽：', unresolved)

    # ---------------- 第 2 遍：坡度校验 + 路径插值 ----------------
    for line in lines:
        ref = line['ref']
        sts = line['stations']

        # 相邻站间坡度校验：站端点线性坡度 + smoothstep 竖曲线峰值都必须达标
        for i in range(1, len(sts)):
            a, b = sts[i - 1], sts[i]
            if a['kind'] != 'tunnel' or b['kind'] != 'tunnel':
                continue
            dx = max(50.0, b['mile'] - a['mile'])
            grade = (b['tunnelElev'] - a['tunnelElev']) / dx
            if abs(grade) * SMOOTH_PEAK > LAYER_GRADE:
                sign = 1 if grade > 0 else -1
                # 反解：让 smoothstep 峰值正好等于限值
                b['tunnelElev'] = round(a['tunnelElev'] + sign * dx * LAYER_GRADE / SMOOTH_PEAK, 1)
                b['burial'] = round(b['groundElev'] - b['tunnelElev'], 1)
                if b.get('elevSrc') == 'A':
                    b['elevSrc'] = 'C'
                    b['note'] = '坡度收敛后偏离原锚点'
                elif not b.get('stack'):
                    b['elevSrc'] = 'C'
                    b['note'] = '坡度收敛至 30‰ 量级'
                b['adjusted'] = True

        raw = geom.get(ref) or []

        # ⚠️ 里程基准统一（曾导致站点埋深读错，最大 7.07m）
        #   build_lines.py 把站点里程重定基到「首站=0」，
        #   但 geom_cache.json 保留 OSM 原始绝对里程，两套数轴相差常数 base。
        #   不校正时：interp(mile) 用相对里程去查绝对里程的 raw，
        #   等于把「该站上游 72~1607m 处」的埋深当成这一站的 —— 14 号线 base=1606.5m，
        #   东昌路站(15.0m)被读成陆家嘴越江低谷(22.07m)，站点球与管线脱开 7m。
        #   同时 riverCross / rv 标记也一并错位（7 条线越江站误判）。
        if raw and sts:
            _base = None
            # 站点坐标精确落在 raw 顶点上 → 直接得 base；否则退化取最近顶点
            _s0 = sts[0]
            _best, _bd = None, 1e18
            for p in raw:
                dd = (p[0] - _s0['lat']) ** 2 + (p[1] - _s0['lon']) ** 2
                if dd < _bd:
                    _bd, _best = dd, p
                if dd < 1e-12:
                    break
            if _best is not None:
                _base = _best[2] - _s0['mile']
            if _base is not None and abs(_base) > 1e-6:
                raw = [[p[0], p[1], p[2] - _base] for p in raw]

        knots = sorted([(s['mile'], s['burial'], s['groundElev']) for s in sts])
        # 保存「不含越江 dip」的站点值：dip 是连续函数，由 path 循环统一叠加一次，
        # 站点渲染值时也用同一公式取值，二者天然一致（避免双份下压）。
        _knots_raw = list(knots)

        def interp(m):
            if not knots:
                return 15.0, 4.0
            if m <= knots[0][0]:
                return knots[0][1], knots[0][2]
            if m >= knots[-1][0]:
                return knots[-1][1], knots[-1][2]
            for i in range(1, len(knots)):
                m0, b0, g0 = knots[i - 1]
                m1, b1, g1 = knots[i]
                if m <= m1:
                    t = (m - m0) / max(1e-6, m1 - m0)
                    t = t * t * (3 - 2 * t)          # smoothstep = 竖曲线近似
                    return b0 + (b1 - b0) * t, g0 + (g1 - g0) * t
            return knots[-1][1], knots[-1][2]

        crossings = find_crossings(raw)
        # 越江段上方 OSM 往往没有节点，须先按里程补点，否则低谷被抹平
        raw = densify(raw, crossings, RIVER_BAND, RIVER_DENSE)

        def dip_at(mile):
            """越江下压量：以每个穿越点为中心，±RIVER_SPAN 内按 smoothstep 收敛"""
            v = 0.0
            for cm, cd in crossings:
                dm = abs(mile - cm)
                if dm < RIVER_SPAN:
                    # 越靠近河心压得越深：cd 越小（更居中）压得越多
                    k = 1.0 - smoothstep(dm / RIVER_SPAN)
                    depth = RIVER_DIP * (0.55 + 0.45 * (1.0 - cd / CROSS_D))
                    v = max(v, depth * k)
            return v

        # 越江 dip 是**连续函数**，必须全局只叠加一次。
        #   ❌ 曾经把 dip 回写到站点然后又给 path 加一遍 → 双份下压（4 号线杨树浦路
        #      站被压两次，15069→15096 仅 27m 落差 1.6m，坡度冲到 88.9‰）。
        #   ✅ 正确做法：path 顶点的埋深 = interp(不含 dip) + dip_at(同一里程)，
        #      站点球的埋深 = 同一条公式在站点里程处取值 → 两者天然严格相等，
        #      不需要额外「插入锚点」去对齐。
        _siteDip = {}
        for s in sts:
            _dip = dip_at(s['mile'])
            _siteDip[s['mile']] = _dip
            if _dip > 0.05:
                s['burial'] = round(s['burial'] + _dip, 1)
                s['tunnelElev'] = round(s['groundElev'] - s['burial'], 1)
                if s.get('elevSrc') != 'A':
                    s['elevSrc'] = 'C'
                    s['note'] = ((s.get('note') or '') + ' 越江段同步下沉').strip()
        # path 侧统一叠加一次 dip；interp() 必须先恢复成「不含 dip」的站点值，
        # 否则就是双份下压（曾导致 4 号线杨树浦路站坡度 88.9‰）。
        knots = list(_knots_raw)

        # 陡坡段加密采样：避免「100m 抽稀放大 smoothstep 斜率峰值」造成的假超限
        # （6 号线博兴路→五莲路 938m 抬升 24.5m，实测 55/58‰；加密后回到限内）
        # 说明：加密不改变曲线形状，只是让「单点坡度」逼近真实导数。
        raw = densify_steep(raw, interp, LAYER_GRADE, 25.0, SMOOTH_PEAK)

        path = []
        for la, lo, mile in raw:
            bur, gr = interp(mile)
            # dip 全局只叠加一次（knots 已恢复为不含 dip 的站点值）
            bur += dip_at(mile)
            path.append([round(mile, 1),
                         round((lo - LON0) * MX, 1),
                         round((la - LAT0) * MY, 1),
                         round(bur, 1), round(gr, 1)])
        # 越江区段（里程区间），供 2D 纵断面绘制越江色带
        spans = []
        for cm, cd in crossings:
            a, b = cm - RIVER_BAND, cm + RIVER_BAND
            if spans and a - spans[-1][1] < RIVER_BAND:
                spans[-1][1] = round(b, 1)
            else:
                spans.append([round(a, 1), round(b, 1)])
        line['riverSpans'] = spans
        line['riverCross'] = [[round(cm, 1), round(cd)] for cm, cd in crossings]

        # 在站点里程处**插入精确顶点**：smoothstep 弧段内两侧插值偏差可达 1m 级
        # （实测 4 号线杨树浦路 -1.24m），站点球会明显离开管线。
        # 做法是按站点里程对 path 做一次二分插入，顶点值直接取该站的 burial，
        # 保证「站点值 == path 顶点值」严格成立。
        _inserted = 0
        for s in sorted(sts, key=lambda z: z['mile']):
            sm = s['mile']
            if not path or sm <= path[0][0] or sm >= path[-1][0]:
                continue
            # 找插入位置
            lo, hi = 0, len(path) - 1
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if path[mid][0] <= sm:
                    lo = mid
                else:
                    hi = mid
            if abs(path[lo][0] - sm) < 1e-6:
                path[lo][3] = round(s['burial'], 1)
                path[lo][4] = round(s['groundElev'], 1)
                continue
            a, b = path[lo], path[hi]
            # ⚠️ 与站点里程过近（相邻顶点间距 < STEP_SNAP）时不能新插点：
            #    两个顶点间距 < decimate 的采样步长，后一个会被抽稀掉，
            #    插入等于白做（实测 4 号线 15095.7 vs 15096 相距 0.3m → 被丢）。
            #    这种情形直接把最近顶点的里程改到站点里程并写入站点值。
            if min(abs(a[0] - sm), abs(b[0] - sm)) < STEP_SNAP:
                k = lo if abs(a[0] - sm) <= abs(b[0] - sm) else hi
                path[k] = [round(sm, 1), path[k][1], path[k][2],
                           round(s['burial'], 1), round(s['groundElev'], 1)]
                continue
            t = (sm - a[0]) / max(1e-6, b[0] - a[0])
            path.insert(lo + 1, [round(sm, 1),
                                 round(a[1] + (b[1] - a[1]) * t, 1),
                                 round(a[2] + (b[2] - a[2]) * t, 1),
                                 round(s['burial'], 1),
                                 round(s['groundElev'], 1)])
            _inserted += 1
        if _inserted:
            anchors = [s['mile'] for s in sts]
        else:
            anchors = None

        # 陡坡区间也必须按密步长保留，否则加密白做（decimate 会按 100m 再抽掉）
        _steep_zones = []
        for i in range(1, len(path)):
            a2, b2 = path[i - 1], path[i]
            dm2 = b2[0] - a2[0]
            if dm2 <= 1e-6:
                continue
            if abs(b2[3] - a2[3]) * SMOOTH_PEAK / dm2 > LAYER_GRADE:
                _steep_zones.append((a2[0], b2[0]))
        if _steep_zones:
            zones_all = sorted([tuple(z) for z in spans] + _steep_zones)
            spans_dec = []
            for za, zb in zones_all:
                if spans_dec and za - spans_dec[-1][1] < RIVER_BAND:
                    spans_dec[-1][1] = max(spans_dec[-1][1], zb)
                else:
                    spans_dec.append([za, zb])
        else:
            spans_dec = spans

        path = decimate(path, SAMPLE_STEP, spans_dec, RIVER_DENSE, anchors)
        total += len(path)

        # 站点是否紧邻江面（用于提示框标注「越江段」）
        for s in sts:
            s['rv'] = min([abs(s['mile'] - cm) for cm, _ in crossings] or [1e9]) < RIVER_BAND

        line['path'] = path
        _bs = [s['burial'] for s in sts] + [p[3] for p in path]
        line['maxBurial'] = round(max(_bs), 1) if _bs else 0.0
        line['minBurial'] = round(min((s['burial'] for s in sts), default=0), 1)
        dp = max(sts, key=lambda s: s['burial'])
        line['deepest'] = dp['name']
        line['deepestBurial'] = dp['burial']
        line['maxElev'] = round(max(p[4] for p in path), 1) if path else 0.0
        line['minElev'] = round(min(p[4] - p[3] for p in path), 1) if path else 0.0

    src['lines'] = lines
    # 黄浦江河道（供 3D 江面绘制，OSM way 47088277 中心线 171 点，抽稀到 ~120 m）
    rv = river_line()
    rv_slim = rv if len(rv) <= 260 else rv[::2]
    src['water'] = {
        'name': '黄浦江',
        'width': 420,          # 市区段河宽约 400~500 m，取保守 420 m
        'pts': [[round(a, 5), round(b, 5)] for a, b in rv_slim],
        'src': 'OpenStreetMap way 47088277（ODbL）',
    }

    src['meta']['stationCount'] = sum(len(l['stations']) for l in lines)
    src['meta']['pathPoints'] = total
    src['meta']['sampleStep'] = SAMPLE_STEP
    src['meta']['disclaimer'] = (
        '平面走向 / 累计里程 / 换乘 / 隧道-高架敷设方式：OpenStreetMap 实测（ODbL）。'
        '地面高程：Open-Meteo 30 m DEM 九点环采样中位数去噪。'
        '越江段：以黄浦江河道中心线法向侧别翻转判定真实穿越点，'
        '按河床覆土 ≥1.0 倍盾构外径的工程惯例叠加下压。'
        '轨面高程：A=公开工程资料锚点，B=按车站结构层数推算，C=按 30‰ 坡度约束插值；'
        '三者均非工程档案实测，仅供形态参考。'
    )
    fp = os.path.join(DATA, 'lines_viz.json')
    json.dump(src, open(fp, 'w', encoding='utf-8'), ensure_ascii=False,
              separators=(',', ':'))
    print('written %s %.0f KB, path %d' % (fp, os.path.getsize(fp) / 1024, total))
    for l in lines:
        print('%-9s 最深 %-12s %5.1f m │ %5.1f km │ %2d 站 │ %3d 点'
              % (l['ref'], l['deepest'], l['maxBurial'], l['length'] / 1000,
                 len(l['stations']), len(l.get('path', []))))


if __name__ == '__main__':
    main()