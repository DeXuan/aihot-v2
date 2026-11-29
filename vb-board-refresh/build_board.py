# -*- coding: utf-8 -*-
"""码上创投稿项目价值创意看板 - 单文件HTML生成器
数据源: vb.csdn.net 官方接口 (products_raw.json, stats已内嵌)
产出: vb-board/index.html  (零外链自包含)
"""
import json, math, html, collections, datetime, os, re, sys, urllib.request

SRC = 'products_raw.json'
STATS_SRC = 'stats_raw.json'
HIST_DIR = 'history'
LINKS_SRC = 'link_status.json'
OUT = 'vb-board/index.html'
API_PRODUCTS = 'https://vb.csdn.net/api/products?tab=hot&sort=hot&page=1&pageSize=500&all=true'
API_STATS = 'https://vb.csdn.net/api/stats'
UA = 'Mozilla/5.0 (aihot-board-refresh)'

def _get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    return urllib.request.urlopen(req, timeout=60).read()

def fetch(refetch=False):
    """拉取官方接口数据（--refetch 强制重抓；默认本地文件缺失才抓）。"""
    if refetch or not os.path.exists(SRC):
        open(SRC, 'wb').write(_get(API_PRODUCTS))
        print('fetched products ->', SRC)
    if refetch or not os.path.exists(STATS_SRC):
        open(STATS_SRC, 'wb').write(_get(API_STATS))
        print('fetched stats ->', STATS_SRC)

if __name__ == '__main__' and ('--fetch' in sys.argv or '--refetch' in sys.argv):
    fetch(refetch='--refetch' in sys.argv)
for i, a in enumerate(sys.argv):
    if a == '--out' and i + 1 < len(sys.argv):
        OUT = sys.argv[i + 1]

def load_history():
    """读取 history/snap-YYYY-MM-DD.json，按日期排序返回 [(date, dict)]。"""
    snaps = []
    if os.path.isdir(HIST_DIR):
        for f in sorted(os.listdir(HIST_DIR)):
            m = re.match(r'snap-(\d{4}-\d{2}-\d{2})\.json$', f)
            if m:
                try:
                    snaps.append((m.group(1), json.load(open(os.path.join(HIST_DIR, f), encoding='utf-8'))))
                except Exception:
                    pass
    return snaps

def linkcheck(projects, workers=16, timeout=6):
    """并发探测全部项目链接：GET + Range 头（只取状态码不读正文）。返回 {name: status}。"""
    from concurrent.futures import ThreadPoolExecutor
    import urllib.error, socket

    def probe(url):
        try:
            url = ''.join(url.split())  # 去除空白/控制字符（脏投稿 URL）
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Range': 'bytes=0-0'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return getattr(r, 'status', 200)
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return 0  # 无响应/超时/URL 无效

    items = [(p['name'].strip(), p['_url']) for p in projects if p['_url']]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        codes = dict(zip((n for n, _ in items), ex.map(lambda it: probe(it[1]), items)))
    return codes

def save_link_status(date, codes):
    json.dump({'date': date, 'codes': codes}, open(LINKS_SRC, 'w', encoding='utf-8'), ensure_ascii=False)

def load_link_status():
    """返回 (codes, date)。兼容平铺旧格式。"""
    try:
        d = json.load(open(LINKS_SRC, encoding='utf-8'))
        if isinstance(d, dict) and 'codes' in d:
            return d['codes'], d.get('date')
        return d, None
    except Exception:
        return {}, None

