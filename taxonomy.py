"""
信息架构：分类体系单一数据源
================================

设计原则
--------
1. **内容性质定大类，时间周期定子类**。大类回答"这是什么"，子类回答"什么时候的"。
2. **统一前缀命名**：`<分类前缀>-<子类>-<YYYYMMDD>-<slug>.html`。
   新增内容只要匹配前缀即可自动归类，**无需改渲染代码**。
3. **同级严格时间倒序**：先按发布时间（派生日期）倒序；同一天内按
   文件名倒序作为次级排序字段，保证排序稳定、无随机抖动。
   见 ``sort_key`` / ``sort_cards``。
4. **分类色克制使用**：仅用于 3px 左边框 + chip 底色，正文一律中性灰阶。

排版层级
--------
    分类（大类 pane）
      └ 子类（周期 / 主题，带筛选 Tab）
          └ 内容卡片（网格）

本模块只负责"分类逻辑"，不碰 HTML 渲染（渲染在 renderers.py）。
"""

import re

CATEGORIES = [
    {
        "key": "news",
        "title": "资讯中心",
        "desc": "每日 / 每周 / 每月 / 每季的 AI 资讯简报，按周期归档",
        "color": "blue",
        "children": [
            {"key": "daily",   "title": "日报", "period": True,
             "match": r"^ai-news-daily-\d{8}\.html$"},
            {"key": "weekly",  "title": "周报", "period": True,
             "match": r"^ai-news-weekly-\d{8}\.html$"},
            {"key": "monthly", "title": "月报", "period": True,
             "match": r"^ai-news-monthly-(?:selected-)?\d{4}\d{2}\.html$"},
            {"key": "quarterly", "title": "季报", "period": True,
             "match": r"^ai-news-quarterly-(?:selected-)?\d{4}Q\d\.html$"},
        ],
    },
    {
        "key": "research",
        "title": "研究专题",
        "desc": "基金、宏观与系统诊断类深度分析",
        "color": "violet",
        "children": [
            {"key": "fund",  "title": "基金分析", "period": False,
             "match": r"^fund-.*\.html$"},
            {"key": "macro", "title": "宏观研判", "period": False,
             "match": r"^(fed-|el-nino-|national-|guoqing-).*\.html$"},
            {"key": "diag",  "title": "深度诊断", "period": False,
             "match": r"^(deep-diagnosis|hodl-or-fold).*\.html$"},
        ],
    },
    {
        "key": "shopping",
        "title": "购物专题",
        "desc": "闲鱼二手行情实测 · 双11 全平台作战图 · 数码横向比价",
        "color": "orange",
        "children": [
            {"key": "xianyu", "title": "闲鱼二手", "period": False,
             "match": r"^mp-.*xianyu.*\.html$"},
            {"key": "d11", "title": "双11 专题", "period": False,
             "match": r"^mp-.*(?:-d11-|-ai-double-|-ai-double-11).*.html$"},
        ],
    },
    {
        "key": "travel",
        "title": "旅游出行",
        "desc": "行程规划、票务退款、发票电子化合规与错峰出行实操",
        "color": "teal",
        "children": [
            {"key": "guide", "title": "出行指南", "period": False,
             "match": r"^mp-.*(?:-ai-travel-|-ai-winter-break-|-ai-chunyun-|-ai-offpeak-|-ai-flight-|-ai-einvoice-).*\.html$"},
        ],
    },
    {
        "key": "insight",
        "title": "观点洞察",
        "desc": "公众号长文与专栏文章",
        "color": "amber",
        "children": [
            {"key": "wechat", "title": "公众号长文", "period": False,
             "match": r"^mp-.*\.html$"},
        ],
    },
    {
        "key": "tools",
        "title": "工具产品",
        "desc": "可实践的改造指南与自建工具",
        "color": "green",
        "children": [
            {"key": "guide", "title": "实用指南", "period": False,
             "match": r"^\d{2}-.*\.html$"},
            {"key": "devops", "title": "部署运维", "period": False,
             "match": r"^(devtop-|gaoqian-daily-|integrated-diagnosis-).*\.html$"},
            # —— 以下为「按内容归类」新增的子专题（2026-10-13）——
            # 这些子类没有文件名正则，完全由 CONTENT_RULES 的内容关键词驱动，
            # 故意不写 match 字段（缺 match 的子类不参与文件名匹配）。
            {"key": "telecom",  "title": "通信账单", "period": False},
            {"key": "traffic",  "title": "交通政务", "period": False},
            {"key": "health",   "title": "健康医疗", "period": False},
            {"key": "labor",    "title": "劳动就业", "period": False},
            {"key": "property", "title": "物业水电", "period": False},
        ],
    },
    {
        "key": "industry",
        "title": "行业动态",
        "desc": "选题策划、趋势观察与专题汇总",
        "color": "cyan",
        "children": [
            {"key": "topic", "title": "选题策划", "period": False,
             "match": r"^(guoqing-[\w-]+|dating-guide(?:-[\w-]+)?|side-income-plan(?:-[\w-]+)?)\.html$"},
            {"key": "trend", "title": "趋势观察", "period": False,
             "match": r"^(starry-music|melon-game|mole-game)\.html$"},
        ],
    },
]