def save_snapshot(projects, today):
    """当前去重项目的互动数据建档，同日覆盖，保留最近 12 期。"""
    os.makedirs(HIST_DIR, exist_ok=True)
    snap = {p['name'].strip(): {'vw': p.get('viewCount') or 0, 'vo': p.get('voteCount') or 0,
                                'sh': p.get('shareCount') or 0, 'rn': p.get('ratingCount') or 0,
                                'cm': p.get('commentCount') or 0}
            for p in projects}
    json.dump(snap, open(os.path.join(HIST_DIR, f'snap-{today}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    snaps_f = sorted(f for f in os.listdir(HIST_DIR) if re.match(r'snap-\d{4}-\d{2}-\d{2}\.json$', f))
    for f in snaps_f[:-12]:
        os.remove(os.path.join(HIST_DIR, f))

# ---------------- 数据准备 ----------------
raw = json.load(open(SRC, encoding='utf-8'))

best = {}
for p in raw:
    k = p['name'].strip()
    if k not in best or (p['voteCount'] or 0) > (best[k]['voteCount'] or 0):
        best[k] = p
projects = list(best.values())

# ---------------- 历史快照与周环比 ----------------
TODAY = datetime.date.today().isoformat()
snaps = load_history()
prev = next(((d, s) for d, s in reversed(snaps) if d != TODAY), None)  # 最近一期非当日快照
if '--refetch' in sys.argv:
    save_snapshot(projects, TODAY)

DELTAS, DELTA_DATE = {}, None
if prev:
    DELTA_DATE = prev[0]
    for p in projects:
        cur = prev[1].get(p['name'].strip())
        if cur:
            dvw = (p.get('viewCount') or 0) - (cur.get('vw') or 0)
            dvo = (p.get('voteCount') or 0) - (cur.get('vo') or 0)
            if dvw or dvo:
                DELTAS[p['name'].strip()] = [dvw, dvo]

# 浏览趋势序列：过去各期快照（不含当日）+ 当前值
PAST_SNAPS = [(d, s) for d, s in snaps if d != TODAY]

def next_monday(today):
    """下次自动刷新日期（周一 07:33）。"""
    d = datetime.date.fromisoformat(today)
    days_ahead = (0 - d.weekday()) % 7 or 7
    return (d + datetime.timedelta(days=days_ahead)).isoformat()

NEXT_REFRESH = next_monday(TODAY)


def hist_series(name, current_vw):
    pts = [s.get(name, {}).get('vw') for _, s in PAST_SNAPS]
    return [(v if v is not None else current_vw) for v in pts] + [current_vw]

def sparkline(series, w=64, h=18):
    """近 N 期浏览趋势迷你线：少于 3 期不渲染。"""
    vs = series[-12:]
    if len(vs) < 3:
        return ''
    mx, mn = max(vs), min(vs)
    rng = (mx - mn) or 1
    pts = ' '.join(
        f'{i * w / (len(vs) - 1):.1f},{(h - 2 - (v - mn) / rng * (h - 4)):.1f}'
        for i, v in enumerate(vs))
    lx, ly = w, h - 2 - (vs[-1] - mn) / rng * (h - 4)
    return (f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="近 {len(vs)} 期浏览量趋势">'
            f'<polyline points="{pts}" fill="none" stroke="var(--acc)" stroke-width="1.5" stroke-opacity=".75"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="2" fill="var(--acc)"/></svg>'
            f'<span class="spark-k">近 {len(vs)} 期浏览</span>')

def norm_url(u):
    if not u:
        return ''
    if u.startswith('http'):
        return u
    if u.startswith('/'):
        return 'https://vb.csdn.net' + u
    return 'https://' + u

def value_score(p):
    return (2 * math.log1p(p.get('viewCount') or 0)
            + 3 * math.log1p(p.get('shareCount') or 0)
            + 2 * math.log1p(p.get('commentCount') or 0)
            + 1 * math.log1p(p.get('voteCount') or 0))

def integrity_flag(p):
    v, vw = p.get('voteCount') or 0, p.get('viewCount') or 0
    return v >= 50 and vw >= 1 and v > vw * 1.5

for p in projects:
    p['_url'] = norm_url(p.get('url'))
    p['_vs'] = round(value_score(p), 2)
    p['_flag'] = integrity_flag(p)

# ---------------- 异常侦测（规则引擎） ----------------
def detect_anomalies(projects):
    """三类确定性异常：价值-浏览背离 / 单周暴涨 / 拉票嫌疑。返回 (anomalies, by_name)。"""
    out = []
    by = {}
    for p in projects:
        vw, vo, sc = p.get('viewCount') or 0, p.get('voteCount') or 0, p['_vs']
        flags = []
        # ① 价值-浏览背离：价值分高但浏览极低（高互动低曝光 = 可能被埋没的优质项目）
        if sc >= 12 and vw < 60:
            flags.append('divergence')
            out.append({'name': p['name'].strip(), 'kind': 'divergence',
                        'text': f"价值分 {sc:.1f} 但仅 {vw} 次浏览——高互动低曝光，可能被埋没"})
        # ② 单周暴涨：有上一期快照且浏览增长 ≥ 200%
        if prev:
            cur = prev[1].get(p['name'].strip())
            pvw = (cur or {}).get('vw', 0) if cur else 0
            if pvw >= 20 and vw >= pvw * 3:
                flags.append('surge')
                out.append({'name': p['name'].strip(), 'kind': 'surge',
                            'text': f"浏览 {pvw} → {vw}（+{round((vw - pvw) / pvw * 100)}%）单周暴涨"})
        # ③ 拉票嫌疑：票数 > 浏览 1.5 倍且 ≥ 50 票
        if vo >= 50 and vw >= 1 and vo > vw * 1.5:
            flags.append('voteabuse')
            out.append({'name': p['name'].strip(), 'kind': 'voteabuse',
                        'text': f"{vo} 票 / {vw} 浏览（票浏览比 {vo / vw:.1f}）疑似集中拉票"})
        if flags:
            by[p['name'].strip()] = flags
    return out, by

ANOMALIES, ANOM_BY = detect_anomalies(projects)

# ---------------- 洞察生成（规则引擎，确定性可复现） ----------------
def build_insights(projects):
    """把当前数据集转成可读结论。全部为确定性规则，无外部依赖。"""
    out = []
    if not projects:
        return out
    top = projects[:5]
    out.append({'k': 'headline', 'text':
        f"当前数据集 {len(projects)} 个项目，价值分榜首「{top[0]['name']}」（{top[0]['_vs']:.1f}），"
        f"覆盖 {len(set(p['category'] for p in projects))} 个赛道、"
        f"{len(set((p.get('buildToolName') or '未标注') for p in projects))} 款构建工具。"})
    # 最大黑马：浏览最低但价值分最高的前 3 个
    dark = sorted([p for p in projects if (p.get('viewCount') or 0) < 300],
                  key=lambda x: -x['_vs'])[:3]
    if dark:
        out.append({'k': 'darkhorse', 'text':
            '低曝光高价值（浏览<300 但价值分领先）：' + '；'.join(
                f"「{p['name']}」{p['category']} 价值 {p['_vs']:.1f} / 浏览 {p.get('viewCount') or 0}" for p in dark)})
    # 赛道集中度
    cc = collections.Counter(p['category'] for p in projects)
    if cc:
        c1, n1 = cc.most_common(1)[0]
        out.append({'k': 'category', 'text':
            f"赛道最密集：{c1}（{n1} 个，占 {n1 / len(projects) * 100:.0f}%）；"
            f"共 {len(cc)} 个赛道。"})
    # 工具分布
    tc = collections.Counter((p.get('buildToolName') or '未标注') for p in projects)
    if tc:
        t1, m1 = tc.most_common(1)[0]
        out.append({'k': 'tool', 'text':
            f"构建工具首位：{t1}（{m1} 个，占 {m1 / len(projects) * 100:.0f}%）。"})
    # 异常汇总
    if ANOMALIES:
        kinds = collections.Counter(a['kind'] for a in ANOMALIES)
        desc = {'divergence': '高互动低曝光', 'surge': '单周暴涨', 'voteabuse': '疑似拉票'}
        out.append({'k': 'anomaly', 'text':
            '异常侦测：' + '，'.join(f"{desc[k]} {v} 个" for k, v in kinds.items()) +
            f"，共 {len(ANOMALIES)} 条，详见异常清单。"})
    # 创意集中度
    rated = [p for p in projects if (p.get('ratingCount') or 0) > 0]
    if rated:
        cr_hi = sum(1 for p in rated if (p.get('avgRatings') or {}).get('creativity', 0) >= 4.5)
        out.append({'k': 'creativity', 'text':
            f"社区评分覆盖 {len(rated)} 个项目，其中创意分 ≥4.5 的 {cr_hi} 个"
            f"（{cr_hi / len(rated) * 100:.0f}%）。"})
    return out

INSIGHTS = build_insights(projects)

# ---------------- 链接体检 ----------------
OLD_CODES, OLD_DATE = load_link_status()  # 上一次体检结果（用于周 diff）
LINK_CODES, LINK_DATE = load_link_status()
if '--refetch' in sys.argv:
    n_urls = sum(1 for p in projects if p['_url'])
    print(f'linkcheck: probing {n_urls} urls ...')
    LINK_CODES = linkcheck(projects)
    save_link_status(TODAY, LINK_CODES)
    LINK_DATE = TODAY
    print(f'linkcheck done: {sum(1 for c in LINK_CODES.values() if 0 < c < 400)}/{len(LINK_CODES)} alive')
DEAD = {n: c for n, c in LINK_CODES.items() if not (0 < c < 400)}
OLD_DEAD = {n: c for n, c in OLD_CODES.items() if not (0 < c < 400)}
ALIVE_N = sum(1 for p in projects if p['_url'] and p['name'].strip() not in DEAD)
TOTAL_N = sum(1 for p in projects if p['_url'])

by_name = {p['name'].strip(): p for p in projects}

# ---------------- 聚合统计 ----------------
cat_count = collections.Counter(p['category'] for p in projects)
tool_count = collections.Counter(p.get('buildToolName') or '未标注' for p in projects)
plat_count = collections.Counter(p.get('appPlatformLabel') or '其他' for p in projects)
month_count = collections.Counter(p['submittedAt'][:7] for p in projects)
stats = {
    'total': len(raw), 'dedup': len(projects),
    'cats': len(cat_count), 'tools': len([t for t in tool_count if t != '未标注']),
    'cat_count': sorted(cat_count.items(), key=lambda x: -x[1]),
    'tool_count': sorted(tool_count.items(), key=lambda x: -x[1]),
    'plat_count': sorted(plat_count.items(), key=lambda x: -x[1]),
    'month_count': sorted(month_count.items()),
}

# ---------------- 编辑榜单 ----------------
VALUE_BLURB = {
    '徒步组队社': '6004 次浏览全场第一：路线库 + 队友一键成团，把「周末去哪、跟谁去」一次解决，WorkBuddy 生态的标杆作。',
    '书市雷达': '校园二手书就近撮合，「下课就能当面交易」的切口极准——不碰物流、不做支付，只解决信息与距离。',
    '校内实习兼职信息发布': '真实部署在腾讯云上的校园应用，5186 次浏览印证了实习信息差这个刚需痛点。',
    '跑线推荐': '按配速与路况推荐跑步路线，健身 × 城市 LBS 的组合让它从一众「打卡 App」里跳了出来。',
    '骑行城市线': '骑行路线与补给点推荐，把「骑到哪补水」这种细节都纳入产品设计，城市探索味十足。',
    '旧物捐赠地图': '公益 × LBS：附近捐赠点与上门回收一站查询，4922 次浏览说明「想捐不知道捐哪」是普遍痛点。',
    '流浪助养台': '流浪动物救助信息与临时寄养对接，情感浓度与实用价值兼备的公益基础设施。',
    '露营装备单': '按人数与天气动态生成露营清单——把「出发前焦虑」交给算法，决策自动化的小而美样本。',
    '饭搭子计划': '48 次分享全场第二：同城拼饭按口味与距离智能匹配，「找搭子」这件事终于有了专属工具。',
    '装点准': '610 票为全场最高，但浏览仅 218 次（票/浏览比 2.8，⚠疑似集中拉票）。项目本身是真实上架的微信小程序，户外装备 / 活动 / 线路一体化管理，工程完成度是真实的。',
    'BUG急诊室': '分享 26 次：把报错栈变成一张「急诊诊断书」，可导出带二维码的图片——开发者工具里罕见的自传播设计。',
    '热量一眼过': '食堂菜品拍照估热量，42 次分享：把 CV 塞进打饭排队的 10 秒里，场景选得漂亮。',
    '私教拼搭': '健身房私教课拼人更划算——「拼单」逻辑从电商迁移到线下课程，消费决策类的好切口。',
    '篮搭一下': '约球、凑人、订场地三合一，「找到同校球友」这个低频但高粘性的场景被稳稳接住。',
    '本杀开黑台': '剧本杀 / 狼人杀一键组局补人，组局工具里传播属性最强的一类。',
    '招领雷达': '校园失物招领按地理位置聚合，「附近捡到的先看到」——一条排序规则就解决了信息错配。',
    '食堂拼团王': '同楼同宿舍更快成团：把团购粒度细化到宿舍楼，校园版的「拼多多拼小圈」。',
    '遛宠圈': '同城遛宠搭子与路线分享，宠物社交里最轻的切入姿势。',
    '志愿时长本': '志愿活动签到与时长自动记账，公益组织最缺的那块「数字化表格」。',
    '推理剧本杀': '152 票 + 真实部署的多人在线推理游戏：Socket.IO 实时房间、搜证、投票、回放一应俱全，是全场工程完成度最高的作品之一。',
}
CREATIVE_BLURB = {
    'BUG急诊室': '把报错排查隐喻成一次「看诊」：分诊级别、主诉、体征、处方、忌口——AI 应用里少见的完整世界观设计，隐喻贯穿到分享二维码的每个细节。',
    '推理剧本杀': '用 vibe coding 做实时多人在线游戏：3-5 人房间、多幕剧情、搜证讨论、投票指认、对局回放，还带管理员后台——「AI 生成」的天花板被它抬高了。',
    '热量一眼过': 'CV 不识万物，只识食堂菜：拍照 → 热量估算，把模型能力收窄到一个 10 秒场景里，反而做出了可用性。',
    '今日练/Fit Today': '「去选择化」的 AI 健身教练：不给你动作库让你拼凑，直接替你决定今天练什么、练多重——在人人做加法的时代反着做减法。',
    '情绪调节': '情绪急救角落「心晴」：10 秒记录此刻、3 分钟缓下来、7 天曲线看见起伏——不打分、不打卡、不上传，产品设计克制得像一首短诗。',
    '微调AI生成的HTML演示文稿': '专治 AI 生成内容「好看但改不动」：SlideCraft 让你微调 AI 生成的演示文稿而不是重新生成，戳中了 AIGC 工作流的真实断点。',
    '老奶休闲游戏区': '给奶奶做的解压小游戏合集——整个广场 453 份投稿里，适老化视角仅此一份，温度即创意。',
    '明美企业园区网络管理与方案查询系统开发': '单文件离线网页承载整套企业网络方案：三层拓扑可视化、VLAN 检索、华为配置脚本一键复制——毕业设计级的硬核，vibe coding 也能产出「工程师文档」。',
    '徒步用时估算': '登山界 Naismith 法则的浏览器化：距离 + 爬升 + 体能系数 → 预计用时，「避免天黑还在山上」这句产品文案值五星。',
    '野外方向辨识': '输入纬度日期时刻，算太阳方位角告诉你影子指向——把野外求生知识变成了一段可计算的代码。',
    '洗护标签解读': '衣物洗护符号翻译器：点选标签符号立刻看含义——「洗坏一件衣服的代价，比看这一页高得多」，洞察与文案俱佳。',
    '装点准': '全场唯一真实上架的微信小程序（微信搜「装点准」）：户外装备、活动与线路管理，从投稿直接走到了真实用户手里。',
    '招领雷达': '失物招领 × 地理聚合：一条「附近捡到的先看到」的排序规则，胜过一屏无关信息流。',
    '跑鞋里程账本': '给每双跑鞋记账：中底 500-800 公里衰减的常识变成换鞋提醒——跑步知识的算法化代表作。',
    '领养前检查清单': '反冲动领养设计：十项必查全勾完才生成「领养承诺卡」，用流程设计对抗二次遗弃，公益产品思维的教科书。',
    '露营装备单': '人数 × 天气 → 装备清单：把「问老驴」的经验固化为参数化生成。',
    '课堂点名-积分器': '随机点名 + 选组加分，让课堂过程考核「可见可管理」——教学工具箱里被忽视多年的小钉子，被拔掉了。',
    '性格颜色测试': '十道情境题 → 四色性格模型，破冰社交的轻心理学工具，完成度远超同类玩具。',
    '化学方程式配平': '十二道配平题选系数即判对错，K12 交互练习的最小可行形态。',
    '记忆序列': '四盏灯的工作记忆测试：大多数人撑到 7-9 位——把认知科学实验做成了 30 秒小游戏。',
}
HORSE_BLURB = {
    '风寒指数': '气温 × 风速 → 体感温度与冻伤风险时间，冬天出门前看一眼，比只看气温靠谱。创意评分 4.8。',
    '徒步补水计划': '按体重、时长、气温、强度估算需水量并换算瓶数——夏天长线最容易忽略的风险，被算清楚了。创意评分 4.8。',
    '冰箱库存管理': '食材按临期排序、过期标红——「少扔烂掉的」这个朴素目标，值得一个顺手的工具。创意评分 4.8。',
    '水电抄表记录': '抄表 → 自动算用量、环比与费用，近半年柱状趋势——租房核账的刚需小件。创意评分 4.8。',
    '家电能耗估算': '功率 × 时长 → 月度电费，多台累加排序：先看清到底是谁在偷电。创意评分 4.7。',
    '低碳打卡': '八项低碳行为按减排系数折算克数——把「环保」翻译成可累积的数字。创意评分 4.5。',
    '七分钟训练': '12 个自重动作、30 秒训练 + 10 秒间歇自动轮转，宿舍办公室即开即练。创意评分 4.7。',
    '1RM 负重估算': 'Epley / Brzycki 双公式推算单次极限并生成百分比训练重量表——健身知识算法化的标品。创意评分 4.7。',
    '蛋白质摄入计算': '体重 × 目标 → 每日蛋白区间 → 折算成鸡蛋鸡胸份量，不用再背系数。创意评分 4.9。',
    '健身房器械指南': '14 件常见器械的目标肌群、调节方式与常见错误——第一次进健身房的人需要这份说明书。创意评分 4.8。',
    '运维机房巡检助手': 'Agent × MCP 赛道：巡检录入、台账 CSV 导出、日志关键词筛选，单 HTML 开箱即用，解决两班倒交接断层。创意评分 4.9。',
    '化学方程式配平': 'K12 交互练习的最小可行形态：选系数即判对错，答完即给讲解。创意评分 4.8。',
}
VALUE_TOP = sorted(projects, key=lambda p: p['_vs'], reverse=True)[:15]
CREATIVE_TOP = ['BUG急诊室', '推理剧本杀', '热量一眼过', '今日练/Fit Today', '情绪调节',
                '微调AI生成的HTML演示文稿', '老奶休闲游戏区', '明美企业园区网络管理与方案查询系统开发',
                '徒步用时估算', '野外方向辨识', '洗护标签解读', '装点准', '招领雷达',
                '跑鞋里程账本', '领养前检查清单']
HORSE_TOP = ['风寒指数', '徒步补水计划', '冰箱库存管理', '水电抄表记录', '家电能耗估算',
             '低碳打卡', '七分钟训练', '1RM 负重估算', '蛋白质摄入计算', '健身房器械指南',
             '运维机房巡检助手', '化学方程式配平']

TRENDS = [
    {'key': 'dazi', 'color': '#f06a9b', 'icon': 'people',
     'title': '搭子经济 · 一键成团',
     'sub': '匹配能力从大平台下放到一个个小场景',
     'insight': '「匹配」不再是大平台的专属能力——饭搭子、球搭子、本杀搭子、遛宠搭子、私教搭子，一个个细小场景被独立做成组局工具。门槛低、传播快，是本届投稿中最密集的产品形态（7+ 个同类项目）。',
     'reps': ['饭搭子计划', '徒步组队社', '篮搭一下', '本杀开黑台', '遛宠圈', '私教拼搭', '食堂拼团王']},
    {'key': 'know', 'color': '#4fc3c8', 'icon': 'calc',
     'title': '知识算法化 · 专业法则装进浏览器',
     'sub': '老法师经验 → 即开即用的单页计算器',
     'insight': 'Naismith 徒步法则、太阳方位角定向、Epley/Brzycki 极限公式——把户外与健身领域的专业经验翻译成零账号、零后端的知识计算器。它们曝光不高，却是全场完成度最扎实的一批作品。',
     'reps': ['徒步用时估算', '野外方向辨识', '风寒指数', '1RM 负重估算', '蛋白质摄入计算', '家电能耗估算']},
    {'key': 'good', 'color': '#f0a860', 'icon': 'heart',
     'title': '科技向善 · 公益的数字化补位',
     'sub': '不谈概念，直接补信息差',
     'insight': '公益赛道没有一句 AI 概念：捐赠点地图、流浪动物对接、反冲动领养清单、志愿时长记账——用最朴素的表单与地图，补上公益组织最缺的数字化基础设施。',
     'reps': ['旧物捐赠地图', '流浪助养台', '领养前检查清单', '低碳打卡', '志愿时长本']},
    {'key': 'ai', 'color': '#4f8cff', 'icon': 'spark',
     'title': '场景 AI 化 · 把 AI 塞进 10 秒痛点',
     'sub': 'AI 从「能对话」走向「替你做完」',
     'insight': 'AI 不再是页面里的一只对话框，而是体验本身：报错栈变成急诊诊断书、食堂拍照即出热量、教练直接替你决定今天练什么。AI 产品的竞争力正在从对话能力转向决策接管。',
     'reps': ['BUG急诊室', '热量一眼过', '今日练/Fit Today', '微调AI生成的HTML演示文稿', '推理剧本杀']},
]

for lst in (CREATIVE_TOP, HORSE_TOP):
    for n in lst:
        if n not in by_name:
            print('!! MISSING:', n)

# ---------------- 本周速览 ----------------
def build_changelog():
    """周变化摘要：价值榜进出 + 链接失效/恢复。需上一期快照与上一次体检。"""
    if not prev or not OLD_CODES or OLD_DATE == TODAY:
        return ''

    def prev_score(name):
        s = prev[1].get(name) or {}
        vw, sh, vo, cm = s.get('vw', 0), s.get('sh', 0), s.get('vo', 0), s.get('cm', 0)
        if not (vw or sh or vo):
            return -1
        return 2 * math.log1p(vw) + 3 * math.log1p(sh) + 2 * math.log1p(cm) + math.log1p(vo)

    prev_top = sorted(prev[1].keys(), key=prev_score, reverse=True)[:15]
    cur_top = [p['name'].strip() for p in VALUE_TOP]
    entered = [n for n in cur_top if n not in prev_top]
    exited = [n for n in prev_top if n not in cur_top]
    new_fail = sorted(n for n in DEAD if n not in OLD_DEAD)
    recovered = sorted(n for n in OLD_DEAD if n not in DEAD)
    if not (entered or exited or new_fail or recovered):
        return ''
    seg = []
    if entered:
        seg.append(f'<span>价值榜 <b class="up">新进 {len(entered)}</b>：{esc("、".join(entered))}</span>')
    if exited:
        seg.append(f'<span>价值榜 <b class="down">跌出 {len(exited)}</b>：{esc("、".join(exited))}</span>')
    if new_fail:
        seg.append(f'<span>链接 <b class="down">新增失效 {len(new_fail)}</b>：{esc("、".join(new_fail))}</span>')
    if recovered:
        seg.append(f'<span>链接 <b class="up">恢复 {len(recovered)}</b>：{esc("、".join(recovered))}</span>')
    return (f'<div class="changelog" role="status">'
            f'<span class="cl-t">📌 较上期快照（{esc(prev[0])} · 体检 {esc(OLD_DATE)}）</span>'
            f'{"".join(seg)}</div>')

# ---------------- 嵌入数据 ----------------
CAT_COLOR = {'户外': '#4fc3c8', '校园': '#7e9cff', '游戏': '#b07cff', '社交': '#f06a9b',
             '健身': '#5ad07f', '公益': '#ffd166', 'K12': '#ff9f6e', '个人效率': '#4f8cff',
             '研发': '#8ab4f8', '生活': '#f0a860', '学习科研': '#9ad06b', '考试': '#ff8a80',
             '纪念代码': '#c8cdd4', '面试、路演': '#d0bfff', '未分类': '#9aa3ad'}

def clean_desc(p):
    """清洗投稿简介：去【场景】元信息行与样板尾句，截断到 600 字。"""
    d = (p.get('description') or '').strip()
    lines = []
    for ln in d.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('【') or ln.startswith('这是面向'):
            continue
        lines.append(ln)
    txt = '\n'.join(lines).strip()
    if len(txt) > 600:
        txt = txt[:600].rstrip() + '……'
    return txt

def mask_by(by):
    """投稿者名脱敏：邮箱类注册名只保留前 2 位与域名。"""
    by = (by or '').strip()
    if '@' in by:
        name, _, dom = by.partition('@')
        return (name[:2] + '***@' + dom) if len(name) > 2 else '***@' + dom
    return by

def proj_row(p):
    ar = p.get('avgRatings') or {}
    return {'n': p['name'], 'c': p['category'], 't': p.get('buildToolName') or '未标注',
            'p': p.get('appPlatformLabel') or '其他',
            'vw': p.get('viewCount') or 0, 'sh': p.get('shareCount') or 0,
            'cm': p.get('commentCount') or 0, 'vo': p.get('voteCount') or 0,
            'rn': p.get('ratingCount') or 0, 'cr': (p.get('avgRatings') or {}).get('creativity') or 0,
            'sc': p['_vs'], 'u': p['_url'], 'tg': p.get('tagline') or '',
            'd': p['submittedAt'][:10], 'fl': 1 if p['_flag'] else 0,
            'ds': clean_desc(p),
            'dm': [round(ar.get('creativity') or 0, 2), round(ar.get('completeness') or 0, 2),
                   round(ar.get('usefulness') or 0, 2), round(ar.get('experience') or 0, 2)],
            'by': mask_by(p.get('submittedBy')), 'cp': p.get('campaignLabel') or ''}

# ---------------- 站点统计基线（KPI 与实时回退共用） ----------------
try:
    _st = json.load(open(STATS_SRC, encoding='utf-8'))
    N_USERS, N_VOTES, N_VIEWS = _st.get('userCount') or 2135, _st.get('totalVotes') or 2676, _st.get('totalViews') or 56618
except Exception:
    N_USERS, N_VOTES, N_VIEWS = 2135, 2676, 56618

data = {
    'meta': {'gen': datetime.date.today().isoformat(), 'src': 'https://vb.csdn.net/?view=square',
             'total': stats['total'], 'dedup': stats['dedup']},
    'stats': stats,
    'catColor': CAT_COLOR,
    'valueTop': [proj_row(p) | {'b': VALUE_BLURB.get(p['name'], '')} for p in VALUE_TOP],
    'creativeTop': [proj_row(by_name[n]) | {'b': CREATIVE_BLURB.get(n, '')} for n in CREATIVE_TOP if n in by_name],
    'horseTop': [proj_row(by_name[n]) | {'b': HORSE_BLURB.get(n, '')} for n in HORSE_TOP if n in by_name],
    'trends': [{'color': t['color'], 'title': t['title'], 'sub': t['sub'], 'insight': t['insight'],
                'reps': [proj_row(by_name[n]) for n in t['reps'] if n in by_name]} for t in TRENDS],
    'dead': DEAD, 'deadDate': LINK_DATE, 'alive': ALIVE_N, 'linkTotal': TOTAL_N,
    'deltas': DELTAS, 'deltaDate': DELTA_DATE,
    'hist': {p['name'].strip(): hist_series(p['name'].strip(), p.get('viewCount') or 0) for p in projects},
    'blurbMap': dict(VALUE_BLURB),
    'base': {'users': N_USERS, 'votes': N_VOTES, 'views': N_VIEWS},
    'insights': INSIGHTS,
    'anomalies': ANOMALIES,
    'anomBy': ANOM_BY,
    'projects': [proj_row(p) for p in sorted(projects, key=lambda x: -x['_vs'])],
}
data_json = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

def esc(s):
    return html.escape(str(s), quote=True)

def catcolor(c):
    return CAT_COLOR.get(c, '#9aa3ad')

# ---------------- 总览图表 HTML ----------------
def bars(items, color_fn, unit='个'):
    mx = max(v for _, v in items) or 1
    rows = []
    for k, v in items:
        w = max(3, round(v / mx * 100))
        rows.append(
            f'<div class="bar-row"><span class="bar-k">{esc(k)}</span>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{w}%;background:{color_fn(k)}"></div></div>'
            f'<span class="bar-v">{v}<i>{unit}</i></span></div>')
    return ''.join(rows)

cat_bars = bars(stats['cat_count'], catcolor)
TOOLC = {'WorkBuddy': '#4f8cff', '商汤小浣熊': '#f0a860', 'Trae Work': '#b07cff',
         '华为码道': '#ff6d4d', '千问 Work': '#5ad07f', '未标注': '#6b7280'}
tool_bars = bars(stats['tool_count'], lambda k: TOOLC.get(k, '#6b7280'))
plat_stack_items = ''.join(
    f'<div class="stk" style="flex:{v};background:{c}" title="{esc(k)} {v}"></div>'
    for (k, v), c in zip(stats['plat_count'], ['#4f8cff', '#b07cff', '#f0a860', '#6b7280', '#5ad07f']))
plat_legend = ' '.join(
    f'<span class="lg"><i style="background:{c}"></i>{esc(k)} {v}</span>'
    for (k, v), c in zip(stats['plat_count'], ['#4f8cff', '#b07cff', '#f0a860', '#6b7280', '#5ad07f']))
mx_month = max(v for _, v in stats['month_count'])
month_bars = ''.join(
    f'<div class="mo"><div class="mo-bar" style="height:{max(6, round(v / mx_month * 100))}%"><span>{v}</span></div>'
    f'<span class="mo-k">{k.replace("2026-", "")}月</span></div>'
    for k, v in stats['month_count'])

# ---------------- 站点统计基线（KPI 与实时回退共用） ----------------
try:
    _st = json.load(open(STATS_SRC, encoding='utf-8'))
    N_USERS, N_VOTES, N_VIEWS = _st.get('userCount') or 2135, _st.get('totalVotes') or 2676, _st.get('totalViews') or 56618
except Exception:
    N_USERS, N_VOTES, N_VIEWS = 2135, 2676, 56618

KPI = [
    ('投稿总量', stats['total'], '份 · 官方接口全量'),
    ('有效项目', stats['dedup'], '个 · 同名合并去重'),
    ('参与用户', N_USERS, '人 · 注册创作者'),
    ('累计投票', N_VOTES, '票 · 含四维评分'),
    ('累计浏览', N_VIEWS, '次 · 项目页访问'),
    ('覆盖赛道', stats['cats'], '类 · 生活到公益'),
    ('构建工具', stats['tools'], '款 · WorkBuddy 等'),
    ('平台形态', len(stats['plat_count']), '种 · H5 为主'),
]

ICONS = {
    'people': '<path d="M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm0 2c-3.3 0-6 1.8-6 4v2h12v-2c0-2.2-2.7-4-6-4Zm9-2a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-1 2c-.7 0-1.4.1-2 .3 1.2.9 2 2.1 2 3.7v2h4v-2c0-2.2-1.8-4-4-4Z"/>',
    'calc': '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 11h2m3 0h2M8 15h2m3 0h2M8 19h2m3 0h2" stroke="#0a0b0c" stroke-width="2" stroke-linecap="round"/>',
    'heart': '<path d="M12 21S3 14.7 3 8.6C3 5.5 5.4 3 8.4 3c1.7 0 3 .8 3.6 2 .6-1.2 1.9-2 3.6-2 3 0 5.4 2.5 5.4 5.6C21 14.7 12 21 12 21Z"/>',
    'spark': '<path d="M12 2l2.4 6.6L21 11l-6.6 2.4L12 20l-2.4-6.6L3 11l6.6-2.4L12 2Z"/><circle cx="19" cy="19" r="2"/>',
}
trend_cards = []
for t in TRENDS:
    reps = ' '.join(
        f'<a class="rep" href="{esc(by_name[n]["_url"])}" target="_blank" rel="noopener">{esc(n)}</a>'
        for n in t['reps'] if n in by_name)
    trend_cards.append(
        f'<article class="trend" style="--tc:{t["color"]}">'
        f'<div class="trend-head"><span class="trend-ico"><svg viewBox="0 0 24 24" fill="currentColor">{ICONS[t["icon"]]}</svg></span>'
        f'<div><h3>{esc(t["title"])}</h3><p>{esc(t["sub"])}</p></div></div>'
        f'<p class="trend-body">{esc(t["insight"])}</p>'
        f'<div class="trend-reps"><span class="rep-label">代表项目</span>{reps}</div></article>')
trends_html = ''.join(trend_cards)

def delta_badge(name):
    """周环比徽章：有上一期快照时显示浏览/票数变化。"""
    d = DELTAS.get(name)
    if not d:
        return ''
    cls = 'up' if d[0] >= 0 else 'down'
    va = '▲' if d[1] >= 0 else '▼'
    return (f'<span class="delta {cls}" title="较 {DELTA_DATE} 周快照的变化">'
            f'{arrow_sym(d[0])} 周{abs(d[0])} 浏览 · {va} {abs(d[1])} 票</span>')

def arrow_sym(x):
    return '▲' if x >= 0 else '▼'

def dead_chip(name):
    """失效链接标注：链接体检发现异常时显示。"""
    c = DEAD.get(name)
    if c is None:
        return ''
    tip = '无响应或超时' if c == 0 else f'HTTP {c}'
    return (f'<span class="chip dead" title="链接体检（{LINK_DATE}）：{tip}，'
            f'站点可能已下线或拦截了自动检测">⛔ {tip}</span>')

def trend_row(p):
    """周环比徽章 + 浏览趋势迷你线的组合行（无数据时不渲染）。"""
    d = delta_badge(p['n'])
    sp = sparkline(hist_series(p['n'], p['vw']))
    if not d and not sp:
        return ''
    return f'<div class="sparkrow">{d}{sp}</div>'

def rank_card(p, i, kind):
    """kind: value / creative"""
    r = i + 1
    rk = f'<span class="rank r{min(r, 4)}">{r:02d}</span>'
    chips = (f'<span class="chip" style="--cc:{catcolor(p["c"])}">{esc(p["c"])}</span>'
             f'<span class="chip dim">{esc(p["t"])}</span>'
             f'<span class="chip dim">{esc(p["p"])}</span>')
    warn = '<span class="warn" title="票数显著高于浏览量，存在集中拉票可能">⚠ 拉票嫌疑</span>' if p['fl'] else ''
    m = (f'<div class="metrics"><span><b>{p["vw"]:,}</b>浏览</span><span><b>{p["sh"]}</b>分享</span>'
         f'<span><b>{p["cm"]}</b>评论</span><span><b>{p["vo"]}</b>票</span></div>')
    if kind == 'value':
        score = f'<span class="score" title="价值分 = 2·ln浏览 + 3·ln分享 + 2·ln评论 + 1·ln票数">{p["sc"]:.1f}<i>价值分</i></span>'
    else:
        star = f'{p["cr"]:.1f}' if p['cr'] else '—'
        score = f'<span class="score" title="社区创意评分（{p["rn"]} 人评价）">{star}<i>创意评分</i></span>'
    blurb = f'<p class="blurb">{esc(p["b"] or p["tg"])}</p>'
    act = (f'<div class="act"><button class="detail" data-detail="{esc(p["n"])}" '
           f'aria-label="查看{esc(p["n"])}详情">详情</button>'
           f'<a class="go" href="{esc(p["u"])}" target="_blank" rel="noopener">体验 ↗</a></div>')
    return (f'<article class="card list-card" role="listitem">{rk}'
            f'<div class="card-main"><div class="card-top"><h3><a href="{esc(p["u"])}" target="_blank" rel="noopener">{esc(p["n"])}</a></h3>{chips}{warn}{dead_chip(p["n"])}</div>'
            f'{blurb}{m}{trend_row(p)}</div>{score}{act}</article>')

value_cards = ''.join(rank_card(p, i, 'value') for i, p in enumerate(
    [dict(x) for x in data['valueTop']]))
creative_cards = ''.join(rank_card(p, i, 'creative') for i, p in enumerate(
    [dict(x) for x in data['creativeTop']]))
horse_cards_parts = []
for i, p in enumerate([dict(x) for x in data['horseTop']]):
    cr_txt = f'{p["cr"]:.1f}' if p['cr'] else '—'
    horse_cards_parts.append(
        f'<article class="horse" role="listitem"><span class="rank r4">{i + 1:02d}</span>'
        f'<div><h4><a href="{esc(p["u"])}" target="_blank" rel="noopener">{esc(p["n"])}</a>'
        f'<span class="chip" style="--cc:{catcolor(p["c"])}">{esc(p["c"])}</span>'
        f'<button class="detail" data-detail="{esc(p["n"])}" aria-label="查看{esc(p["n"])}详情">详情</button></h4>'
        f'<p>{esc(p["b"])}</p></div>'
        f'<span class="score sm" title="社区创意评分">{cr_txt}<i>创意</i></span></article>')
horse_cards = ''.join(horse_cards_parts)

HTML = None  # built below

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>码上创 · 投稿项目价值创意看板 | AI 晨报 DIY 专栏</title>
<meta name="description" content="CSDN 码上创 vibe building 大赛 453 份投稿全量解析：价值榜 / 创意榜 / 黑马榜、价值×创意四象限、四大跨界风向，附可搜索的全项目浏览器。">
<meta property="og:title" content="码上创 · 投稿项目价值创意看板">
<meta property="og:description" content="453 份 vibe coding 投稿全量解析：价值榜 / 创意榜 / 黑马榜、价值×创意四象限、四大跨界风向与全项目浏览器。">
<style>
:root{--bg:#0a0b0c;--bg2:#0e1013;--card:#14161a;--card2:#171a1f;--line:#24272d;--line2:#2e323a;
--txt:#e8eaed;--sub:#9aa3ad;--dim:#6b7280;--acc:#4f8cff;--acc2:#0f62fe;--amber:#f0a860;
--gold:#f0c040;--silver:#c8cdd4;--bronze:#d09060;--green:#5ad07f;--pink:#f06a9b;
--mono:ui-monospace,'Cascadia Code',Consolas,'Courier New',monospace;
--sans:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei','Segoe UI',sans-serif}
*{margin:0;padding:0;box-sizing:border-box}
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--txt);font-family:var(--sans);line-height:1.6;
background-image:radial-gradient(circle at 15% 0%,rgba(79,140,255,.07),transparent 40%),
radial-gradient(circle at 85% 10%,rgba(240,106,155,.05),transparent 45%)}
a{color:inherit;text-decoration:none}
.wrap{max-width:1380px;margin:0 auto;padding:0 22px}
/* ---- header ---- */
header{padding:34px 0 18px;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;margin-bottom:14px}
.brand .tag{font-size:12px;color:var(--amber);border:1px solid rgba(240,168,96,.4);border-radius:999px;padding:2px 10px;letter-spacing:1px}
.brand a.home{font-size:13px;color:var(--sub)}
.brand a.home:hover{color:var(--acc)}
.brand .sister{font-size:12.5px;color:var(--amber);border:1px dashed rgba(240,168,96,.45);border-radius:999px;padding:2px 12px;transition:.15s}
.brand .sister:hover{background:rgba(240,168,96,.12)}
h1{font-size:clamp(24px,3.4vw,38px);font-weight:800;letter-spacing:.5px}
h1 em{font-style:normal;background:linear-gradient(90deg,#4f8cff,#8ab4f8);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.head-meta{display:flex;flex-wrap:wrap;gap:8px 22px;margin-top:10px;font-size:13px;color:var(--sub)}
.head-meta b{color:var(--txt);font-family:var(--mono);font-weight:600}
.head-meta a{color:var(--acc)}
/* ---- nav ---- */
nav{position:sticky;top:0;z-index:50;background:rgba(10,11,12,.86);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
nav .wrap{display:flex;gap:4px;overflow-x:auto;padding:0 22px}
nav a{padding:13px 16px;font-size:14px;color:var(--sub);white-space:nowrap;border-bottom:2px solid transparent;transition:.2s}
nav a:hover{color:var(--txt)}
nav a.on{color:var(--acc);border-bottom-color:var(--acc)}
/* ---- section ---- */
section{padding:44px 0 8px}
.sec-head{display:flex;align-items:baseline;gap:14px;margin-bottom:20px;flex-wrap:wrap}
.sec-head h2{font-size:22px;font-weight:700}
.sec-head h2 i{font-style:normal;color:var(--acc);font-family:var(--mono);font-size:15px;margin-right:8px}
.sec-head .note{font-size:13px;color:var(--dim)}
/* ---- kpi ---- */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;transition:.2s}
.kpi:hover{border-color:var(--acc);transform:translateY(-2px)}
.kpi b{display:block;font-size:30px;font-family:var(--mono);font-weight:700;line-height:1.2}
.kpi span{font-size:13px;color:var(--txt)}
.kpi i{display:block;font-style:normal;font-size:12px;color:var(--dim);margin-top:2px}
/* ---- method ---- */
.methods{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.method{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px}
.method h3{font-size:15px;color:var(--amber);margin-bottom:8px}
.method p{font-size:13.5px;color:var(--sub)}
.method code{font-family:var(--mono);font-size:12.5px;color:#8ab4f8;background:rgba(79,140,255,.1);padding:1px 6px;border-radius:6px}
/* ---- overview ---- */
.overview{display:grid;grid-template-columns:1.2fr 1fr;gap:14px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px}
.panel h3{font-size:15px;margin-bottom:14px;color:var(--txt)}
.panel h3 small{color:var(--dim);font-weight:400;margin-left:8px;font-size:12px}
.bar-row{display:grid;grid-template-columns:74px 1fr 64px;align-items:center;gap:10px;margin-bottom:7px;font-size:12.5px}
.bar-k{color:var(--sub);text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar-track{background:var(--bg2);border-radius:99px;height:14px;overflow:hidden}
.bar-fill{height:100%;border-radius:99px;min-width:6px;opacity:.85;transition:width 1s ease}
.bar-v{font-family:var(--mono);color:var(--txt)}
.bar-v i{font-style:normal;color:var(--dim);font-size:11px;margin-left:2px}
.plat-stack{display:flex;height:22px;border-radius:99px;overflow:hidden;margin:14px 0 10px}
.stk{height:100%;min-width:8px;transition:flex .5s}
.plat-legend{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:12.5px;color:var(--sub)}
.lg i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:5px}
.months{display:flex;gap:16px;align-items:flex-end;height:120px;padding:6px 4px 0}
.mo{flex:1;display:flex;flex-direction:column;align-items:center;height:100%;justify-content:flex-end}
.mo-bar{width:60%;max-width:56px;background:linear-gradient(180deg,var(--acc),rgba(79,140,255,.35));border-radius:8px 8px 0 0;position:relative;display:flex;justify-content:center;transition:height 1s ease}
.mo-bar span{position:absolute;top:-22px;font-family:var(--mono);font-size:13px;color:var(--txt)}
.mo-k{font-size:12px;color:var(--dim);margin-top:8px}
/* ---- trends ---- */
.trends{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}
.trend{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--tc);border-radius:14px;padding:20px 22px;transition:.2s}
.trend:hover{border-color:var(--tc);transform:translateY(-2px)}
.trend-head{display:flex;gap:14px;align-items:center;margin-bottom:10px}
.trend-ico{width:44px;height:44px;border-radius:12px;background:color-mix(in srgb,var(--tc) 16%,transparent);color:var(--tc);display:flex;align-items:center;justify-content:center;flex:none}
.trend-ico svg{width:24px;height:24px}
.trend h3{font-size:17px}
.trend-head p{font-size:12.5px;color:var(--tc);margin-top:1px}
.trend-body{font-size:13.5px;color:var(--sub);margin-bottom:12px}
.trend-reps{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.rep-label{font-size:12px;color:var(--dim)}
.rep{font-size:12.5px;color:var(--txt);background:var(--bg2);border:1px solid var(--line);padding:3px 11px;border-radius:999px;transition:.15s}
.rep:hover{border-color:var(--tc);color:var(--tc)}
/* ---- rank lists ---- */
.lists{display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:14px}
.list-card{display:flex;gap:14px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;transition:.2s;position:relative}
.list-card:hover{border-color:var(--line2);background:var(--card2);transform:translateY(-2px)}
.rank{font-family:var(--mono);font-size:26px;font-weight:800;color:var(--dim);min-width:44px;line-height:1.1;flex:none}
.rank.r1{color:var(--gold)}.rank.r2{color:var(--silver)}.rank.r3{color:var(--bronze)}
.card-main{flex:1;min-width:0}
.card-top{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin-bottom:6px}
.card-top h3{font-size:16.5px;margin-right:2px}
.card-top h3 a:hover{color:var(--acc)}
.chip{font-size:11.5px;padding:1px 9px;border-radius:999px;border:1px solid color-mix(in srgb,var(--cc,#6b7280) 55%,transparent);color:var(--cc,var(--sub))}
.chip.dim{border-color:var(--line2);color:var(--dim)}
.sparkrow{display:flex;align-items:center;gap:12px;margin-top:6px;flex-wrap:wrap}
.spark{flex:none;opacity:.95}
.live-btn{background:linear-gradient(135deg,#0f62fe,#4f8cff);color:#fff;border:none;border-radius:999px;padding:5px 16px;font-size:13px;font-family:var(--sans);cursor:pointer;transition:.15s}
.live-btn:hover{filter:brightness(1.18)}
.live-btn:disabled{opacity:.6;cursor:wait}
.live-state{font-size:12.5px;color:var(--amber)}
.live-state a{color:var(--acc);text-decoration:underline;cursor:pointer}
.spark polyline{fill:none;stroke:var(--acc);stroke-width:1.5;stroke-opacity:.75}
.spark circle{fill:var(--acc)}
.spark-k{font-size:10.5px;color:var(--dim)}
.changelog{background:rgba(240,168,96,.06);border:1px solid rgba(240,168,96,.28);border-radius:12px;padding:11px 16px;font-size:13px;color:var(--sub);display:flex;gap:6px 18px;flex-wrap:wrap;align-items:baseline;margin-bottom:14px}
.changelog .cl-t{color:var(--amber);font-weight:600}
.changelog b.up{color:var(--green);font-family:var(--mono);font-weight:600;margin:0 3px}
.changelog b.down{color:#ff8a80;font-family:var(--mono);font-weight:600;margin:0 3px}
/* ---- AI insight panel ---- */
.ai-panel{background:var(--card);border:1px solid var(--line);border-left:3px solid var(--amber);border-radius:14px;padding:16px 20px;margin-bottom:14px}
.ai-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.ai-head h3{font-size:16.5px}
.ai-tag{font-size:11.5px;color:var(--dim);font-weight:400;margin-left:6px}
.ai-toggle{margin-left:auto;background:none;border:1px solid var(--line2);color:var(--sub);border-radius:8px;padding:4px 14px;font-size:12.5px;cursor:pointer;font-family:var(--sans);transition:.15s}
.ai-toggle:hover{color:var(--amber);border-color:var(--amber)}
.ai-body{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(340px,100%),1fr));gap:12px}
.ai-item{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:12px 15px}
.ai-item .ai-k{font-size:11.5px;color:var(--amber);letter-spacing:1px;margin-bottom:5px}
.ai-item p{font-size:13.5px;color:var(--txt);line-height:1.75}
.ai-item.headline{border-color:rgba(240,168,96,.4);background:rgba(240,168,96,.05)}
.ai-item.headline .ai-k{color:var(--gold)}
.anom{margin-top:12px;border-top:1px solid var(--line);padding-top:12px}
.anom h4{font-size:13px;color:#ff8a80;margin-bottom:8px}
.anom ul{list-style:none;display:flex;flex-direction:column;gap:5px}
.anom li{font-size:12.5px;color:var(--sub);display:flex;gap:8px;align-items:baseline}
.anom li .ak{flex:none;font-family:var(--mono);font-size:11px;padding:1px 8px;border-radius:999px}
.anom li .ak.divergence{background:rgba(240,168,96,.14);color:var(--amber)}
.anom li .ak.surge{background:rgba(90,208,127,.13);color:var(--green)}
.anom li .ak.voteabuse{background:rgba(255,107,107,.13);color:#ff8a80}
.anom li a{color:var(--acc)}
.anom li a:hover{text-decoration:underline}
/* ---- drill-down ---- */
.drill-hint{font-size:12px;color:var(--dim);margin-left:auto}
.drill-hint b{color:var(--amber)}
.quad-legend .lg{cursor:pointer}
.quad-legend .lg.off{opacity:.35;text-decoration:line-through}
.skip{position:absolute;left:-9999px;top:0;z-index:200;background:var(--acc);color:#fff;padding:9px 18px;border-radius:0 0 10px 0;font-size:14px}
.skip:focus{left:0}
.delta{display:inline-flex;font-size:11.5px;font-family:var(--mono);color:var(--green);letter-spacing:.2px;align-items:center}
.delta.down{color:var(--dim)}
.warn{font-size:11.5px;color:var(--amber);border:1px dashed rgba(240,168,96,.5);border-radius:999px;padding:1px 9px;cursor:help}
.detail{font-size:12px;color:var(--amber);border:1px solid rgba(240,168,96,.4);background:none;border-radius:999px;padding:3px 11px;cursor:pointer;font-family:var(--sans);transition:.15s;flex:none}
.detail:hover{background:rgba(240,168,96,.12);color:var(--amber)}
:where(a,button,input,select):focus-visible{outline:2px solid var(--acc);outline-offset:2px;border-radius:4px}
.blurb{font-size:13px;color:var(--sub);margin-bottom:8px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.metrics{display:flex;gap:14px;font-size:12px;color:var(--dim);flex-wrap:wrap}
.metrics b{color:var(--txt);font-family:var(--mono);font-weight:600;margin-right:3px}
.score{flex:none;text-align:center;min-width:58px;align-self:center;font-family:var(--mono);font-size:23px;font-weight:800;color:var(--acc)}
.score i{display:block;font-style:normal;font-size:10.5px;color:var(--dim);font-weight:400;letter-spacing:1px}
.score.sm{font-size:17px;min-width:44px}
.go{flex:none;align-self:flex-end;font-size:12.5px;color:var(--acc);border:1px solid rgba(79,140,255,.35);border-radius:999px;padding:4px 12px;transition:.15s}
.go:hover{background:rgba(79,140,255,.12)}
.act{display:flex;flex-direction:column;gap:7px;align-self:flex-end;align-items:stretch;flex:none;text-align:center}
/* ---- quadrant ---- */
.quad-wrap{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px 14px;position:relative}
.quad-svg{width:100%;height:auto;display:block}
circle.dot{cursor:pointer;transition:r .12s}
circle.dot:hover{r:6.5;stroke:#e8eaed;stroke-width:1.5}
.qtip{position:absolute;pointer-events:none;background:#1c2027;border:1px solid var(--line2);border-radius:10px;padding:8px 12px;font-size:12.5px;line-height:1.7;opacity:0;transition:opacity .12s;z-index:60;max-width:250px}
.qtip b{color:var(--txt)}
.qtip{color:var(--sub)}
.quad-legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--sub);margin-top:10px;border-top:1px solid var(--line);padding-top:12px}
/* ---- dual champions ---- */
.dual{margin-top:14px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px}
.dual-head{display:flex;align-items:baseline;gap:12px;margin-bottom:12px;flex-wrap:wrap}
.dual-head h3{font-size:16px}
.dual-head h3 i{font-style:normal;color:var(--gold);margin-right:6px}
.dual-head .note{font-size:12.5px;color:var(--dim)}
.dual-strip{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}
.dual-card{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:14px 16px;transition:.2s}
.dual-card:hover{border-color:var(--line2);transform:translateY(-2px)}
.dual-card h4{font-size:15px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.dual-card h4 a:hover{color:var(--acc)}
.dual-card p{font-size:12.5px;color:var(--sub);margin-bottom:9px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.dual-badges{display:flex;gap:7px;flex-wrap:wrap;align-items:center}
.badge{font-size:11.5px;font-family:var(--mono);border-radius:999px;padding:2px 10px;font-weight:600}
.badge.va{color:#8ab4f8;background:rgba(79,140,255,.13);border:1px solid rgba(79,140,255,.35)}
.badge.cr{color:var(--amber);background:rgba(240,168,96,.12);border:1px solid rgba(240,168,96,.4)}
/* ---- modal ---- */
.mback{position:fixed;inset:0;background:rgba(4,5,6,.74);backdrop-filter:blur(6px);z-index:100;display:none;align-items:flex-start;justify-content:center;overflow-y:auto;padding:44px 16px}
.mback.open{display:flex}
.modal{background:var(--card);border:1px solid var(--line2);border-radius:16px;max-width:700px;width:100%;padding:24px 26px 20px;position:relative;animation:mpop .18s ease}
@keyframes mpop{from{transform:translateY(12px);opacity:0}}
.modal h3{font-size:20px;margin:2px 26px 10px 0;line-height:1.4}
.mtags{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.mgrid{display:flex;gap:20px;align-items:flex-start}
.mleft{flex:1;min-width:0}
.mright{flex:none;border-left:1px solid var(--line);padding-left:20px;text-align:center}
.mright .rt{font-size:11px;color:var(--dim);letter-spacing:1px;margin-top:4px}
.metrics.big{font-size:13px;gap:16px;margin-bottom:8px}
.metrics.big b{font-size:14px}
.modal .blurb{color:var(--txt);font-size:13.5px;margin-bottom:10px}
.modal .desc{font-size:13px;color:var(--sub);white-space:pre-line;margin-bottom:12px;max-height:280px;overflow-y:auto;border-left:2px solid var(--line2);padding-left:12px}
.modal .desc::-webkit-scrollbar{width:6px}
.modal .desc::-webkit-scrollbar-thumb{background:var(--line2);border-radius:99px}
.mmeta{font-size:12px;color:var(--dim);margin-bottom:4px}
.norat{font-size:12.5px;color:var(--dim);padding-top:52px}
.mrow{display:flex;gap:12px;flex-wrap:wrap;border-top:1px solid var(--line);padding-top:16px;margin-top:12px}
.mrow .go{align-self:center}
.go.ghost{color:var(--sub);border-color:var(--line2)}
.go.ghost:hover{color:var(--txt);background:var(--bg2)}
.mclose{position:absolute;top:14px;right:16px;background:none;border:1px solid var(--line2);color:var(--sub);width:30px;height:30px;border-radius:8px;cursor:pointer;font-size:14px;line-height:1;transition:.15s}
.mclose:hover{color:var(--txt);border-color:var(--acc)}
/* ---- horse ---- */
.horses{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:12px}
.horse{display:flex;gap:12px;align-items:flex-start;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;transition:.2s}
.horse:hover{border-color:var(--line2);transform:translateY(-2px)}
.horse .rank{font-size:19px;min-width:32px;margin-top:2px}
.horse h4{font-size:14.5px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:3px}
.horse h4 a:hover{color:var(--acc)}
.horse p{font-size:12.5px;color:var(--sub)}
.horse .score{margin-left:auto;font-size:17px;min-width:46px}
/* ---- explorer ---- */
.toolbar{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:16px}
.toolbar input,.toolbar select{background:var(--card);border:1px solid var(--line2);color:var(--txt);border-radius:10px;padding:9px 14px;font-size:13.5px;font-family:var(--sans);outline:none;transition:.15s}
.toolbar input{flex:1;min-width:220px}
.toolbar input:focus,.toolbar select:focus{border-color:var(--acc)}
.toolbar .cnt{align-self:center;font-size:13px;color:var(--dim);margin-left:auto;font-family:var(--mono)}
.toolbar .exp{background:none;border:1px solid rgba(90,208,127,.45);color:var(--green);border-radius:10px;padding:9px 16px;font-size:13.5px;font-family:var(--sans);cursor:pointer;transition:.15s}
.toolbar .exp:hover{background:rgba(90,208,127,.12)}
.toolbar .chk{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--sub);cursor:pointer;user-select:none}
.toolbar .chk input{accent-color:var(--acc);width:15px;height:15px;cursor:pointer}
.chip.dead{border-color:rgba(255,107,107,.55);color:#ff8a80;background:rgba(255,107,107,.08)}
mark{background:rgba(240,168,96,.32);color:inherit;border-radius:3px;padding:0 1px}
.mnavs{margin-left:auto;display:flex;gap:8px}
.mnav{background:none;border:1px solid var(--line2);color:var(--sub);border-radius:8px;padding:6px 14px;font-size:12.5px;cursor:pointer;font-family:var(--sans);transition:.15s}
.mnav:hover{color:var(--acc);border-color:var(--acc)}
.rows{display:flex;flex-direction:column;gap:6px}
.row{display:grid;grid-template-columns:38px minmax(0,1.5fr) minmax(0,2fr) 150px 60px 70px;gap:12px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:9px 14px;font-size:13px;transition:.15s}
.row:hover{border-color:var(--line2);background:var(--card2)}
.row .idx{font-family:var(--mono);color:var(--dim);font-size:12px}
.row .nm{font-weight:600;display:flex;align-items:center;gap:7px;min-width:0}
.row .nm a{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .nm a:hover{color:var(--acc)}
.row .nm .chip{flex:none}
.row .tl{color:var(--dim);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .mt{font-family:var(--mono);font-size:11.5px;color:var(--sub);display:flex;gap:10px;justify-content:flex-end}
.row .mt b{color:var(--txt);font-weight:600}
.row .scv{font-family:var(--mono);color:var(--acc);font-size:12.5px;text-align:right}
.row .lk{display:flex;gap:8px;align-items:center;justify-content:flex-end;font-size:12px;color:var(--dim)}
.row .lk a:hover{color:var(--acc)}
.more{display:block;margin:18px auto 0;background:var(--card);border:1px solid var(--line2);color:var(--sub);border-radius:10px;padding:10px 34px;font-size:13.5px;cursor:pointer;font-family:var(--sans);transition:.15s}
.more:hover{border-color:var(--acc);color:var(--acc)}
.empty{text-align:center;color:var(--dim);padding:40px 0;font-size:14px}
/* ---- footer ---- */
footer{margin-top:52px;border-top:1px solid var(--line);padding:26px 0 40px;font-size:12.5px;color:var(--dim);line-height:2}
footer a{color:var(--sub)}
footer a:hover{color:var(--acc)}
/* ---- responsive ---- */
@media(max-width:1020px){.kpis{grid-template-columns:repeat(2,1fr)}.overview{grid-template-columns:1fr}.trends{grid-template-columns:1fr}.methods{grid-template-columns:1fr}}
@media(max-width:640px){
.kpis{grid-template-columns:repeat(2,1fr)}.kpi b{font-size:24px}
.lists{grid-template-columns:1fr}.horses{grid-template-columns:1fr}.dual-strip{grid-template-columns:1fr}
.ai-body{grid-template-columns:1fr}
.anom li{flex-direction:column;gap:2px}
.row{grid-template-columns:34px minmax(0,1fr) 110px 60px}.row .tl,.row .lk{display:none}
.list-card{flex-wrap:wrap}.score{align-self:flex-start}.act{margin-left:58px;flex-direction:row;align-self:flex-start}
.mgrid{flex-direction:column}.mright{border-left:none;padding-left:0;text-align:left;align-self:center}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}html{scroll-behavior:auto}}
</style>
</head>
<body>
<a class="skip" href="#main">跳到主要内容</a>
<header>
  <div class="wrap">
    <div class="brand"><span class="tag">AI 晨报 · DIY 专栏</span><a class="home" href="/web/">← 返回晨报首页</a><a class="sister" href="/web/vb-top-projects.html" target="_blank" rel="noopener">姊妹版 · 精选策展工具看板 ↗</a></div>
    <h1>码上创 · <em>投稿项目价值创意看板</em></h1>
    <div class="head-meta">
      <span>数据来源 <a href="https://vb.csdn.net/?view=square" target="_blank" rel="noopener">vb.csdn.net 项目广场</a> 官方接口</span>
      <span>全量 <b>__TOTAL__</b> 份投稿 · 去重 <b>__DEDUP__</b> 个有效项目</span>
      <span id="link-health"></span>
      <span>下次自动刷新 <b>__NEXT__</b> 07:33</span>
      <span>抓取日期 <b>__GEN__</b></span>
      <span class="live-ctl"><button class="live-btn" id="liveBtn" aria-label="拉取广场实时数据，浏览器端重算榜单">⚡ 实时刷新</button><span id="liveState" role="status"></span></span>
    </div>
  </div>
</header>
<nav aria-label="看板导航"><div class="wrap">
  <a href="#overview" class="on">总览</a><a href="#trends">跨界风向</a><a href="#value">价值榜</a>
  <a href="#creative">创意榜</a><a href="#horse">黑马榜</a><a href="#quad">四象限</a><a href="#all">全部项目</a>
</div></nav>
<main>
<section id="overview" aria-label="大赛总览"><div class="wrap">
  <div class="sec-head"><h2><i>01</i>大赛总览</h2><span class="note">vibe building · 构建 · 发布 · 霸榜 —— 453 份投稿的全景数据画像</span></div>
  <div class="kpis">__KPIS__</div>
  __CHANGELOG__
  <div class="ai-panel" id="aiPanel" aria-label="AI 洞察">
    <div class="ai-head">
      <h3>🧠 AI 洞察 <span class="ai-tag">规则引擎 · 确定性可复现 · 随数据重算</span></h3>
      <button class="ai-toggle" id="aiToggle" aria-expanded="true" aria-controls="aiBody">收起 ▾</button>
    </div>
    <div class="ai-body" id="aiBody"></div>
    <div class="anom" id="anomBox" hidden></div>
  </div>
  <div class="methods">
    <div class="method"><h3>① 数据口径</h3><p>官方接口全量抓取 <code>453</code> 条已过审投稿；同名重复投稿合并为 <code>410</code> 个有效项目（取互动数据最优记录）；赛道 / 工具 / 平台分布按去重后统计。每周自动执行两件事：建档互动快照（卡片显示周环比 ▲/▼）+ 全量链接体检（失效链接标注 ⛔，可一键隐藏）。「⚡ 实时刷新」可经站内代理直接拉取官方最新数据，浏览器端按同口径重算全部榜单。</p></div>
    <div class="method"><h3>② 价值分（防刷口径）</h3><p><code>2·ln浏览 + 3·ln分享 + 2·ln评论 + 1·ln票数</code>。分享权重最高——愿意转发才是真认可；票数权重最低，因其最易被集中拉高。</p></div>
    <div class="method"><h3>③ 创意分（社区 × 编辑）</h3><p>社区四维评分中的「创意」维度 × 评价人数（对数），叠加人工评审的跨界新颖度加分；黑马榜专门收录低曝光、高完成度的遗珠。</p></div>
    <div class="method"><h3>④ AI 洞察（规则引擎）</h3><p>上方洞察面板由确定性规则生成：榜首摘要、低曝光高价值黑马、赛道/工具集中度、创意覆盖、异常汇总——无外部依赖、可复现、随数据重算。异常侦测三类：价值-浏览背离、单周暴涨、疑似拉票。</p></div>
  </div>
  <div class="overview">
    <div class="panel"><h3>赛道分布<small>14 类 · 生活 / 校园 / 游戏居前</small>__CAT_BARS__</div>
    <div style="display:flex;flex-direction:column;gap:14px">
      <div class="panel"><h3>构建工具<small>五大 AI 编程工具 + 未标注</small>__TOOL_BARS__</div>
      <div class="panel"><h3>平台形态</h3><div class="plat-stack">__PLAT_STACK__</div><div class="plat-legend">__PLAT_LEGEND__</div></div>
      <div class="panel"><h3>投稿节奏<small>2026.09 – 11</small><div class="months">__MONTH_BARS__</div></div>
    </div>
  </div>
</div></section>

<section id="trends" aria-label="四大跨界风向"><div class="wrap">
  <div class="sec-head"><h2><i>02</i>四大跨界风向</h2><span class="note">从 453 份投稿里读出的产品趋势 —— 哪些跨界方向真正「耳目一新」</span></div>
  <div class="trends">__TRENDS__</div>
</div></section>

<section id="value" aria-label="价值榜"><div class="wrap">
  <div class="sec-head"><h2><i>03</i>价值榜 · TOP 15</h2><span class="note">按防刷口径价值分排序 —— 真实使用与传播说话</span></div>
  <div class="lists" role="list">__VALUE_CARDS__</div>
</div></section>

<section id="creative" aria-label="创意榜"><div class="wrap">
  <div class="sec-head"><h2><i>04</i>创意榜 · TOP 15</h2><span class="note">社区创意评分 + 编辑跨界评审 —— 世界观、隐喻与场景想象力</span></div>
  <div class="lists" role="list">__CREATIVE_CARDS__</div>
</div></section>

<section id="horse" aria-label="黑马榜"><div class="wrap">
  <div class="sec-head"><h2><i>05</i>黑马榜 · 12 颗遗珠</h2><span class="note">浏览量不高、完成度极佳 —— 知识算法化赛道的隐藏高手</span></div>
  <div class="horses" role="list">__HORSE_CARDS__</div>
</div></section>

<section id="quad" aria-label="价值与创意四象限"><div class="wrap">
  <div class="sec-head"><h2><i>06</i>价值 × 创意四象限</h2><span class="note">__DEDUP__ 个项目全景定位 · 悬停查看指标，点击圆点打开项目详情</span><span class="drill-hint" id="drillHint"></span></div>
  <div class="quad-wrap">
    <svg id="quad-svg" class="quad-svg" role="img" aria-label="价值分与创意热度四象限散点图，每个圆点代表一个投稿项目"></svg>
    <div class="qtip" id="qtip" aria-hidden="true"></div>
    <div class="quad-legend" id="quad-legend" aria-hidden="true"></div>
  </div>
  <div class="dual" id="dual">
    <div class="dual-head"><h3><i>★</i>既叫好又叫座 · 双料冠军</h3><span class="note">同时进入价值榜 TOP15 与创意榜 TOP15 的项目 —— 数据随每周刷新自动重算</span></div>
    <div class="dual-strip" id="dual-strip" role="list"></div>
  </div>
</div></section>

<section id="all" aria-label="全部项目浏览器"><div class="wrap">
  <div class="sec-head"><h2><i>07</i>全部项目浏览器</h2><span class="note">__DEDUP__ 个有效项目 · 搜索 / 筛选 / 排序 / 详情</span></div>
  <div class="toolbar">
    <input id="q" type="search" placeholder="搜索项目名或简介…" aria-label="搜索项目名或简介">
    <select id="fcat" aria-label="按赛道筛选"><option value="">全部赛道</option></select>
    <select id="ftool" aria-label="按构建工具筛选"><option value="">全部工具</option></select>
    <select id="fsort" aria-label="选择排序方式">
      <option value="sc">按价值分</option><option value="vo">按票数</option>
      <option value="vw">按浏览</option><option value="sh">按分享</option>
      <option value="cr">按创意评分</option><option value="d">按最新</option>
    </select>
    <button class="exp" id="export" aria-label="导出当前筛选结果为 CSV 文件">导出 CSV</button>
    <label class="chk"><input type="checkbox" id="fdead"> 隐藏失效链接</label>
    <span class="cnt" id="cnt"></span>
  </div>
  <div class="rows" id="rows" role="list"></div>
  <button class="more" id="more">加载更多</button>
</div></section>
</main>

<footer><div class="wrap">
  数据来源：<a href="https://vb.csdn.net/?view=square" target="_blank" rel="noopener">CSDN 码上创 vibe building 项目广场</a>官方接口（__GEN__ 抓取）·
  同名投稿已合并去重 · 「⚠ 拉票嫌疑」= 票数超过浏览量 1.5 倍，仅作数据口径提示<br>
  本看板为单文件自包含页面，由 <a href="/web/">AI 晨报</a> DIY 专栏生成维护 ·
  v3：四象限 + 双料冠军 + CSV 导出 · 数据每周自动更新 · 本页为「洞察版」（榜单与风向解读），姊妹版 <a href="/web/vb-top-projects.html" target="_blank" rel="noopener">精选策展工具版</a> 互为补充 · 欢迎到广场为喜欢的项目投票
</div></footer>

<div class="mback" id="mback"><div class="modal" id="mcontent" role="dialog" aria-modal="true" aria-label="项目详情"></div></div>

<script>
const DATA = __DATA__;
let allProjects = DATA.projects;   // 静态快照或实时数据（按价值分排序）
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const CC = DATA.catColor;
const catColor = c => CC[c] || '#9aa3ad';
const fmt = n => (n || 0).toLocaleString('zh-CN');
const deadChip = n => {
  const c = DATA.dead && DATA.dead[n];
  if (c === undefined) return '';
  const tip = c === 0 ? '无响应或超时' : 'HTTP ' + c;
  return `<span class="chip dead" title="链接体检（${esc(DATA.deadDate || '')}）：${tip}，站点可能已下线或拦截了自动检测">⛔ ${tip}</span>`;
};

/* ---- KPI count-up ---- */
document.querySelectorAll('.kpi b').forEach(el => {
  const target = +el.dataset.v, dur = 900;
  const setFinal = () => { el.textContent = fmt(target); };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || document.hidden) { setFinal(); return; }
  const t0 = performance.now();
  const tick = t => {
    const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(Math.round(target * e));
    if (k < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  setTimeout(() => { if (el.textContent.replace(/,/g, '') !== String(target)) setFinal(); }, dur + 250);
});

/* ---- link health summary ---- */
(() => {
  const el = document.getElementById('link-health');
  if (!el || !DATA.linkTotal) return;
  el.innerHTML = `链接体检 <b>${fmt(DATA.alive)}</b>/${DATA.linkTotal} 存活 · ` +
    `<span style="color:var(--dim)">每周自动检测${DATA.deadDate ? '（' + esc(DATA.deadDate) + '）' : ''}</span>`;
})();

/* ---- explorer ---- */
const rows = $('#rows'), more = $('#more'), cnt = $('#cnt');
let shown = 0, lastQ = '';
const PAGE = 60;
const catSel = $('#fcat'), toolSel = $('#ftool'), sortSel = $('#fsort'), qInput = $('#q');
const hl = (text, q) => {
  if (!q) return esc(text);
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return esc(text);
  return esc(text.slice(0, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length));
};

[...new Set(allProjects.map(p => p.c))].sort((a, b) =>
  DATA.stats.cat_count.findIndex(x => x[0] === a) - DATA.stats.cat_count.findIndex(x => x[0] === b)
).forEach(c => catSel.add(new Option(c, c)));
[...new Set(allProjects.map(p => p.t))].forEach(t => toolSel.add(new Option(t, t)));

let filtered = allProjects;
function applyFilter() {
  const q = qInput.value.trim().toLowerCase();
  lastQ = q.trim();
  const c = catSel.value, t = toolSel.value;
  const hideDead = document.getElementById('fdead').checked;
  filtered = allProjects.filter(p =>
    (!c || p.c === c) && (!t || p.t === t) &&
    (!hideDead || DATA.dead[p.n] === undefined) &&
    (!q || (p.n + ' ' + p.tg + ' ' + p.c).toLowerCase().includes(q)));
  const s = sortSel.value;
  const cmp = {
    sc: (a, b) => b.sc - a.sc, vo: (a, b) => b.vo - a.vo, vw: (a, b) => b.vw - a.vw,
    sh: (a, b) => b.sh - a.sh, cr: (a, b) => (b.cr || 0) - (a.cr || 0), d: (a, b) => b.d.localeCompare(a.d)
  }[s];
  filtered.sort(cmp);
  shown = 0; rows.innerHTML = ''; render();
}
function render() {
  const frag = document.createDocumentFragment();
  filtered.slice(shown, shown + PAGE).forEach((p, i) => {
    const idx = shown + i + 1;
    const div = document.createElement('div');
    div.className = 'row';
    div.setAttribute('role', 'listitem');
    div.innerHTML =
      `<span class="idx">${String(idx).padStart(3, '0')}</span>` +
      `<span class="nm"><a href="${esc(p.u)}" target="_blank" rel="noopener">${hl(p.n, lastQ)}</a>` +
      `<span class="chip" style="--cc:${catColor(p.c)}">${esc(p.c)}</span>` +
      deadChip(p.n) +
      (p.fl ? '<span class="warn" title="票数显著高于浏览量">⚠</span>' : '') + '</span>' +
      `<span class="tl">${hl(p.tg, lastQ)}</span>` +
      `<span class="mt"><span><b>${fmt(p.vw)}</b>浏览</span><span><b>${p.vo}</b>票</span></span>` +
      `<span class="scv">${p.sc.toFixed(1)}</span>` +
      `<span class="lk"><button class="detail" data-detail="${esc(p.n)}" aria-label="查看${esc(p.n)}详情">详情</button>` +
      `<a href="${esc(p.u)}" target="_blank" rel="noopener" aria-label="打开${esc(p.n)}项目页">↗</a></span>`;
    frag.appendChild(div);
  });
  rows.appendChild(frag);
  shown += PAGE;
  more.style.display = shown >= filtered.length ? 'none' : '';
  cnt.textContent = filtered.length + ' / ' + allProjects.length + ' 个项目';
}
qInput.addEventListener('input', () => { clearTimeout(window._qt); window._qt = setTimeout(applyFilter, 160); });
[catSel, toolSel, sortSel].forEach(s => s.addEventListener('change', applyFilter));
document.getElementById('fdead').addEventListener('change', applyFilter);
more.addEventListener('click', render);
applyFilter();

/* ---- scrollspy ---- */
const links = [...document.querySelectorAll('nav a')];
const secs = links.map(a => document.querySelector(a.getAttribute('href')));
const spy = new IntersectionObserver(es => {
  es.forEach(e => {
    if (e.isIntersecting) {
      links.forEach(l => l.classList.toggle('on', l.getAttribute('href') === '#' + e.target.id));
    }
  });
}, { rootMargin: '-30% 0px -60% 0px' });
secs.forEach(s => s && spy.observe(s));

/* ---- project detail modal ---- */
const MB = document.getElementById('mback'), MC = document.getElementById('mcontent');
let lastFocus = null, curIdx = -1;
function modalNav(step) {
  const nxt = allProjects[curIdx + step];
  if (nxt) openModal(nxt.n, true);
}
function radarSVG(dm) {
  const cx = 78, cy = 72, R = 48, L = ['创意', '完成度', '实用', '体验'];
  const pt = (i, v) => { const a = -Math.PI / 2 + i * Math.PI / 2; return [cx + Math.cos(a) * R * v / 5, cy + Math.sin(a) * R * v / 5]; };
  let rings = '';
  for (let k = 1; k <= 5; k++)
    rings += `<polygon points="${[0, 1, 2, 3].map(i => pt(i, k).map(n => n.toFixed(1)).join(',')).join(' ')}" fill="none" stroke="#24272d"/>`;
  const axes = [0, 1, 2, 3].map(i => `<line x1="${cx}" y1="${cy}" x2="${pt(i, 5)[0].toFixed(1)}" y2="${pt(i, 5)[1].toFixed(1)}" stroke="#24272d"/>`).join('');
  const poly = `<polygon points="${dm.map((v, i) => pt(i, Math.max(v, 0.12)).map(n => n.toFixed(1)).join(',')).join(' ')}" fill="rgba(79,140,255,.22)" stroke="#4f8cff" stroke-width="2"/>`;
  const dots = dm.map((v, i) => { const q = pt(i, v); return `<circle cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" r="3" fill="#4f8cff"/>`; }).join('');
  const labels = L.map((t, i) => { const q = pt(i, 6.2); return `<text x="${q[0].toFixed(1)}" y="${q[1].toFixed(1)}" text-anchor="middle" dominant-baseline="middle" font-size="11" fill="#9aa3ad">${t}<tspan fill="#e8eaed" font-family="var(--mono)"> ${dm[i].toFixed(1)}</tspan></text>`; }).join('');
  return `<svg viewBox="0 0 156 148" width="156" height="148" role="img" aria-label="四维评分雷达图">${rings}${axes}${poly}${dots}${labels}</svg>`;
}
function openModal(name, push = true) {
  const p = allProjects.find(x => x.n === name);
  if (!p) return;
  curIdx = allProjects.findIndex(x => x.n === name);
  if (push) lastFocus = document.activeElement;
  MC.innerHTML = `
    <button class="mclose" id="mclose" aria-label="关闭详情">✕</button>
    <h3>${esc(p.n)}</h3>
    <div class="mtags">
      <span class="chip" style="--cc:${catColor(p.c)}">${esc(p.c)}</span>
      <span class="chip dim">${esc(p.t)}</span><span class="chip dim">${esc(p.p)}</span>
      ${p.cp ? `<span class="chip dim">${esc(p.cp)}</span>` : ''}
      ${p.fl ? '<span class="warn" title="票数显著高于浏览量，存在集中拉票可能">⚠ 拉票嫌疑</span>' : ''}
      ${deadChip(p.n)}
    </div>
    <div class="mgrid">
      <div class="mleft">
        <div class="metrics big"><span><b>${fmt(p.vw)}</b>浏览</span><span><b>${fmt(p.sh)}</b>分享</span>
          <span><b>${fmt(p.cm)}</b>评论</span><span><b>${fmt(p.vo)}</b>票</span><span><b>${fmt(p.rn)}</b>人评分</span></div>
        ${p.tg ? `<p class="blurb">${esc(p.tg)}</p>` : ''}
        <p class="desc">${esc(p.ds || '（投稿未填写简介）')}</p>
        <p class="mmeta">投稿者 <b>${esc(p.by || '—')}</b> · ${esc(p.d)} · 价值分 <b>${p.sc.toFixed(1)}</b></p>
      </div>
      <div class="mright">${p.rn ? radarSVG(p.dm) + '<div class="rt">社区四维评分</div>' : '<p class="norat">暂无<br>社区评分</p>'}</div>
    </div>
    <div class="mrow">
      <a class="go" href="${esc(p.u)}" target="_blank" rel="noopener">体验项目 ↗</a>
      <a class="go ghost" href="https://vb.csdn.net/?view=square" target="_blank" rel="noopener">去广场投票</a>
      <span class="mnavs">
        <button class="mnav" id="mprev" aria-label="上一个项目（←）">‹ 上一个</button>
        <button class="mnav" id="mnext" aria-label="下一个项目（→）">下一个 ›</button>
      </span>
    </div>`;
  MB.classList.add('open');
  document.body.style.overflow = 'hidden';
  document.getElementById('mclose').focus();
  if (push) history.replaceState(null, '', '#p=' + encodeURIComponent(name));
}
function closeModal() {
  MB.classList.remove('open');
  document.body.style.overflow = '';
  history.replaceState(null, '', location.pathname + location.search);
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-detail]');
  if (b) { e.preventDefault(); openModal(b.dataset.detail); return; }
  if (e.target.closest('#mclose')) closeModal();
  if (e.target.closest('#mprev')) modalNav(-1);
  if (e.target.closest('#mnext')) modalNav(1);
});
MB.addEventListener('click', e => { if (e.target === MB) closeModal(); });
document.addEventListener('keydown', e => {
  const modalOpen = MB.classList.contains('open');
  if (e.key === 'Escape') {
    if (modalOpen) closeModal();
    else if (document.activeElement === qInput && qInput.value) { qInput.value = ''; applyFilter(); }
    return;
  }
  if (modalOpen) {
    if (e.key === 'ArrowLeft') { e.preventDefault(); modalNav(-1); }
    if (e.key === 'ArrowRight') { e.preventDefault(); modalNav(1); }
    if (e.key === 'Tab') {
      const f = MC.querySelectorAll('a[href],button:not([disabled])');
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { last.focus(); e.preventDefault(); }
      else if (!e.shiftKey && (document.activeElement === last || !MC.contains(document.activeElement))) { first.focus(); e.preventDefault(); }
    }
  } else if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
    e.preventDefault();
    document.getElementById('all').scrollIntoView({ behavior: 'smooth', block: 'start' });
    qInput.focus();
  }
});
window.addEventListener('hashchange', () => {
  const m = location.hash.match(/^#p=(.+)$/);
  if (m) openModal(decodeURIComponent(m[1]), false);
  else if (MB.classList.contains('open')) { MB.classList.remove('open'); document.body.style.overflow = ''; }
});
(() => { const m = location.hash.match(/^#p=(.+)$/); if (m) setTimeout(() => openModal(decodeURIComponent(m[1]), false), 300); })();

/* ---- value x creativity quadrant ---- */
function renderQuad(projects, starNames) {
  const svg = document.getElementById('quad-svg');
  if (!svg) return;
  const W = 960, H = 540, P = { l: 58, r: 22, t: 28, b: 46 };
  const pts = projects.map(p => ({ x: p.sc, y: (p.cr || 0) * Math.log10(1 + p.rn), p }));
  const xs = pts.map(o => o.x), ys = pts.map(o => o.y);
  const xmin = Math.min(...xs) * 0.97, xmax = Math.max(...xs) * 1.03;
  const ymax = Math.max(...ys) * 1.06 || 1;
  const sx = v => P.l + (v - xmin) / (xmax - xmin) * (W - P.l - P.r);
  const sy = v => H - P.b - (v / ymax) * (H - P.t - P.b);
  const med = a => { const s = [...a].sort((m, n) => m - n); return s[s.length >> 1]; };
  const mx = med(xs);
  const ysPos = ys.filter(v => v > 0);
  const my = ysPos.length ? med(ysPos) : 3;
  const qCount = [0, 0, 0, 0];
  pts.forEach(o => { qCount[(o.x >= mx ? 1 : 0) + (o.y >= my ? 2 : 0)]++; });
  const qNames = ['低价值 · 低创意', '高价值 · 低创意', '低价值 · 高创意', '高价值 · 高创意'];
  let g = '';
  for (let v = 0; v <= ymax; v += 5) {
    const y = sy(v);
    g += `<line x1="${P.l}" y1="${y.toFixed(1)}" x2="${W - P.r}" y2="${y.toFixed(1)}" stroke="#1b1e23"/>` +
         `<text x="${P.l - 8}" y="${y.toFixed(1)}" text-anchor="end" dominant-baseline="middle" font-size="11" fill="#6b7280">${v}</text>`;
  }
  const xstep = (xmax - xmin) / 6;
  for (let i = 0; i <= 6; i++) {
    const v = xmin + i * xstep;
    g += `<text x="${sx(v).toFixed(1)}" y="${H - P.b + 18}" text-anchor="middle" font-size="11" fill="#6b7280">${v.toFixed(0)}</text>`;
  }
  g += `<line x1="${sx(mx).toFixed(1)}" y1="${P.t}" x2="${sx(mx).toFixed(1)}" y2="${H - P.b}" stroke="#2e323a" stroke-dasharray="4 4"/>` +
       `<line x1="${P.l}" y1="${sy(my).toFixed(1)}" x2="${W - P.r}" y2="${sy(my).toFixed(1)}" stroke="#2e323a" stroke-dasharray="4 4"/>`;
  [{ x: P.l + 10, y: P.t + 16, t: qNames[2] + ' ' + qCount[2] },
   { x: W - P.r - 10, y: P.t + 16, t: qNames[3] + ' ' + qCount[3], a: 'end' },
   { x: P.l + 10, y: H - P.b - 10, t: qNames[0] + ' ' + qCount[0] },
   { x: W - P.r - 10, y: H - P.b - 10, t: qNames[1] + ' ' + qCount[1], a: 'end' }]
    .forEach(o => { g += `<text x="${o.x}" y="${o.y}" text-anchor="${o.a || 'start'}" font-size="12" fill="#6b7280">${o.t}</text>`; });
  g += `<text x="${((P.l + W - P.r) / 2).toFixed(0)}" y="${H - 6}" text-anchor="middle" font-size="12" fill="#9aa3ad">价值分（浏览 / 分享 / 评论 / 票数对数加权）→</text>`;
  g += `<text x="16" y="${((P.t + H - P.b) / 2).toFixed(0)}" font-size="12" fill="#9aa3ad" text-anchor="middle" transform="rotate(-90 16 ${((P.t + H - P.b) / 2).toFixed(0)})">创意热度（评分 × 评价人数）→</text>`;
  const dots = pts.map(o =>
    `<circle class="dot" cx="${sx(o.x).toFixed(1)}" cy="${sy(o.y).toFixed(1)}" r="${o.p.rn ? 4 : 3}" ` +
    `fill="${catColor(o.p.c)}" fill-opacity="${o.p.rn ? 0.85 : 0.4}" data-n="${esc(o.p.n)}">` +
    `<title>${esc(o.p.n)} · 价值 ${o.x.toFixed(1)} · 创意热度 ${o.y.toFixed(1)}</title></circle>`).join('');
  svg.innerHTML = g + dots;
  const star = new Set([...starNames.slice(0, 5), 'BUG急诊室', '推理剧本杀', '装点准']);
  pts.filter(o => star.has(o.p.n)).forEach(o => {
    const t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    t.setAttribute('x', (sx(o.x) + 7).toFixed(1)); t.setAttribute('y', (sy(o.y) - 6).toFixed(1));
    t.setAttribute('font-size', '11'); t.setAttribute('fill', '#e8eaed');
    t.textContent = o.p.n.length > 11 ? o.p.n.slice(0, 11) + '…' : o.p.n;
    svg.appendChild(t);
  });
  const tip = document.getElementById('qtip'), wrap = svg.parentElement;
  svg.onmousemove = e => {
    const c = e.target.closest('.dot');
    if (!c) { tip.style.opacity = 0; return; }
    const p = projects.find(x => x.n === c.dataset.n);
    if (!p) return;
    tip.innerHTML = `<b>${esc(p.n)}</b><br>${esc(p.c)} · ${esc(p.t)}<br>价值 ${p.sc.toFixed(1)} · 创意热度 ${((p.cr || 0) * Math.log10(1 + p.rn)).toFixed(1)} · ${fmt(p.vw)} 浏览<br><span style="color:#4f8cff">点击查看详情</span>`;
    tip.style.opacity = 1;
    const r = wrap.getBoundingClientRect();
    let tx = e.clientX - r.left + 14, ty = e.clientY - r.top + 10;
    if (tx > r.width - 260) tx -= 274;
    if (ty > r.height - 110) ty -= 120;
    tip.style.left = tx + 'px'; tip.style.top = ty + 'px';
  };
  svg.onmouseleave = () => { tip.style.opacity = 0; };
  svg.onclick = e => {
    const c = e.target.closest('.dot');
    if (c) openModal(c.dataset.n);
  };
  document.getElementById('quad-legend').innerHTML =
    [...new Set(projects.map(p => p.c))]
      .sort((a, b) => DATA.stats.cat_count.findIndex(x => x[0] === a) - DATA.stats.cat_count.findIndex(x => x[0] === b))
      .map(k => `<span class="lg"><i style="background:${catColor(k)}"></i>${esc(k)}</span>`).join('');
}

/* ---- dual champions (value top15 x creative top15) ---- */
function renderDual(projects) {
  const el = document.getElementById('dual-strip');
  if (!el) return;
  const top15 = projects.slice(0, 15);
  const vNames = new Set(top15.map(p => p.n));
  const both = DATA.creativeTop.filter(pc => vNames.has(pc.n)).map(pc => {
    const live = projects.find(q => q.n === pc.n) || pc;
    return Object.assign({}, live, {
      b: pc.b || pc.tg || live.tg,
      vr: top15.findIndex(q => q.n === pc.n) + 1,
      crR: DATA.creativeTop.findIndex(q => q.n === pc.n) + 1,
    });
  });
  if (!both.length) { document.getElementById('dual').style.display = 'none'; return; }
  document.getElementById('dual').style.display = '';
  el.innerHTML = both.map(p => {
    return `<article class="dual-card" role="listitem">
      <h4><a href="${esc(p.u)}" target="_blank" rel="noopener">${esc(p.n)}</a>${deadChip(p.n)}
        <button class="detail" data-detail="${esc(p.n)}" aria-label="查看${esc(p.n)}详情">详情</button></h4>
      <p>${esc(p.b || p.tg)}</p>
      <div class="dual-badges">
        <span class="badge va">价值榜 #${p.vr}</span>
        <span class="badge cr">创意榜 #${p.crR}</span>
        <span class="chip" style="--cc:${catColor(p.c)}">${esc(p.c)}</span>
        <span class="chip dim">${esc(p.t)}</span>
      </div>
    </article>`;
  }).join('');
}

/* ---- CSV export of current filter result ---- */
document.getElementById('export').addEventListener('click', () => {
  const head = '排名,项目名,赛道,构建工具,平台,浏览,分享,评论,票数,评分人数,创意评分,价值分,项目链接,投稿日期,异常提示,链接状态';
  const lines = filtered.map((p, i) => [i + 1, p.n, p.c, p.t, p.p, p.vw, p.sh, p.cm, p.vo, p.rn,
    p.cr || '', p.sc.toFixed(1), p.u, p.d, p.fl ? '票数>浏览1.5倍' : '',
    DATA.dead[p.n] === undefined ? '存活' : (DATA.dead[p.n] === 0 ? '无响应' : 'HTTP ' + DATA.dead[p.n])]
    .map(v => '"' + String(v).replace(/"/g, '""') + '"').join(','));
  const blob = new Blob(['\ufeff' + head + '\n' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'mashangchuang-projects-' + new Date().toISOString().slice(0, 10) + '.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
});

/* ---- live engine (v9): 点按刷新 → 站内代理取官方接口 → 浏览器端重算重渲 ---- */
let liveMode = false, lastLive = null;
function cleanDescJS(desc) {
  const lines = String(desc || '').split('\n').map(s => s.trim())
    .filter(s => s && !s.startsWith('【') && !s.startsWith('这是面向'));
  let t = lines.join('\n').trim();
  if (t.length > 600) t = t.slice(0, 600).replace(/\s+$/, '') + '……';
  return t;
}
function maskByJS(by) {
  by = String(by || '').trim();
  if (by.includes('@')) { const parts = by.split('@'); return (parts[0].slice(0, 2) || '*') + '***@' + parts[1]; }
  return by;
}
function transformLive(raw) {
  const best = {};
  for (const p of raw) {
    const k = String(p.name || '').trim();
    if (!k) continue;
    if (!best[k] || ((p.voteCount || 0) > (best[k].voteCount || 0))) best[k] = p;
  }
  const ranked = Object.keys(best).map(k => {
    const p = best[k];
    const vw = p.viewCount || 0, sh = p.shareCount || 0, cm = p.commentCount || 0, vo = p.voteCount || 0;
    let u = String(p.url || '').trim();
    if (u && !/^https?:\/\//i.test(u)) u = u.startsWith('/') ? 'https://vb.csdn.net' + u : 'https://' + u;
    const ar = p.avgRatings || {};
    const st0 = DATA.projects.find(x => x.n === k) || {};
    return {
      n: k, c: p.category || '未分类', t: p.buildToolName || '未标注', p: p.appPlatformLabel || '其他',
      vw, sh, cm, vo, rn: p.ratingCount || 0, cr: ar.creativity || 0,
      sc: 2 * Math.log1p(vw) + 3 * Math.log1p(sh) + 2 * Math.log1p(cm) + Math.log1p(vo),
      u, tg: p.tagline || '', d: String(p.submittedAt || '').slice(0, 10),
      fl: (vo >= 50 && vw >= 1 && vo > vw * 1.5) ? 1 : 0,
      ds: st0.ds || cleanDescJS(p.description),
      dm: st0.dm || [ar.creativity || 0, ar.completeness || 0, ar.usefulness || 0, ar.experience || 0],
      by: st0.by || maskByJS(p.submittedBy), cp: p.campaignLabel || '',
    };
  }).sort((a, b) => b.sc - a.sc);
  return { projects: ranked, rawCount: raw.length };
}
function sparkSVG(series) {
  const vs = series.slice(-12);
  if (vs.length < 3) return '';
  const mx = Math.max(...vs), mn = Math.min(...vs);
  const rng = (mx - mn) || 1;
  const pts = vs.map((v, i) =>
    `${(i * 64 / (vs.length - 1)).toFixed(1)},${(16 - (v - mn) / rng * 14).toFixed(1)}`).join(' ');
  const ly = 16 - (vs[vs.length - 1] - mn) / rng * 14;
  return `<svg class="spark" width="64" height="18" viewBox="0 0 64 18" role="img" aria-label="近 ${vs.length} 期浏览量趋势">` +
    `<polyline points="${pts}"/><circle cx="64" cy="${ly.toFixed(1)}" r="2"/></svg>` +
    `<span class="spark-k">近 ${vs.length} 期浏览</span>`;
}
function trendRow(p) {
  const d = DATA.deltas[p.n];
  const hist = (DATA.hist[p.n] || []).slice(0, -1).concat([p.vw]);
  const sp = sparkSVG(hist);
  if (!d && !sp) return '';
  const delta = d ? `<span class="delta ${d[0] >= 0 ? 'up' : 'down'}" title="较 ${esc(DATA.deltaDate || '')} 周快照的变化">` +
    `${d[0] >= 0 ? '▲' : '▼'} 周${fmt(Math.abs(d[0]))} 浏览 · ${d[1] >= 0 ? '▲' : '▼'} ${fmt(Math.abs(d[1]))} 票</span>` : '';
  return `<div class="sparkrow">${delta}${sp}</div>`;
}
function cardHTML(p, r) {
  const rk = `<span class="rank r${Math.min(r, 4)}">${String(r).padStart(2, '0')}</span>`;
  const chips = `<span class="chip" style="--cc:${catColor(p.c)}">${esc(p.c)}</span>` +
    `<span class="chip dim">${esc(p.t)}</span><span class="chip dim">${esc(p.p)}</span>`;
  const warn = p.fl ? '<span class="warn" title="票数显著高于浏览量，存在集中拉票可能">⚠ 拉票嫌疑</span>' : '';
  const m = `<div class="metrics"><span><b>${fmt(p.vw)}</b>浏览</span><span><b>${fmt(p.sh)}</b>分享</span>` +
    `<span><b>${fmt(p.cm)}</b>评论</span><span><b>${fmt(p.vo)}</b>票</span></div>`;
  const score = `<span class="score" title="价值分 = 2·ln浏览 + 3·ln分享 + 2·ln评论 + 1·ln票数">${p.sc.toFixed(1)}<i>价值分</i></span>`;
  const blurb = `<p class="blurb">${esc(DATA.blurbMap[p.n] || p.tg || '')}</p>`;
  const act = `<div class="act"><button class="detail" data-detail="${esc(p.n)}" aria-label="查看${esc(p.n)}详情">详情</button>` +
    `<a class="go" href="${esc(p.u)}" target="_blank" rel="noopener">体验 ↗</a></div>`;
  return `<article class="card list-card" role="listitem">${rk}` +
    `<div class="card-main"><div class="card-top"><h3><a href="${esc(p.u)}" target="_blank" rel="noopener">${esc(p.n)}</a></h3>${chips}${warn}${deadChip(p.n)}</div>` +
    `${blurb}${m}${trendRow(p)}</div>${score}${act}</article>`;
}
function renderValueList(projects) {
  const el = document.querySelector('#value .lists');
  if (el) el.innerHTML = projects.slice(0, 15).map((p, i) => cardHTML(p, i + 1)).join('');
}
function updateKPIs(liveProjects, liveStats, rawCount) {
  const els = document.querySelectorAll('.kpi b');
  const vals = liveProjects ? [
    rawCount, liveProjects.length,
    liveStats.userCount || 0, liveStats.totalVotes || 0, liveStats.totalViews || 0,
    new Set(liveProjects.map(p => p.c)).size,
    new Set(liveProjects.map(p => p.t).filter(t => t !== '未标注')).size,
    new Set(liveProjects.map(p => p.p)).size,
  ] : [
    DATA.stats.total, DATA.stats.dedup, DATA.base.users, DATA.base.votes, DATA.base.views,
    DATA.stats.cats, DATA.stats.tools, DATA.stats.plat_count.length,
  ];
  els.forEach((el, i) => { if (vals[i] !== undefined) { el.dataset.v = vals[i]; el.textContent = fmt(vals[i]); } });
}
/* ---- AI insight engine (rule-based, deterministic) ---- */
const AK_LABEL = { divergence: '低曝光', surge: '暴涨', voteabuse: '拉票' };
function buildInsightsJS(projects) {
  const out = [];
  if (!projects.length) return out;
  const top = projects.slice(0, 5);
  out.push({ k: 'headline', cls: 'headline', text:
    `当前数据集 ${projects.length} 个项目，价值分榜首「${top[0].n}」（${top[0].sc.toFixed(1)}），` +
    `覆盖 ${new Set(projects.map(p => p.c)).size} 个赛道、` +
    `${new Set(projects.map(p => p.t).filter(t => t !== '未标注')).size} 款构建工具。` });
  const dark = projects.filter(p => p.vw < 300).sort((a, b) => b.sc - a.sc).slice(0, 3);
  if (dark.length) out.push({ k: 'darkhorse', text:
    '低曝光高价值（浏览<300 但价值分领先）：' +
    dark.map(p => `「${p.n}」${p.c} 价值 ${p.sc.toFixed(1)} / 浏览 ${fmt(p.vw)}`).join('；') });
  const cc = {};
  projects.forEach(p => { cc[p.c] = (cc[p.c] || 0) + 1; });
  const c1 = Object.entries(cc).sort((a, b) => b[1] - a[1])[0];
  if (c1) out.push({ k: 'category', text:
    `赛道最密集：${c1[0]}（${c1[1]} 个，占 ${(c1[1] / projects.length * 100).toFixed(0)}%）；共 ${Object.keys(cc).length} 个赛道。` });
  const tc = {};
  projects.forEach(p => { if (p.t !== '未标注') tc[p.t] = (tc[p.t] || 0) + 1; });
  const t1 = Object.entries(tc).sort((a, b) => b[1] - a[1])[0];
  if (t1) out.push({ k: 'tool', text:
    `构建工具首位：${t1[0]}（${t1[1]} 个，占 ${(t1[1] / projects.length * 100).toFixed(0)}%）。` });
  const an = detectAnomaliesJS(projects);
  if (an.length) {
    const kinds = {};
    an.forEach(a => { kinds[a.kind] = (kinds[a.kind] || 0) + 1; });
    out.push({ k: 'anomaly', text: '异常侦测：' +
      Object.entries(kinds).map(([k, v]) => `${AK_LABEL[k]} ${v} 个`).join('，') +
      `，共 ${an.length} 条，详见异常清单。` });
  }
  const rated = projects.filter(p => p.rn > 0);
  if (rated.length) {
    const crHi = rated.filter(p => p.cr >= 4.5).length;
    out.push({ k: 'creativity', text:
      `社区评分覆盖 ${rated.length} 个项目，其中创意分 ≥4.5 的 ${crHi} 个（${(crHi / rated.length * 100).toFixed(0)}%）。` });
  }
  return out;
}
function detectAnomaliesJS(projects) {
  const out = [];
  projects.forEach(p => {
    if (p.sc >= 12 && p.vw < 60)
      out.push({ name: p.n, kind: 'divergence', text: `价值分 ${p.sc.toFixed(1)} 但仅 ${fmt(p.vw)} 次浏览——高互动低曝光，可能被埋没` });
    const hist = (DATA.hist[p.n] || []).slice(0, -1).concat([p.vw]);
    if (hist.length >= 2) {
      const pvw = hist[hist.length - 2];
      if (pvw >= 20 && p.vw >= pvw * 3)
        out.push({ name: p.n, kind: 'surge', text: `浏览 ${fmt(pvw)} → ${fmt(p.vw)}（+${Math.round((p.vw - pvw) / pvw * 100)}%）单周暴涨` });
    }
    if (p.vo >= 50 && p.vw >= 1 && p.vo > p.vw * 1.5)
      out.push({ name: p.n, kind: 'voteabuse', text: `${fmt(p.vo)} 票 / ${fmt(p.vw)} 浏览（票浏览比 ${(p.vo / p.vw).toFixed(1)}）疑似集中拉票` });
  });
  return out;
}
function renderInsights(projects) {
  const body = document.getElementById('aiBody');
  if (!body) return;
  const items = buildInsightsJS(projects);
  body.innerHTML = items.map(it =>
    `<div class="ai-item ${it.cls || ''}"><p class="ai-k">${esc(it.k)}</p><p>${esc(it.text)}</p></div>`).join('');
  const an = detectAnomaliesJS(projects);
  const box = document.getElementById('anomBox');
  if (box) {
    if (!an.length) { box.hidden = true; }
    else {
      box.hidden = false;
      box.innerHTML = `<h4>⚠ 异常清单（${an.length} 条）</h4><ul>` +
        an.map(a => `<li><span class="ak ${a.kind}">${AK_LABEL[a.kind]}</span>` +
          `<a href="#p=${encodeURIComponent(a.name)}" data-anom="${esc(a.name)}">${esc(a.name)}</a>` +
          `<span>${esc(a.text)}</span></li>`).join('') + `</ul>`;
    }
  }
}
document.getElementById('aiToggle').addEventListener('click', () => {
  const b = document.getElementById('aiBody'), t = document.getElementById('aiToggle');
  const open = b.style.display !== 'none';
  b.style.display = open ? 'none' : '';
  t.textContent = open ? '展开 ▸' : '收起 ▾';
  t.setAttribute('aria-expanded', String(!open));
});
document.getElementById('anomBox').addEventListener('click', e => {
  const a = e.target.closest('[data-anom]');
  if (a) { e.preventDefault(); openModal(a.dataset.anom); }
});

/* ---- drill-down: legend click filters quadrant + lists ---- */
let drillCats = new Set();
function drillProjects() {
  return drillCats.size ? allProjects.filter(p => drillCats.has(p.c)) : allProjects;
}
/* 初始渲染入口必须在 drillCats 声明之后（TDZ 安全） */

function renderAll() {
  const shown = drillProjects();
  renderValueList(shown);
  renderQuad(shown, shown.slice(0, 5).map(q => q.n));
  renderDual(shown);
  renderInsights(shown);
  updateKPIs(liveMode ? allProjects : null, liveMode && lastLive ? lastLive.stats : null, liveMode && lastLive ? lastLive.rawCount : 0);
  applyFilter();
  document.getElementById('quad-legend').innerHTML =
    [...new Set(allProjects.map(p => p.c))]
      .sort((a, b) => DATA.stats.cat_count.findIndex(x => x[0] === a) - DATA.stats.cat_count.findIndex(x => x[0] === b))
      .map(k => `<span class="lg${drillCats.size && !drillCats.has(k) ? ' off' : ''}" data-cat="${esc(k)}" role="button" tabindex="0" ` +
        `aria-pressed="${drillCats.has(k)}" title="点击${drillCats.has(k) ? '取消' : '仅看'}该赛道">` +
        `<i style="background:${catColor(k)}"></i>${esc(k)}</span>`).join('');
  const dh = document.getElementById('drillHint');
  if (dh) dh.innerHTML = drillCats.size
    ? `已下钻 <b>${drillCats.size}</b> 个赛道 · 图例点击取消 · 共 ${shown.length} 个项目`
    : '图例点击可下钻单一赛道';
}
document.getElementById('quad-legend').addEventListener('click', e => {
  const lg = e.target.closest('.lg');
  if (!lg) return;
  const c = lg.dataset.cat;
  if (drillCats.has(c)) drillCats.delete(c); else drillCats.add(c);
  renderAll();
});
document.getElementById('quad-legend').addEventListener('keydown', e => {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.closest('.lg')) {
    e.preventDefault(); e.target.closest('.lg').click();
  }
});
/* 初始渲染：所有组件定义与事件注册完成后统一执行（TDZ 安全） */
renderAll();
async function goLive() {
  const btn = document.getElementById('liveBtn'), st = document.getElementById('liveState');
  if (liveMode) { revertLive(); return; }
  btn.disabled = true;
  st.textContent = '取数中…';
  try {
    let payload = null;
    try { payload = JSON.parse(sessionStorage.getItem('vb-live') || 'null'); } catch (e) { payload = null; }
    if (!payload || Date.now() - payload.ts > 600000) {
      const [rp, rs] = await Promise.all([
        fetch('/web/vb-board/api/products?tab=hot&sort=hot&page=1&pageSize=500&all=true'),
        fetch('/web/vb-board/api/stats'),
      ]);
      if (!rp.ok || !rs.ok) throw new Error('bad status');
      payload = { ts: Date.now(), products: await rp.json(), stats: await rs.json() };
      sessionStorage.setItem('vb-live', JSON.stringify(payload));
    }
    lastLive = { ts: payload.ts, stats: payload.stats, rawCount: 0 };
    const t = transformLive(payload.products);
    lastLive.rawCount = t.rawCount;
    liveMode = true;
    allProjects = t.projects;
    renderAll();
    st.innerHTML = `实时 · ${new Date(payload.ts).toTimeString().slice(0, 5)} · <a href="javascript:void(0)" id="liveOff">回到快照</a>`;
    btn.textContent = '⟳ 回到快照';
    document.getElementById('liveOff').addEventListener('click', revertLive);
  } catch (err) {
    st.textContent = '实时不可用，已保持快照数据';
  } finally {
    btn.disabled = false;
  }
}
function revertLive() {
  liveMode = false; lastLive = null; allProjects = DATA.projects;
  renderAll();
  document.getElementById('liveBtn').textContent = '⚡ 实时刷新';
  document.getElementById('liveState').textContent = '';
}
document.getElementById('liveBtn').addEventListener('click', goLive);
</script>
</body>
</html>
"""

kpi_html = ''.join(
    f'<div class="kpi"><b data-v="{v}">0</b><span>{esc(k)}</span><i>{esc(sub)}</i></div>'
    for k, v, sub in KPI)

changelog_html = build_changelog()

out = (TEMPLATE
       .replace('__TOTAL__', str(stats['total']))
       .replace('__DEDUP__', str(stats['dedup']))
       .replace('__GEN__', data['meta']['gen'])
       .replace('__NEXT__', NEXT_REFRESH)
       .replace('__KPIS__', kpi_html)
       .replace('__CHANGELOG__', changelog_html)
       .replace('__CAT_BARS__', cat_bars)
       .replace('__TOOL_BARS__', tool_bars)
       .replace('__PLAT_STACK__', plat_stack_items)
       .replace('__PLAT_LEGEND__', plat_legend)
       .replace('__MONTH_BARS__', month_bars)
       .replace('__TRENDS__', trends_html)
       .replace('__VALUE_CARDS__', value_cards)
       .replace('__CREATIVE_CARDS__', creative_cards)
       .replace('__HORSE_CARDS__', horse_cards)
       .replace('__DATA__', data_json))

import os
outdir = os.path.dirname(os.path.abspath(OUT))
os.makedirs(outdir, exist_ok=True)
tmp_path = OUT + '.tmp'
with open(tmp_path, 'w', encoding='utf-8') as f:
    f.write(out)
if os.path.exists(OUT):
    os.replace(OUT, OUT + '.bak')          # 保留上一版，页面永不空窗
os.replace(tmp_path, OUT)                   # 原子替换（P5）
print('written:', OUT, os.path.getsize(OUT), 'bytes')
print('value top15:', [p['n'] for p in data['valueTop']])
print('flagged:', [p['n'] for p in data['projects'] if p['fl']][:10])