CAT_KEYS = [c["key"] for c in CATEGORIES]
CAT_MAP = {c["key"]: c for c in CATEGORIES}

CAT_COLOR_VAR = {
    "blue":   "var(--v2-cat-blue)",
    "violet": "var(--v2-cat-violet)",
    "amber":  "var(--v2-cat-amber)",
    "green":  "var(--v2-cat-green)",
    "cyan":   "var(--v2-cat-cyan)",
    "orange": "var(--v2-cat-orange)",
    "teal":   "var(--v2-cat-teal)",
}

_DIYCARDS = re.compile(r"^/web/server-diy/")

def _basename(url: str) -> str:
    s = (url or "").split("#", 1)[0].split("?", 1)[0].rstrip("/")
    return s.rsplit("/", 1)[-1] if s else ""

# ==========================================================================
# 基于内容关键词的归类（2026-10-13 起；2026-10-15 规则整改 v2）
# ==========================================================================
# 背景：仅靠文件名正则时，公众号长文里绝大多数兜底进 insight/wechat——
# 文件名 slug 是英文短名（如 ai-property-fee-audit），不携带中文主题词。
# 故采用三级判定：
#
#   1. 文件名正则（CATEGORIES 里的 match）——最精确，含日期段与强特征词，
#      命中即定论（primary 唯一，related 空），保持向后兼容。
#   2. 内容关键词（下方 CONTENT_RULES）——读标题+摘要，按「子串 OR、
#      组间 AND」打分，命中规则按 (分数降序, 声明顺序升序) 排序，
#      第一条为 primary，其余为 related（去重、上限 5）。
#   3. 前缀兜底（_URL_FALLBACKS / mp- 通配）——权威但无主题信息，
#      标记 matched=False，计入「未归类」报表。
#
# 规则写法：{"cat","sub","kw":[子串...]} 子串之间 OR，任一命中得 1 分；
#           {"cat","sub","all":[组1,组2]} 组间 AND（每组至少命中一词），
#           全部满足得 2 分（all 类型为 list[list[str]]，组内 OR / 组间 AND）。
# 打分互斥：单条规则先看 kw（命中即 1 分），kw 全不命中再看 all（成立得 2 分），
#           二者绝不累加——否则词表长的规则会天然占优、压过更精准的 AND 规则。
#
# 维护纪律（重要，违反会静默错归——2026-10-15 全量实测踩坑记录）：
#   - **越具体的规则越靠前**：同分按声明顺序取先声明者。具体子类
#     （telecom/traffic/health/labor/property/travel/shopping）在前，
#     宽泛类（diag/devops/trend/topic/guide）在后，最宽泛的 guide 置末。
#   - **严禁站点元信息词**：mp 文章摘要头部固定含「AI 每日晨报 · 公众号爆款
#     / 实操」，故「公众号」「爆款」会命中**每一篇** mp，绝不可入规则表。
#   - **警惕正文引子噪音**：摘要取正文前 220 字，含大量举例（讲固态硬盘会提
#     「家里的体检报告」「去年双 11」）。故「体检报告」「双11」「购物车」
#     「装修」等词要么删除、要么移入 all 组配对（如 双11 + 优惠/立减）。
#   - **cat/sub 必须存在于 CATEGORIES**：新增规则前先确认子类已登记，
#     否则构建期计数聚合会漏桶（守恒断言失败 200001）。
#   - **tools/guide、tools/devops、tools/telecom 等子类故意缺 match 字段**：
#     缺 match 即不参与文件名匹配，完全由内容关键词驱动，不要随意补。
#   - **fund-*.html 走 _URL_FALLBACKS**：不得用「基金/持仓/收益率」等泛词抢它。
#
# 2026-10-15 全量实测（真实链路口径 title + 正文前 220 字，668 篇 mp）：
#   - V1 命中率（非兜底）24.4% → 87.3%（目标 ≥85%）
#   - 明细：另附 A/B 位移清单与误归抽检（既有正确归类漂移多为合理改进：
#     技术/行业文由 guide 归位到 diag/trend）
#   - 排序调整史：diag 必须在 devops 之前，否则「光子计算/量子计算/算力散热」
#     等强技术词会被 devops 的硬件词同分抢走（同分取先声明者）。
## --------------------------------------------------------------------------
# 分类结果结构（2026-10-15 起：主主题 + 相关主题）
# --------------------------------------------------------------------------
# 方案A 主次主题制：一篇文章归入**唯一主主题**（参与目录与计数），
# 其余命中主题作为 related（相关区块展示，不参与计数）——
# 保证「子分类计数之和 = 实际文章总数」的计数唯一性硬约束。

class CategoryRef(object):
    """单个分类引用 (cat, sub)；sub 可能为 None（如 tools 区块无子类）。"""
    __slots__ = ("cat", "sub")

    def __init__(self, cat, sub=None):
        self.cat = cat
        self.sub = sub

    def key(self):
        return (self.cat, self.sub)

    def as_tuple(self):
        return (self.cat, self.sub)

    def __eq__(self, other):
        if isinstance(other, CategoryRef):
            return self.key() == other.key()
        if isinstance(other, tuple):
            return self.key() == tuple(other)
        return NotImplemented

    def __hash__(self):
        return hash(self.key())

    def __repr__(self):
        return "CategoryRef(%s,%s)" % (self.cat, self.sub)

    def __iter__(self):
        return iter((self.cat, self.sub))


class Classification(object):
    """归类结果：primary（唯一主主题，参与计数）+ related（相关主题列表）。

    向后兼容：既有调用点（build_v2.py）以 dict 风格读取
    ``cls["cat"]`` / ``cls["sub"]`` / ``cls["matched"]``，
    通过 ``__getitem__`` / ``get`` 保持等价语义——
    调用方只取 primary 即等价于旧版「单一最佳 (cat, sub)」。

    新增字段：
      matched_by  —— 命中来源，取值 filename / aggregate / content / fallback
      score       —— primary 的命中分数（0 表示兜底）
    """

    __slots__ = ("primary", "related", "matched", "matched_by", "score")

    def __init__(self, primary, related=None, matched=True,
                 matched_by="content", score=0):
        if isinstance(primary, tuple):
            primary = CategoryRef(primary[0], primary[1])
        self.primary = primary
        self.related = list(related or [])
        self.matched = bool(matched)
        self.matched_by = matched_by
        self.score = score

    def __getitem__(self, key):
        if key == "cat":
            return self.primary.cat
        if key == "sub":
            return self.primary.sub
        if key == "matched":
            return self.matched
        if key == "matched_by":
            return self.matched_by
        if key == "score":
            return self.score
        if key == "primary":
            return self.primary
        if key == "related":
            return self.related
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key):
        return key in ("cat", "sub", "matched", "matched_by",
                       "score", "primary", "related")

    def as_dict(self):
        return {
            "cat": self.primary.cat,
            "sub": self.primary.sub,
            "matched": self.matched,
            "matched_by": self.matched_by,
            "score": self.score,
            "related": [r.key() for r in self.related],
        }

    def __iter__(self):
        return iter(self.as_dict().items())

    def __repr__(self):
        return ("Classification(primary=%s,related=%s,matched=%s,%s)"
                % (self.primary, [r.key() for r in self.related],
                   self.matched, self.matched_by))


CONTENT_RULES = [
    {'cat': 'tools', 'sub': 'telecom', 'kw': ['话费', '宽带', '5G', '手机卡', '流量套餐', '运营商', '10086', '10010', '10000', '保号', '携号转网', 'SIM', 'eSIM', '基站']},
    {'cat': 'tools', 'sub': 'traffic', 'kw': ['罚单', '违章', '扣分', '12123', '实线', '申辩词', '驾照', '科目一', '科目二', '驾考', '买车', '车险', '报废', '车牌', '摇号', '上牌', '过户', '4S', '试驾', '充电桩', '车险续保', '电动车', '电瓶车']},
    {'cat': 'tools', 'sub': 'health', 'kw': ['药箱', '过期药', '急救', '护理机构', '长期照护', '失能', '血压', '血糖', '血脂', '疫苗', '过敏', '鼻炎', '眼科', '牙医', '种牙', '助听器', '慢病', '门诊', '住院', '病历', '腰椎', '颈椎', '流感', '哮喘', '呼吸道', '药盒', '保健品', '假牙', '耳鸣', '心电', '减肥', 'ICU', '宠物医疗'], 'all': [['体检', '健康', '体检报告'], ['药', '医院', '医生', '诊', '药盒']]},
    {'cat': 'tools', 'sub': 'labor', 'kw': ['劳动仲裁', '裁员', '赔偿金', 'N+1', '失业金', '社保', '公积金', '涨薪', '跳槽', '简历', '面试', '求职', '投简历', '背调', '试用期', '离职', '辞职', '被裁', '年假', '年终奖', '养老金', '个税', '退税', '补税', '社保基数', '加班费', '二倍工资', '灵活就业', '社保补缴', '居民养老', '居民医保', '医保断缴', '述职', '退休']},
    {'cat': 'tools', 'sub': 'property', 'kw': ['物业', '水电费', '燃气费', '重复收费', '退费', '买房', '首付', '房贷', '房贷利率', '月供', '租房', '押金', '退租', '户型', '房产', '学区', '业主', '电梯', '供暖', '热水器', '洗衣机', '烘干机', '甲醛', '净水器', '家电保修'], 'all': [['账单', '收费', '欠费'], ['物业', '房', '水电', '燃气', '装修', '业主', '小区']]},
    {'cat': 'travel', 'sub': 'guide', 'kw': ['打车', '地铁', '高铁', '报销', '打车费', '旅行', '行程', '旅游', '机票', '航班', '火车票', '酒店', '景区', '自由行', '护照', '签证', '行程单', '12306', '春运', '抢票', '度假', '景点', '游玩']},
    {'cat': 'shopping', 'sub': 'd11', 'kw': ['国补', '百亿补贴', '以旧换新', '到手价', '满减', '优惠券', '领券', '下单价', '预售', '尾款', '立减'], 'all': [['双11', '双十一', '双 11', '双12', '购物节', '大促'], ['优惠', '补贴', '立减', '满减', '到手价', '下单价', '预售', '尾款', '领券', '国补', '比价', '剁手', '下单', '怎么选', '怎么买', '价格带', '预算']]},
    {'cat': 'research', 'sub': 'diag', 'kw': ['芯片', '半导体', '算力', 'GPU', 'CUDA', 'HBM', '光刻', '先进封装', '光子计算', '量子计算', '量子通信', '脑机接口', '数据中心', '液冷', '万卡', '核聚变', '光伏', '氢能', '钙钛矿', '碳捕集', '储能', '人形机器人', '具身智能', '自动驾驶', '手术机器人', '合成生物', '东数西算', 'MoE', '混合专家', '多模态', 'RLHF', '联邦学习', '隐私计算', '世界模型', '端侧', '模型架构', '编码器', '上下文窗口', 'EDA', '数据标注', '数据要素', '黑灯工厂', '柔性制造', '刻蚀', '先进制程', '3D 打印', '增材制造', '可控核聚变', '空间站', '载人航天', '探月', '深空', 'Raft', 'etcd', '分布式', '网关', '模型路由', '故障转移', '可用性', 'Jepsen', '强一致', '共识算法', 'AI 制药', '制药', '合成数据', '机器人', '触觉传感', '力控', '存算一体', '光模块', 'CPO', 'NPO', '电力墙', '算力散热', '液冷', '风冷', '芯片设计', '先进封装', '光刻', '流式数据', '语义检索', '低空经济', '智慧农业', '卫星遥感', '碳定价', '工业软件', '数字孪生', 'eVTOL', '蛋白质设计']},
    {'cat': 'tools', 'sub': 'devops', 'kw': ['装机', '配置单', '内存', '固态', '显卡', '核心显卡', 'CoreMark', '黑苹果', 'Hackintosh', 'Termux', 'Core', '蓝屏', 'CPU', '主板', '机箱', '散热', 'NAS', '软路由', '机顶盒', '家庭服务器', '命令行', '系统重装', 'BIOS', '虚拟机', '双系统', 'Win11 ARM', 'UFS 分区', 'Magisk', '换机', '笔记本', '耳机', '键鼠', '显示器', '路由器', 'Wi-Fi', '续航', '移动固态', '移动硬盘', '红米', '小米', '华为', '荣耀', 'OPPO', 'vivo', '一加', '机械键盘']},
    {'cat': 'research', 'sub': 'macro', 'kw': ['A股', '纳指', '理财', '股票', '投资', '年化', '股价', '财报', '宏观', 'GDP', '通胀', '利率', '汇率', '黄金', '币圈', '比特币', '美联储', '加息', '降息', 'CPI', 'PMI']},
    {'cat': 'research', 'sub': 'fund', 'kw': ['基金日报', '基金报告', '基金群策', '净值', '定投', '申购', '赎回']},
    {'cat': 'industry', 'sub': 'trend', 'kw': ['IPO', '融资', '营收', '发布会', '开源模型', '模型价格', 'token 价格', '用户增长', '下载量', 'GPT-6', 'GPT-5', 'Claude', 'Gemini', 'DeepSeek', 'Qwen', '千问', '豆包', 'Kimi', '阶跃', 'MiniCPM', '面壁', 'OpenAI', 'Anthropic', '马斯克', '模型榜单', '跑分', 'AI 眼镜', 'AI 硬件', '英伟达', 'NVIDIA', '算力大单', '出口管制', 'AI 监管', '备案', '著作权', '数字遗产', '账号继承', '破产', '收购', 'AI 行业', 'AI 产业', '微软', '谷歌', '苹果', '可灵']},
    {'cat': 'industry', 'sub': 'topic', 'kw': ['副业', '搞钱', '小红书', '短视频', '自媒体', '涨粉', '变现', '接单', '私活', '摆摊', '闲鱼', '网文', '短剧', '播客', '带货', '卖课', '知识付费', '私域', '一人公司', '自由职业', '创业', '开店', '考研', '国考', '高考', '预报名', '升学', '家庭教育', '开学', '留学', 'AI 味', '疑似 AI', 'AI 检测', '老年大学', '适老化', '城市生存']},
    {'cat': 'tools', 'sub': 'guide', 'kw': ['用 AI', '让 AI', '问 AI', '请 AI', '找 AI', '拿 AI', '喂给 AI', '丢给 AI', '摊给 AI', '交给 AI', '扔给 AI', 'AI 帮我', 'AI 帮', 'AI 指令', 'AI 编程', 'AI 拍照', 'AI 修', 'AI 字幕', 'AI 写', 'AI 做', 'AI 生成', 'AI 工具', 'AI 助手', 'AI 应用', 'AI 实操', 'AI 玩法', 'AI 帮手', 'AI 效率', 'AI 换脸', 'AI 修图', 'AI 助理', 'AI 会议', 'AI 谈判', 'AI 语音转', 'AI 搜索', 'AI 辅导', 'AI 深度伪造', 'AI 核验', 'AI 5 分钟', 'AI 10 分钟', 'AI 15 分钟', 'AI 20 分钟', 'AI 30 分钟', 'AI 五分钟', 'AI 武装', '提示词', '智能体', '工作流', '知识库', 'Agent', 'RAG', 'Prompt', '本地部署', '效率工具', '快捷指令', '自动化', '周报', '纪要', 'PPT', 'Excel', '报表', '述职', '字幕', '视频剪辑', '剪映', '话术']},
]


# 关键词命中权重：组内 AND 得分高于单词命中
_WEIGHT_OR = 1
_WEIGHT_AND = 2

def _content_score(text: str, rule: dict) -> int:
    """规则对文本的命中分；0 表示不命中。

    ``kw`` 是 OR 关系：任一子串命中即得 1 分（不叠加，避免关键词多的
    规则因词表长而天然占优）。``all`` 是 AND 关系：每组各命中一个即
    得 2 分，用于区分同域词（如「话费」与「套餐」需同时出现才算通信）。
    """
    for kw in (rule.get("kw") or []):
        if kw in text:
            return _WEIGHT_OR
    groups = rule.get("all") or []
    if not groups:
        return 0
    # 真 AND：每一组都必须至少命中一个词，缺一组即不成立。
    # 注意不能「命中一组就 return」——那是 OR-of-AND，会让单组关键词
    # （如「账单」「收费」）压过另一条规则的 OR 命中，造成误归。
    for group in groups:
        if not any(kw in text for kw in group):
            return 0
    return _WEIGHT_AND

# 纯前缀兜底规则（不含 `.*` 的"什么都吃"型）。这类规则无法表达主题，
# 若放在文件名匹配阶段会导致内容关键词永远轮不到执行——因为
# `^mp-.*\.html$` 会把所有公众号长文都标记为 matched=True，
# 让兜底伪装成命中。故拆到内容匹配之后单独处理。
_URL_FALLBACKS = [
    (r"^ai-news-.*\.html$", "news", "daily"),
    (r"^fund-.*\.html$", "research", "fund"),
]

def _filename_match(base: str):
    """仅匹配「有主题特征」的文件名规则，返回 (cat, sub) 或 None。

    跳过 WILDCARD_RULES 里的通配兜底规则（如 insight/wechat 的
    `^mp-.*\.html$`），否则它会对所有 mp- 文章命中，把内容关键词
    判断整个吞掉——这是「283/305 篇全兜底进 insight」的直接根因。
    """
    for c in CATEGORIES:
        for sub in (c["children"] or []):
            key = (c["key"], sub["key"])
            if key in WILDCARD_RULES:
                continue
            pat = sub.get("match") or ""      # 缺 match 的子类不参与文件名匹配
            if pat and re.match(pat, base):
                return c["key"], sub["key"]
    return None

# 通配兜底规则：只能在前置规则全部落空后命中。
# 新增分类时若写了 `^mp-.*\.html$` 这类"什么都吃"的模式，
# 必须同步加入本集合，否则会再次吞掉内容关键词判断。
WILDCARD_RULES = {
    ("insight", "wechat"),   # ^mp-.*\.html$ —— 公众号长文的最终归宿
    ("research", "fund"),    # ^fund-.*\.html$
    ("tools", "guide"),      # ^\d{2}-.*\.html$
}

# --------------------------------------------------------------------------
# 聚合页识别（2026-10-15 新增）
# --------------------------------------------------------------------------
# 「公众号爆款精选 · 2026-08-30」这类页面是**一期汇总多条**的索引页，
# 正文里密集出现各主题的行业新闻（芯片/融资/模型…），会被内容关键词规则
# 判成 research/diag、industry/trend 等具体子类——但它本身并不是
# 某一主题的文章，出现在分类目录里会让读者困惑、也会让该子类计数虚高。
#
# 因此在**内容规则打分之前**做前置判定，直接归到 insight/wechat，
# matched_by="aggregate"，related 置空，并在归类报表单独列出。
#
# 判定用「标题关键词」而非文件名：实测文件名是 mp-20260820-baokuan.html，
# 关键词在标题里（公众号爆款精选 / 每日搞钱案例快报），
# 标题比文件名更贴近人的认知，也不会误伤正常文章的英文 slug。
AGGREGATE_TITLE_KEYS = ("爆款精选", "每日搞钱案例快报")

def is_aggregate_page(title: str) -> bool:
    """判断是否为聚合/索引页（多篇汇总，非单一主题文章）。"""
    return any(k in (title or "") for k in AGGREGATE_TITLE_KEYS)

def classify_content(url: str, title: str = "", summary: str = "") -> Classification:
    """内容归类：先文件名正则，再内容关键词，最后前缀兜底。

    返回 Classification（含 primary + related），同时向后兼容 dict 访问：
      cls["cat"] / cls["sub"] / cls["matched"]  —— 与旧版 dict 返回等价
      cls.primary    —— CategoryRef(cat, sub)，唯一主主题（参与计数）
      cls.related    —— [CategoryRef, ...]，相关主题（不参与计数，上限 5）
      cls.matched_by —— filename | content | fallback
      cls.score      —— primary 命中分数（0 表示走兜底）

    判定次序（保持不变，防回归）：
      1. 文件名主题正则（跳过 WILDCARD_RULES 通配兜底）——命中即定论，
         primary 唯一、related 空；
      1.5 聚合页前置排除（「公众号爆款精选 / 每日搞钱案例快报」等一期汇总
         多篇的索引页）→ primary=(insight, wechat)、matched_by="aggregate"，
         related 置空。必须早于内容规则，否则会被正文里密集的行业新闻词
         判成具体子类，污染子类计数；
      2. 内容关键词打分——命中规则按 (分数降序, 声明顺序升序) 排序，
         primary = 第一条，related = 第 2..6 条去重截断（跳过与 primary
         相同的 (cat, sub)），同分取先声明者以保证确定性；
      3. 前缀兜底（_URL_FALLBACKS / mp- 通配）——matched=False。

    单条规则的关键词匹配异常会被吞掉（该规则视为不命中），
    不阻断整篇归类；整篇归类异常由调用方 build_v2 降级到前缀兜底
    并标记归类报表（错误码 100001）。
    """
    base = _basename(url)
    # 1) 文件名主题正则（最高优先，保持旧行为）
    if base:
        hit = _filename_match(base)
        if hit:
            return Classification(primary=(hit[0], hit[1]),
                                  matched=True, matched_by="filename",
                                  score=_WEIGHT_AND)

    # 1.5) 聚合页前置排除（2026-10-15）：必须在内容规则**之前**判定，
    #      否则这类一期汇总多篇的索引页会被下方关键词规则按正文里
    #      密集出现的行业新闻判成具体子类，污染计数与目录。
    if is_aggregate_page(title):
        return Classification(primary=("insight", "wechat"),
                              matched=True, matched_by="aggregate",
                              score=0)

    # 2) 内容关键词（标题+摘要）——读真实内容，不靠英文 slug 猜主题
    text = ((title or "") + " " + (summary or "")).strip()
    if text:
        scored = []
        for order, rule in enumerate(CONTENT_RULES):
            try:
                s = _content_score(text, rule)
            except Exception:
                # 单条规则异常（如词表结构错）只跳过该规则，
                # 不影响其它规则打分——构建期不因一条坏规则全量错归。
                continue
            if s > 0:
                scored.append((s, order, rule))
        if scored:
            # 分数降序；同分按声明顺序升序（先声明者优先），保证确定性。
            scored.sort(key=lambda x: (-x[0], x[1]))
            top_score, _top_order, top_rule = scored[0]
            primary = CategoryRef(top_rule["cat"], top_rule.get("sub"))
            related, seen = [], {primary.key()}
            for _s, _o, r in scored[1:]:
                ref = CategoryRef(r["cat"], r.get("sub"))
                if ref.key() in seen:
                    continue
                seen.add(ref.key())
                related.append(ref)
                if len(related) >= 5:
                    break
            return Classification(primary=primary, related=related,
                                  matched=True, matched_by="content",
                                  score=top_score)

    # 3) 纯前缀兜底（权威但无主题信息，标记为未归类）
    if base:
        for pat, cat, sub in _URL_FALLBACKS:
            if re.match(pat, base):
                return Classification(primary=(cat, sub),
                                      matched=False, matched_by="fallback",
                                      score=0)
    if base.startswith("mp-"):
        return Classification(primary=("insight", "wechat"),
                              matched=False, matched_by="fallback", score=0)
    return Classification(primary=("tools", None),
                          matched=False, matched_by="fallback", score=0)


def sort_key(card: dict, priority: int = 99):
    """卡片排序键（2026-10-13 起：发布时间倒序 + 稳定次级键）。

    排序语义（三级，严格按此优先级）：
      1. ``day`` 降序 —— 发布时间靠后的卡片排在最前面。
      2. 发布时间相同时，**显式置顶**（priority < 99）的卡片排在该日之前，
         置顶者之间按 priority 升序（数值小 = 更靠上）。
      3. 仍相同时，按卡片 URL 派生的文件名**降序**作为次级排序字段。
         用降序是为了让整个元组能安全地交给 ``sorted(..., reverse=True)``：
         取反后语义仍可读 —— ``(day, pin_flag, filename)`` 越大越靠前。
         文件名即发布时的唯一标识，同一天内不重复，足以保证顺序稳定、
         重跑构建结果不抖动。

    为什么 pin 不用 ``-priority`` 参与排序：若把 -priority 当第三个元组元，
    置顶项与普通项混排时会出现「置顶但文件名靠前」项排在置顶末尾的反直觉
    结果。改成置顶开关后，同一天内要么「置顶组 → 普通组」，要么「全普通」，
    不会出现半置顶的乱序。

    返回 (day, pin_flag, pin_rank, filename)：调用方用 reverse=True。
    pin_flag ∈ {1, 0}；pin_rank 用 -priority 反序，使 priority 小的置顶更靠前。
    """
    day = card.get("day") or ""
    filename = _basename(card.get("url") or "")
    pin_flag = 1 if priority < 99 else 0
    pin_rank = -priority if pin_flag else 0
    return (day, pin_flag, pin_rank, filename)

def sort_cards(cards, priority_map=None):
    """按 ``sort_key`` 倒序排卡片；默认排序 = 发布时间倒序。"""
    pm = priority_map or {}
    return sorted(cards, key=lambda c: sort_key(c, pm.get(c.get("url"), 99)),
                  reverse=True)

def period_label(sub_key: str) -> str:
    for c in CATEGORIES:
        for sub in (c["children"] or []):
            if sub["key"] == sub_key:
                return sub["title"]
    return ""
