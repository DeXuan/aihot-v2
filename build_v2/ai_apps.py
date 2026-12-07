# -*- coding: utf-8 -*-
"""ai_apps.py — DIY 专栏「AI 应用全景目录」页（/web/ai-apps.html）

两条互补入口，职责不同、清单不重复维护：

  · 首页 #server-diy-apps（9 类 / 61 个）——站内可直达自研应用的**浏览入口**，
    卡片带图标可点进应用，由 render.py 的 DIY_APP_CATS 维护。
  · 本页（13 类）——**全专栏视角的检索与引用索引**：除上述自研应用外，
    还收录散落在「专栏文章」区的 AI 编程工具、模型网关、Agent 平台、
    模型与视觉服务，以及仅被提及的第三方应用；并把 14 个聚合壳折叠、
    同源识别（中英双名 / 同名不同应用 / 同品牌不同产品）、原文数字矛盾
    一并写明。

站内 URL 一律做文件存在性检查：不存在的降级为纯文本，不产生死链。
"""
import datetime
import html as _html
import json
import os

WEB_ROOT = "/var/www/aihot-v2"

# ── 13 类全景（与定稿版一致）────────────────────────────────────────
# (名称, URL 或 None, 是否描述不足/存疑标记)
CATS = [
    {
        "name": "AI 编程与终端工具",
        "basis": "自然语言驱动代码生成与终端会话 → 日常开发、全机升级运维",
        "apps": [
            ("Claude Code", None, ""), ("Codex", None, ""),
            ("Perplexity Comet", None, ""), ("deepseek-tui", None, ""),
            ("@deepseek-ai/dsh", None, ""), ("CC Switch", None, "不足"),
            ("@mimo-ai/cli", None, "不足"), ("vibe-trading-ai", None, "不足"),
        ],
        "note": "Claude CLI 即 Claude Code；Comet 为 AI 浏览器，因辅助检索归此；"
                "Codex 仅见于 DevTop 配置模板与双网关适配；标「不足」者仅出现名称。",
    },
    {
        "name": "模型网关与 API 路由",
        "basis": "聚合多模型、统一 OpenAI/Anthropic 兼容入口、故障 failover → 自建 LLM 基础设施",
        "apps": [
            ("9router（:20128）", None, ""), ("Agent2API（:3065）", None, ""),
            ("omniroute", None, ""), ("claude-code-router", None, ""),
        ],
        "note": "四者为并列产品（同功能不同实现），不合并；《双网关故障自动切换》的 "
                "nginx+failover.sh 是运维方案而非产品，不计入。",
    },
    {
        "name": "AI Agent 平台与工作台",
        "basis": "智能体会话/项目工作台 → 指挥 AI 干活、内容生产、开发环境",
        "apps": [
            ("WorkBuddy", None, ""), ("WorkBuddy-DevTop", None, ""),
            ("Token 消耗看板", "/web/token-dashboard.html", ""),
            ("Hermes", None, ""), ("商汤小浣熊", None, ""),
            ("Trae Work", None, ""), ("华为码道", None, ""),
            ("千问 Work", None, ""), ("CatPaw", None, "不足"),
            ("AutoClaw", None, "不足"),
        ],
        "note": "WorkBuddy 三件套并为一条（DevTop 为其 CentOS 7.9 部署版、Token 看板读其用量）；"
                "小浣熊即商汤小浣熊；CatPaw/AutoClaw 仅见于 Agent2API 支持列表；"
                "Hermes 兼网关 fallback 职责（备选类别：模型网关）。",
    },
    {
        "name": "LLM 模型 · 推理引擎 · 视觉/OCR",
        "basis": "被调用或本地部署的模型与服务本体 → 对话、编码、识图、端侧推理",
        "apps": [
            ("sensenova-6.8-flash-lite（主）", None, ""),
            ("deepseek-v4-flash", None, ""), ("nemotron-3-ultra-550b-a55b", None, ""),
            ("mimo-v2.5-free", None, ""), ("big-pickle", None, "不足"),
            ("north-mini-code:free", None, "不足"),
            ("dots-3-note-preview:free", None, "不足"),
            ("duanyan", None, "不足"), ("GLM", None, "不足"), ("Flash", None, "不足"),
            ("OpenRouter", None, ""), ("Atria", None, ""),
            ("Qwen2.5-1.5B/3B + llama.cpp", None, ""),
            ("豆包视觉", None, ""), ("Qwen-VL-Max", None, ""),
            ("腾讯云票据 OCR", None, ""),
        ],
        "note": "按「供给形态」合并为一条（原文均以配置/降级链出现）；豆包、千问系在第 3 类"
                "另有产品形态，交叉引用不重复计数。",
    },
    {
        "name": "自研 · AI 生成与生态沙盒",
        "basis": "AI 驱动的生成/演化/对话玩法 → 情绪表达、创意写作、虚拟生态、个人软件铸造",
        "apps": [
            ("万相 · 大肥鱼", "/web/wanxiang/wanxiang.html", ""),
            ("灵感肥鱼 · Muse", "/web/wanxiang/muse.html", ""),
            ("共演肥鱼 · Echo", "/web/wanxiang/echo.html", ""),
            ("大肥鱼 · 记忆博物馆", "/web/wanxiang/memory.html", ""),
            ("生灵工作室 SHENGLING", "/web/shengling/", ""),
            ("涌现之界 EMERGENTIA", "/web/emergentia.html", ""),
            ("文始 GENESIS", None, "不足"),
            ("字灵 Ziling v2.0", "/web/ziling_v2.html", ""),
            ("音律字灵 Yinlu", "/web/yilu.html", ""),
            ("声命 Sonic Life", "/web/sonic.html", ""),
            ("心流花园", "/web/xinliu.html", ""),
            ("回响 Echo（文明沙盒）", "/web/echo.html", ""),
            ("九宫玄筑", "/web/fengshui.html", ""),
            ("气韵山水", "/web/ink.html", ""),
            ("FORGE 铸", "/web/forge/", ""),
            ("FORGE · 炉", "/web/forge-debate/", ""),
            ("AI 大事记 EVENTDECK", "/web/eventdeck/", "存疑"),
            ("神经星云 NeuroVerse", "/web/neuroverse/", ""),
            ("深时 DEEPTIME", "/web/deeptime/", ""),
        ],
        "note": "前两条为原文明确「合一」/「2 个世界」的产品线；记忆博物馆的合并依据是"
                "万相页单向声明「三层合一」（非双向互证）；FORGE 铸与炉为同品牌两产品，分列。"
                "神经星云为 2026-11-18 新增条目（本轮 97 篇抽取截止时尚未上线），"
                "按「浏览器内亲手训练神经网络」归入本类；深时 DEEPTIME 为时间尺度"
                "科普可视化（对数时间轴），与神经星云同属「非记账」知识路线。",
    },
    {
        "name": "自研 · 生活事务 AI 工具",
        "basis": "面向具体生活任务的 AI 辅助 → 用药、合同、电商、关系、家庭档案、金句卡片",
        "apps": [
            ("家药", "/web/med-reminder.html", "不足"),
            ("AI 家庭事务管家", "/web/mp-20261022-family-keeper-app.html", ""),
            ("ListingAI", "/web/listingai.html", ""),
            ("关系助手", "/web/relation-helper.html", ""),
            ("合同审查助手", "/web/contract-review.html", "存疑"),
            ("晨语卡 MornCard", "/web/morncard/", "存疑"),
        ],
        "note": "合同审查助手自述「规则化 mock、不使用 AI」；家药未写 AI 字样；"
                "MornCard 页脚「由 AI 自动化任务生成」指页面本身而非应用能力；"
                "家庭事务管家的「家庭药箱」模块与家药功能同构，但原文未声明同一应用，不合并。",
    },
    {
        "name": "量化套件 · 预测与校准",
        "basis": "个人判断/信念的可测化与 Brier 校准 → 预言记账、假设检验、信条复核",
        "apps": [
            ("ECHO 回响", "/web/echo/", ""), ("AGORA 论", "/web/agora/", ""),
            ("AGORA 市", "/web/agora-predict/", ""), ("NEXUS 枢", None, "不足"),
            ("FATE 预测中心", "/web/fate/", ""), ("OMEN 兆", "/web/omen/", ""),
            ("PROBE 探针", None, "不足"), ("TRIAL 试", None, "不足"),
            ("HERESY 异端", None, "不足"),
        ],
        "note": "PROBE/TRIAL 为 INQUIRY 与 SHIYANTAI 两壳共用，只记一次；OMEN 备选类别："
                "价值观治理。",
    },
    {
        "name": "量化套件 · 时间·精力·能量",
        "basis": "量化时间/精力/能量的转化效率 → 作息、预算、饮食、执行记录",
        "apps": [
            ("CHRONO 节律", "/web/chrono/", ""), ("TEMPO 时间流", None, "不足"),
            ("TIDE 潮汐", "/web/tide/", ""), ("AURA 灵韵", "/web/aura/", ""),
            ("ENTROPY 熵", "/web/entropy/", ""), ("COMMIT 提交", "/web/commit/", ""),
            ("RESONANCE 振", None, "不足"), ("SPECTRA 谱", None, "不足"),
        ],
        "note": "AURA 跨源读 ATTRACTOR/STATUS/CHRONO/PLUMB/STAKES/COMMIT 六应用本地数据；"
                "其 PLATE 为子模块不单列。",
    },
    {
        "name": "量化套件 · 决策·风险·AI 治理",
        "basis": "把决策、风险、AI 授权变成可计算对象 → 岔路推演、风控、权限审计",
        "apps": [
            ("PARALLAX 视差（决策望远镜）", "/web/parallax/", ""),
            ("RIFT 裂", None, "不足"),
            ("STAKES 风险敞口", "/web/stakes/", ""),
            ("ATTRACTOR 吸引子", "/web/mp-20261031-attractor-phase-space.html", ""),
            ("STATUS 状态", None, "不足"),
            ("MANDATE 委任状", "/web/mandate.html", ""),
        ],
        "note": "MANDATE 审计对象是「授予 AI 的权限」而非人生数据，且自述零外部请求"
                "（备选类别：AI 治理）；ATTRACTOR 兼独立文章与 SIMULATION 成员，已合并。",
    },
    {
        "name": "量化套件 · 叙事·记忆·梦境",
        "basis": "把记忆与事件编译为叙事并审计质量 → 回忆、梦境、个人史",
        "apps": [
            ("WEAVE 织", "/web/weave/", ""), ("MYTHOS 章回", "/web/mythos/", ""),
            ("RELIVE 拾光（记忆回望机）", "/web/relive.html", ""),
            ("一脉 LINEAGE（家庭时间机器）", "/web/lineage/", ""),
            ("DREAM 梦", "/web/dream/", ""), ("SAGA 传", None, "不足"),
            ("FOSSIL 化石", None, "不足"), ("IDIOM 语纹", None, "不足"),
            ("PROXY 替", None, "不足"),
        ],
        "note": "WEAVE 为零 LLM 模板引擎（原文明示）；DREAM 含 IRT 噩梦复健"
                "（备选类别：健康）；一脉为家庭代际记忆（谱系+时间河+时代切片），"
                "与 RELIVE 的个人记忆互补。",
    },
    {
        "name": "量化套件 · 价值观·关系·治理·习惯",
        "basis": "审计价值观对齐、社交结构、承诺、持有物与习惯 → 自我治理与减负",
        "apps": [
            ("PLUMB 铅垂", "/web/plumb/", ""), ("CHORD 弦", None, "不足"),
            ("ANCHOR 锚", None, "不足"), ("PACTS 协定", None, "不足"),
            ("HALO 光环", None, "不足"), ("FRICTION 摩擦", None, "不足"),
            ("DRIFT 漂", None, "不足"), ("GAME 局", "/web/game/", ""),
            ("EPIDEMIC 疫", "/web/epidemic/", ""),
            ("ATTENTION 注意力", "/web/attention/", ""),
            ("SHED 卸", "/web/shed/", ""), ("HOLDCO 人生董事会", "/web/holdco/", ""),
            ("GOVERN 治理台", "/web/govern/", ""), ("PRISM 棱镜", "/web/prism/", ""),
        ],
        "note": "SHED 跨读 TEMPO/PLUMB/STAKES/AURA（备选类别：时间能量）；ANCHOR 按原文归 "
                "GRAVITY 壳（备选类别：决策风险）。",
    },
    {
        "name": "自研 · 运维与活动分析看板",
        "basis": "拉取外部平台数据 → 多维评分 → 筛选排行 → 投稿评审、二手行情",
        "apps": [
            ("码上创 · 投稿项目精华看板", "/web/vb-top-projects.html", ""),
            ("码上创大赛 · 投稿价值创意看板", "/web/vb-board/", ""),
            ("WorkBuddy 1024 造物挑战分析",
             "/web/mp-20261029-wb-contest-analysis.html", ""),
            ("闲鱼每日捡漏", "/web/server-diy/jianlou-daily.html", "存疑"),
        ],
        "note": "两场活动看板功能同构（采集→加权→分档）并为一条，但为两场不同活动"
                "（CSDN 主办 / WorkBuddy 主办）；码上创两个看板为同一活动的不同版本"
                "（vb-top-projects 精选 12 个；vb-board 全量 453 份三榜 + 410 项搜索）；"
                "闲鱼捡漏全文无 AI 声明、仅规则评分。",
    },
    {
        "name": "第三方 AI 应用（仅提及，未部署/未使用）",
        "basis": "作为行业数据、竞品盘点、他人作品出现 → 本专栏不部署也不使用",
        "apps": [
            ("ChatGPT", None, ""), ("Meta Muse", None, ""), ("Meta AI", None, ""),
            ("Character.AI", None, ""), ("Grok", None, ""), ("Claude", None, ""),
            ("DeepSeek", None, ""), ("夸克", None, ""), ("豆包", None, ""),
            ("Kimi", None, ""), ("元宝", None, ""), ("Gauth", None, ""),
            ("Cursor", None, ""), ("GitHub Copilot", None, ""),
            ("Lovable", None, ""), ("Windsurf", None, ""), ("Manus", None, ""),
            ("Oniri", None, ""), ("Dreambook", None, ""), ("Awoken", None, ""),
            ("lucidsourcekit", None, ""),
            ("麦门打工人续命处方笺", None, ""), ("青禾记账", None, ""),
            ("App 寄存柜", None, ""), ("老醋坊 AI 数智化助手", None, ""),
            ("DevPulse", None, ""),
            ("BUG 急诊室", None, ""), ("opc-agent 工作室", None, ""),
            ("BUG 侦探事务所", None, "存疑"),
        ],
        "note": "整类分 4 组（行业竞品 / 解梦竞品 / 1024 作品 / 码上创作品）；"
                "码上创其余 15 件不收——它们是「被 AI 工具产出的作品」，不是「调用 AI 的应用」；"
                "BUG 侦探事务所原文仅「系统判分」未提 AI，存疑。",
    },
]

# ── 已折叠的聚合壳（14 个，第 4 项为可直达 URL）──────────────────────
SHELLS = [
    ("校准台 CALIBRATION", "ECHO 回响 / AGORA 市 / NEXUS 枢 / FATE 预测中心",
     "折叠；原文标题称「三个预测工具」实列 4 个，矛盾如实保留", "/web/calibration/"),
    ("价值引力场 GRAVITY", "PLUMB 铅垂 / CHORD 弦 / ANCHOR 锚", "折叠", "/web/gravity/"),
    ("人生预算 BUDGET", "TEMPO 时间流", "折叠（单成员壳）", "/web/budget/"),
    ("假设检验场 INQUIRY", "PROBE 探针 / TRIAL 试 / HERESY 异端", "折叠", "/web/inquiry/"),
    ("人生审计台 AUDIT", "FRICTION 摩擦 / DRIFT 漂 / PACTS 协定 / HALO 光环", "折叠",
     "/web/audit/"),
    ("叙事编年 CHRONICLE", "SAGA 传 / FOSSIL 化石 / IDIOM 语纹 / PROXY 替", "折叠",
     "/web/chronicle/"),
    ("频谱 SPECTRUM", "RESONANCE 振 / SPECTRA 谱", "折叠", "/web/spectrum/"),
    ("推演台 SIMULATION",
     "PARALLAX 视差 / RIFT 裂 / STAKES 风险敞口 / ATTRACTOR 吸引子 / STATUS 状态", "折叠",
     "/web/simulation/"),
    ("生灵工作室 SHENGLING", "涌现之界 EMERGENTIA / 文始 GENESIS", "折叠（原文「2 个世界」）",
     "/web/shengling/"),
    ("总账 LEDGER", "WEAVE 织 / PRISM 棱镜",
     "折叠；标题 19、页内 13、WEAVE 正文 12，三处数字不一致", "/web/ledger/"),
    ("治理 GOVERNANCE", "HOLDCO 人生董事会 / GOVERN 治理台", "折叠", "/web/governance/"),
    ("人生审计仪工作台 SHENJI",
     "9 台：FOSSIL / PACTS / IDIOM / HERESY / PROXY / HALO / FRICTION / SAGA / DRIFT",
     "折叠；9 台均已归位，无遗漏", "/web/shenji/"),
    ("人生实验台 SHIYANTAI", "TRIAL 试 / PROBE 探针",
     "折叠；与 INQUIRY 成员重叠，同一应用只记一次", "/web/shiyantai/"),
    ("万相 · 大肥鱼 WANXIANG", "灵感肥鱼 Muse / 共演肥鱼 Echo / 记忆博物馆",
     "折叠（标题即「Muse/Echo/Memory 合一」）", "/web/wanxiang/wanxiang.html"),
]

# ── 同源识别：中英双名（合并）────────────────────────────────────────
ALIAS = [
    ("决策望远镜", "PARALLAX 视差", "推演台壳页"),
    ("铅垂", "PLUMB", "价值引力场壳页"),
    ("记忆回望机", "RELIVE 拾光", "专栏条目原题「记忆回望时间机器」"),
    ("人生董事会", "HOLDCO", "页题即「HOLDCO 人生董事会」"),
    ("回响（校准预测）", "ECHO 回响", "校准台壳页"),
]

# ── 同名不同应用（不合并）────────────────────────────────────────────
DISAMB_SAME = [
    ("Echo / 回响",
     "① ECHO 回响（自我预测）② 回响 Echo（文明沙盒）③ 共演肥鱼 · Echo（情绪共鸣）"
     "——独立页、独立数据键，仅重名"),
    ("Muse",
     "① 灵感肥鱼 · Muse（万相创作伴侣）② Meta Muse（Meta 陪伴应用）"
     "③ 缪斯 Muse · 一笔生灵（/web/muse/，一笔画出生灵）——三个独立应用，仅重名"),
]

# ── 同品牌不同产品（分列，备选注释）──────────────────────────────────
DISAMB_BRAND = [
    ("Claude", "Claude Code（CLI 编程）/ Claude（对话应用）"),
    ("千问 / Qwen", "千问 Work（编程工具）/ Qwen2.5（端侧模型）/ Qwen-VL-Max（视觉）"),
    ("DeepSeek", "deepseek-v4-flash（模型链）/ DeepSeek（市场提及）"),
    ("豆包", "豆包视觉（实际选型）/ 豆包（市场提及）"),
    ("WorkBuddy", "工作台 + DevTop + Token 看板（已合并）、1024 挑战（活动主办方）"),
    ("FORGE", "FORGE 铸（铸造工具）/ FORGE · 炉（多智能体辩论）——同品牌两产品，分列"),
]

# ── 原文自相矛盾（如实保留，不擅改）──────────────────────────────────
CONFLICT = [
    ("校准台 CALIBRATION", "标题称「三个预测工具」，页面实列 4 个（ECHO/AGORA 市/NEXUS/FATE）"),
    ("总账 LEDGER", "标题称「19 个应用的数据」，页内称「13 个应用」"),
    ("织 WEAVE", "标题称「19 个 AI 应用的数据」，正文称「12 个应用」并列 12 项"),
]

# ── 归类边界与合并说明 ──────────────────────────────────────────────
BOUNDARY = [
    ("分类维度",
     "横向按「供给层级」：自建基础设施 → 模型/引擎 → 工具平台 → 自研应用 → 外部提及；"
     "纵向按「核心功能与使用场景」。占比最大的量化套件再分预测校准 / 时间能量 / "
     "决策风险 / 叙事记忆 / 价值观治理五组。"),
    ("聚合壳折叠",
     "14 个聚合壳本身是导航页而非应用，成员已逐一归位，应用条目零丢失；"
     "同一应用在多个壳内出现（PROBE/TRIAL 等）只记一次。"),
    ("同产品线合并",
     "万相三合一、生灵工作室两世界、WorkBuddy 三件套，均有原文明确声明；"
     "记忆博物馆的合并依据是万相页单向声明「三层合一」，非双向互证。"),
    ("同名不合并",
     "Echo×3、Muse×2 只做消歧不合并（见「同名不同应用」）；同品牌不同产品"
     "（Claude、千问、DeepSeek、豆包、FORGE）按场景分列并互相注明。"),
    ("AI 的真实边界",
     "专栏 38 个套件应用绝大多数是纯前端本地计算（原文反复写「零依赖单文件」「零外链」"
     "「全部计算在本机完成」「无外部请求」）。明确调用 LLM 或外部 AI 服务的只有 "
     "FORGE 铸、FORGE · 炉、回响 Echo（界面显示「网关待机」）、九宫玄筑、气韵山水、"
     "心流花园等少数；WEAVE 更是自陈「V1 完全不调用大模型」。因此「AI 应用」在此的"
     "准确含义是「AI 时代主题与 AI 隐喻框架下的个人量化工具」，而非「调用大模型的应用」。"),
    ("未纳入项",
     "metro3d、CoreMark 评测、黑苹果、MIX2S 装 Win11 等硬件/系统类 DIY；飞书、Tailscale、"
     "Home Assistant、AdGuard Home、Ray、cloudflared 等非 AI 基础设施；仅出现在站内"
     "「同主题推荐」链接中的 Synergy AI、命途、文始宇宙等（不属专栏条目）；"
     "委任状文中的邮箱/支付/采购等示例代理（种子数据，非独立应用）。"),
]


# 「新」角标自动化：构建状态文件记录每个站内 URL 在目录里的**首次出现日期**，
# 首见 NEW_DAYS 天内视为「新」，到期自动摘牌。
# 为什么不用手工清单（旧 NEW_URLS 方案）：并发会话每挂一个新应用都要人工补表，
# 已出现四次（NeuroVerse / 涌现 / 梦笔 / 缪斯）；也不能按文件 mtime 判定——
# 构建会重写页面使 mtime 全部变新。状态文件放 STATE_DIR（与 baseline.json 同级），
# 只在登记变化时原子写盘，连续构建幂等。
_STATE_DIR = os.environ.get("AIHOT_V2_STATE_DIR", "/var/lib/aihot-v2")
_SEEN_PATH = os.path.join(_STATE_DIR, "ai-apps-seen.json")
NEW_DAYS = 45

# 状态文件首次播种用：这批 2026-11 中旬上线的记为「近」，其余存量一律记旧，
# 避免首跑把全部 140+ 项都标成「新」。
_SEED_RECENT = {
    "/web/vb-board/",       # 码上创大赛价值创意看板
    "/web/neuroverse/",     # 神经星云
    "/web/emergence/",      # 涌现 · 活体算法博物馆
    "/web/poemverse/",      # 梦笔 PoemVerse
    "/web/muse/",           # 缪斯 Muse · 一笔生灵
}
_SEED_OLD = "2025-01-01"   # 远早于 NEW_DAYS 窗口，存量一律不标「新」
_SEED_NEW = "2026-11-16"


def _compute_new_urls(cats):
    """返回 {url: 首见日期} 中仍在「新」期内的条目，并顺带登记本轮全部 URL。

    核心机制：状态文件里没有的 URL 一律记为今天——并发会话在
    DIY_ARTICLES 挂新应用后，下次构建自动入册、自动打「新」，零人工。
    """
    today = datetime.date.today()
    try:
        with open(_SEEN_PATH, encoding="utf-8") as f:
            seen = json.load(f) or {}
    except (OSError, ValueError):
        seen = {}
    # 状态文件可能是合法 JSON 但 schema 非法（如日期为 null），
    # 直接比较会 TypeError —— 统一过滤为「字符串且形如 YYYY-MM-DD」的条目。
    if isinstance(seen, dict):
        seen = {u: d for u, d in seen.items()
                if isinstance(d, str) and len(d) >= 10 and d[4] == "-"}
    else:
        seen = {}
    first_run = not seen
    urls = [u for c in cats for (_n, u, _f) in c["apps"] if u]
    urls += [s[3] for s in SHELLS if s[3]]
    changed = False
    for u in urls:
        if u in seen:
            continue
        seen[u] = (_SEED_NEW if u in _SEED_RECENT else _SEED_OLD) if first_run \
            else today.isoformat()
        changed = True
    if changed:
        try:
            os.makedirs(_STATE_DIR, exist_ok=True)
            tmp = _SEEN_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(seen, f, ensure_ascii=False, indent=1)
            os.replace(tmp, _SEEN_PATH)
        except OSError:
            pass  # 状态写失败只影响角标，不影响页面
    cutoff = (today - datetime.timedelta(days=NEW_DAYS)).isoformat()
    return {u: d for u, d in seen.items() if d >= cutoff}


def esc(s):
    return _html.escape(str(s or ""), quote=True)


# 本地搜索：纯前端过滤 139 个 chip，无请求、无依赖。
# 无 JS 时搜索框保持 hidden，页面按静态目录完整可读（渐进增强）。
FIND_JS = """<script>/*ai-apps-find*/(function(){
var q=document.getElementById('q'),box=document.getElementById('find'),
    n=document.getElementById('qn'),onlyNew=document.getElementById('qnew');
if(!q||!box)return;
box.hidden=false;
var cats=[].slice.call(document.querySelectorAll('section.cat[data-cat]'));
var total=0;
cats.forEach(function(s){total+=s.querySelectorAll('.chip').length;});
var timer=0;
function run(){
  var v=(q.value||'').trim().toLowerCase(), newOnly=!!(onlyNew&&onlyNew.checked);
  if(!v && !newOnly){
    cats.forEach(function(s){
      s.classList.remove('is-hide');
      [].forEach.call(s.querySelectorAll('.chip'),function(c){c.classList.remove('is-hide');});
    });
    n.textContent='';
    return;
  }
  var shown=0;
  cats.forEach(function(s){
    var inCat=v && (s.getAttribute('data-cat')||'').indexOf(v)>=0, k=0;
    [].forEach.call(s.querySelectorAll('.chip'),function(c){
      var hit=true;
      if(newOnly && !c.querySelector('.b-new')) hit=false;
      if(v && !inCat && (c.getAttribute('data-n')||'').indexOf(v)<0) hit=false;
      c.classList.toggle('is-hide',!hit);
      if(hit)k++;
    });
    s.classList.toggle('is-hide',k===0);
    shown+=k;
  });
  n.textContent=(shown?('命中 '+shown+' / '+total):'无匹配');
}
function syncHash(){
  var v=(q.value||'').trim();
  try{
    if(v) history.replaceState(null,'','#q='+encodeURIComponent(v));
    else history.replaceState(null,'',location.pathname+location.search);
  }catch(e){}
}
function apply(){ if(timer)clearTimeout(timer); timer=setTimeout(function(){run();syncHash();},90); }
q.addEventListener('input',apply);
if(onlyNew){ onlyNew.addEventListener('change',run); }
function visibleChips(){
  return [].filter.call(document.querySelectorAll('section.cat:not(.is-hide) .chip'),
    function(c){return c.tagName==='A' && !c.classList.contains('is-hide');});
}
q.addEventListener('keydown',function(e){
  if(e.key==='Escape'){ q.value=''; if(onlyNew)onlyNew.checked=false; run(); syncHash(); q.blur(); return; }
  /* ↓ 从输入框直达首个可见结果 */
  if(e.key==='ArrowDown'){
    var f=visibleChips()[0];
    if(f){ e.preventDefault(); f.focus(); }
  }
});
/* chip 间上下移动；首个再按 ↑ 回输入框（roving 焦点） */
document.addEventListener('keydown',function(e){
  if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;
  var t=e.target;
  if(!t||!t.classList||!t.classList.contains('chip'))return;
  var list=visibleChips(), i=list.indexOf(t);
  if(i<0)return;
  e.preventDefault();
  var n=i+(e.key==='ArrowDown'?1:-1);
  if(n<0){ q.focus(); return; }
  if(n>=list.length) n=list.length-1;
  list[n].focus();
});
/* 深链：#q=关键词 直接还原筛选视图（可分享/可后退） */
(function bootHash(){
  var m=/^#q=(.+)$/.exec(location.hash||'');
  if(!m)return;
  try{ q.value=decodeURIComponent(m[1]); }catch(e){ q.value=m[1]; }
  run();
})();
/* 按 / 聚焦搜索框（常见约定）；已在输入框内或带修饰键时不拦截 */
document.addEventListener('keydown',function(e){
  if(e.key!=='/'||e.metaKey||e.ctrlKey||e.altKey)return;
  var t=e.target, tag=(t&&t.tagName||'').toUpperCase();
  if(tag==='INPUT'||tag==='TEXTAREA'||(t&&t.isContentEditable))return;
  e.preventDefault(); q.focus();
});
})();</script>"""


def _live(url):
    """站内 URL 是否存在（目录补 index.html）。"""
    if not url:
        return False
    rel = url[len("/web/"):] if url.startswith("/web/") else url.lstrip("/")
    p = os.path.join(WEB_ROOT, rel)
    if url.endswith("/"):
        p = os.path.join(p, "index.html")
    return os.path.exists(p)


def _src_line(cat_name):
    """分类出处行：无独立页的条目（模型名/平台/第三方）借此继续阅读。"""
    s = CAT_SRC.get(cat_name)
    if not s:
        return ""
    url, title = s
    if not _live(url):
        return ""
    return (f'<p class="src">出处 · <a href="{esc(url)}">{esc(title)}</a></p>')


def _chip(name, url, flag, new_set=frozenset()):
    badges = []
    if (url or "") in new_set:
        badges.append('<i class="b-new" title="近期新增">新</i>')
    if flag == "不足":
        badges.append('<i class="b-desc" title="原文仅出现名称或描述极简">描述不足</i>')
    elif flag == "存疑":
        badges.append('<i class="b-doubt" title="原文未明确声明 AI 能力或自述非 AI">存疑</i>')
    badge = "".join(badges)
    dn = esc((name or "").lower())
    if url and _live(url):
        return (f'<a class="chip" href="{esc(url)}" data-n="{dn}">{esc(name)}{badge}'
                f'<span class="arw" aria-hidden="true">→</span></a>')
    return f'<span class="chip na" data-n="{dn}">{esc(name)}{badge}</span>'


CSS = """
*{box-sizing:border-box}
body{margin:0;background:var(--bg,#101418);color:var(--text,#e8ecf1);
  font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;padding:0 0 72px}
.wrap{max-width:960px;margin:0 auto;padding:0 20px}
.top{display:flex;align-items:center;gap:12px;padding:18px 0 10px;flex-wrap:wrap}
.top a{color:var(--text2,#98a3b1);text-decoration:none;font-size:14px}
.top a:hover{color:var(--accent,#4f8cff)}
h1{font-size:27px;line-height:1.3;margin:8px 0 8px;font-weight:700}
.lede{color:var(--text2,#98a3b1);font-size:15px;margin:0 0 18px}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
.meta span{font-size:12.5px;color:var(--text2,#98a3b1);
  border:1px solid var(--border,rgba(255,255,255,.12));border-radius:999px;padding:3px 10px}
.meta b{color:var(--accent,#4f8cff);font-weight:700}
.nav{display:flex;flex-wrap:wrap;gap:5px;margin:0 0 16px}
.nav a{font-size:12px;color:var(--text2,#98a3b1);text-decoration:none;
  border:1px solid var(--border,rgba(255,255,255,.12));border-radius:999px;padding:2px 8px}
.nav a:hover{border-color:var(--accent,#4f8cff);color:var(--accent,#4f8cff)}
/* sticky 搜索条留出 3px：注入层 #v2-progress 是 fixed top:0 / height:3px /
   z-index 9997 的阅读进度条，top:0 会让它横穿搜索框顶部。 */
.find{position:sticky;top:3px;z-index:6;display:flex;gap:10px;align-items:center;
  padding:10px 0;margin:0 0 6px;background:var(--bg,#101418)}
.find[hidden]{display:none}
.find input{flex:1;min-width:0;font-size:16px;padding:9px 12px;border-radius:9px;
  color:var(--text,#e8ecf1);background:var(--card,#171c22);
  border:1px solid var(--border,rgba(255,255,255,.12));outline:none;
  -webkit-appearance:none;appearance:none}
.find input::placeholder{color:var(--text3,#7d8899)}
.find input:focus{border-color:var(--accent,#4f8cff)}
.find-n{font-size:12.5px;color:var(--text3,#7d8899);white-space:nowrap;
  min-width:72px;text-align:right}
.fnew{display:inline-flex;align-items:center;gap:5px;font-size:12.5px;
  color:var(--text2,#98a3b1);white-space:nowrap;cursor:pointer;
  border:1px solid var(--border,rgba(255,255,255,.12));border-radius:999px;
  padding:5px 10px;flex:none}
.fnew input{accent-color:var(--accent,#4f8cff);width:14px;height:14px;margin:0;
  cursor:pointer}
.fnew:hover{border-color:var(--accent,#4f8cff);color:var(--accent,#4f8cff)}
/* 页顶「最近新增」条：横向可滚，不占整行高度 */
.fresh{display:flex;gap:10px;align-items:flex-start;margin:0 0 14px;
  padding:11px 13px;border-radius:11px;
  background:color-mix(in srgb,var(--accent,#4f8cff) 7%,var(--card,#171c22));
  border:1px solid color-mix(in srgb,var(--accent,#4f8cff) 24%,transparent)}
.fresh-hd{font-size:12px;font-weight:700;color:var(--accent,#4f8cff);
  white-space:nowrap;padding-top:3px;flex:none}
.fresh-hd::after{content:" ·";opacity:.5}
.fresh-ls{display:flex;flex-wrap:wrap;gap:6px;min-width:0}
.fresh-ls a{display:inline-flex;align-items:baseline;gap:5px;font-size:12.5px;
  text-decoration:none;color:var(--text,#e8ecf1);padding:3px 9px;border-radius:7px;
  background:var(--bg,#101418);border:1px solid var(--border,rgba(255,255,255,.1));
  max-width:100%;word-break:break-word}
.fresh-ls a:hover{border-color:var(--accent,#4f8cff);color:var(--accent,#4f8cff)}
.fresh-ls em{font-style:normal;font-size:10.5px;color:var(--text3,#7d8899)}
.is-hide{display:none!important}
/* 键盘可达性：chip / 导航 / 折叠头 补 focus-visible 焦点环。
   hover 有变色、focus 没有反馈时，纯键盘用户无法定位当前项（WCAG 2.4.7）。 */
.chip:focus-visible,.nav a:focus-visible,.top a:focus-visible,
summary:focus-visible,.find input:focus-visible,.fnew:focus-within{
  outline:2px solid var(--accent,#4f8cff);outline-offset:2px}
.chip:focus-visible{background:color-mix(in srgb,var(--accent,#4f8cff) 16%,transparent);
  border-color:var(--accent,#4f8cff)}
/* 跳转链接：仅键盘聚焦时可见（WCAG 2.4.1） */
.skip{position:absolute;left:-9999px;top:auto;width:1px;height:1px;overflow:hidden}
.skip:focus-visible{position:fixed;left:12px;top:12px;width:auto;height:auto;
  z-index:10002;background:var(--card,#171c22);color:var(--text,#e8ecf1);
  padding:8px 14px;border-radius:8px;border:1px solid var(--accent,#4f8cff);
  font-size:13px;white-space:nowrap}
/* 锚点跳转后目标分类高亮：142 项长页从导航跳下来，若无反馈用户不知道落在哪 */
.cat:target{border-color:var(--accent,#4f8cff);
  box-shadow:0 0 0 1px color-mix(in srgb,var(--accent,#4f8cff) 35%,transparent)}
.totop{display:inline-block;margin:18px 0 0;font-size:13px;text-decoration:none;
  color:var(--text2,#98a3b1);border:1px solid var(--border,rgba(255,255,255,.12));
  border-radius:999px;padding:5px 14px}
.totop:hover{color:var(--accent,#4f8cff);border-color:var(--accent,#4f8cff)}
.cat{background:var(--card,#171c22);border:1px solid var(--border,rgba(255,255,255,.09));
  border-left:3px solid var(--accent,#4f8cff);border-radius:12px;padding:16px 18px;margin:0 0 14px}
.cat h2{font-size:16.5px;margin:0 0 6px;font-weight:700;display:flex;align-items:baseline;gap:8px}
.cat h2 em{font-style:normal;font-size:11.5px;font-weight:600;color:var(--text3,#7d8899);
  border:1px solid var(--border,rgba(255,255,255,.14));border-radius:999px;padding:1px 7px}
.basis{margin:0 0 4px;font-size:13.5px;color:var(--text2,#a8b3c0)}
.note{margin:0 0 12px;font-size:12.5px;color:var(--text3,#7d8899);line-height:1.65}
.src{margin:0 0 11px;font-size:12px;color:var(--text3,#7d8899)}
.src a{color:var(--accent,#4f8cff);text-decoration:none;
  border-bottom:1px dashed color-mix(in srgb,var(--accent,#4f8cff) 45%,transparent)}
.src a:hover{border-bottom-style:solid}
.chips{display:flex;flex-wrap:wrap;gap:7px}
.chip{display:inline-flex;align-items:center;gap:5px;font-size:13px;line-height:1.4;
  padding:5px 10px;border-radius:8px;text-decoration:none;
  max-width:100%;word-break:break-word;
  color:var(--text,#e8ecf1);background:color-mix(in srgb,var(--accent,#4f8cff) 8%,transparent);
  border:1px solid color-mix(in srgb,var(--accent,#4f8cff) 26%,transparent)}
.chip:hover{background:color-mix(in srgb,var(--accent,#4f8cff) 16%,transparent);
  border-color:var(--accent,#4f8cff)}
.chip.na{background:transparent;border:1px dashed var(--border,rgba(255,255,255,.16));
  color:var(--text2,#98a3b1)}
.chip .arw{font-size:11px;opacity:.7}
.chip i{font-style:normal;font-size:10.5px;padding:0 5px;border-radius:4px;line-height:1.6}
.chip .b-desc{color:#d9a23a;background:rgba(217,162,58,.16)}
.chip .b-doubt{color:#e2695f;background:rgba(226,105,95,.16)}
.chip .b-new{color:#3ba55d;background:rgba(59,165,93,.16)}
details{margin:0 0 12px;border:1px solid var(--border,rgba(255,255,255,.09));
  border-radius:12px;background:var(--card,#171c22);overflow:hidden}
summary{cursor:pointer;padding:13px 18px;font-size:14px;font-weight:600;
  list-style:none;display:flex;align-items:center;gap:8px}
summary::-webkit-details-marker{display:none}
summary::before{content:"▸";color:var(--accent,#4f8cff);font-size:12px;transition:transform .15s}
details[open] summary::before{transform:rotate(90deg)}
.dbody{padding:0 18px 16px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border,rgba(255,255,255,.07));
  vertical-align:top}
thead th{font-size:12px;color:var(--text3,#7d8899);font-weight:600;white-space:nowrap}
tbody th{font-weight:600;white-space:nowrap;color:var(--text,#e8ecf1)}
td{color:var(--text2,#a8b3c0)}
td a,th a{color:var(--accent,#4f8cff);text-decoration:none}
td a:hover,th a:hover{text-decoration:underline}
.tblwrap{overflow-x:auto}
ul.bd{list-style:none;padding:0;margin:0;font-size:13.5px}
ul.bd li{padding:8px 0;color:var(--text2,#a8b3c0);line-height:1.7;
  border-bottom:1px solid var(--border,rgba(255,255,255,.06))}
ul.bd li:last-child{border-bottom:0}
ul.bd strong{color:var(--text,#e8ecf1)}
.foot{color:var(--text3,#7d8899);font-size:12.5px;line-height:1.8;margin:22px 0 0;
  padding-top:16px;border-top:1px solid var(--border,rgba(255,255,255,.08))}
@media (max-width:600px){
  h1{font-size:22px}.wrap{padding:0 16px}
  .cat{padding:14px 15px;border-radius:10px}
  .chip{font-size:12.5px;padding:5px 9px}
  th,td{padding:7px 8px}
}
"""


def _shell_row(a, b, x, url):
    name = (f'<a href="{esc(url)}">{esc(a)}</a>' if url and _live(url) else esc(a))
    return f'<tr><th>{name}</th><td>{esc(b)}</td><td>{esc(x)}</td></tr>'


# 分类短名：导航条用。全名在 390px 下每个要占 1–2 行，13 个堆成 454px 高
# （实测首屏 844px 全被导航占满，第一个分类要到 926px 才开始），必须缩短；
# 全名保留在 title 属性与分类标题里。
CAT_SHORT = {
    "AI 编程与终端工具": "AI 编程",
    "模型网关与 API 路由": "模型网关",
    "AI Agent 平台与工作台": "Agent 平台",
    "LLM 模型 · 推理引擎 · 视觉/OCR": "模型/视觉",
    "自研 · AI 生成与生态沙盒": "生成沙盒",
    "自研 · 生活事务 AI 工具": "生活事务",
    "量化套件 · 预测与校准": "预测校准",
    "量化套件 · 时间·精力·能量": "时间能量",
    "量化套件 · 决策·风险·AI 治理": "决策风险",
    "量化套件 · 叙事·记忆·梦境": "叙事记忆",
    "量化套件 · 价值观·关系·治理·习惯": "价值治理",
    "自研 · 运维与活动分析看板": "活动看板",
    "第三方 AI 应用（仅提及，未部署/未使用）": "第三方提及",
}

# 分类的英文检索键：中文名无法被子串匹配（搜 gateway / agent / model 命中不了），
# 这里给每个分类挂一组英文关键词，随 data-cat 一起参与过滤。
# 第三组是全拼 + 首字母缩写（无 pypinyin 依赖，手工维护 13 条即可）：
# 搜 wg / wangguan 直达模型网关、sj 直达时间能量、jczl 直达价值治理。
CAT_EN = {
    "AI 编程与终端工具": "coding cli terminal claude code dev programming",
    "模型网关与 API 路由": "gateway router api proxy failover llm router",
    "AI Agent 平台与工作台": "agent platform workbuddy hermes workspace",
    "LLM 模型 · 推理引擎 · 视觉/OCR": "model llm vision ocr inference qwen glm deepseek",
    "自研 · AI 生成与生态沙盒": "generative creative sandbox art music game emergent",
    "自研 · 生活事务 AI 工具": "life assistant contract shopping listing relation",
    "量化套件 · 预测与校准": "prediction calibration forecast brier agora",
    "量化套件 · 时间·精力·能量": "time energy sleep chrono tempo tide",
    "量化套件 · 决策·风险·AI 治理": "decision risk stakes mandate parallax",
    "量化套件 · 叙事·记忆·梦境": "narrative memory dream mythos weave relive",
    "量化套件 · 价值观·关系·治理·习惯": "value relation habit governance plumb chord",
    "自研 · 运维与活动分析看板": "dashboard board activity ops contest",
    "第三方 AI 应用（仅提及，未部署/未使用）": "third party market competitor reference",
}


# 拼音检索键：全拼 + 首字母缩写，让中文分类也能用键盘快速定位。
# 无 pypinyin 依赖（线上未安装），13 条手工维护成本低于引包。
CAT_PY = {
    "AI 编程与终端工具": "biancheng bc zhongduan zd",
    "模型网关与 API 路由": "moxing wangguan wg luyou ly",
    "AI Agent 平台与工作台": "pingtai pt gongzuotai gzt",
    "LLM 模型 · 推理引擎 · 视觉/OCR": "moxing mx tuili tl shijue sj",
    "自研 · AI 生成与生态沙盒": "shengcheng sc shengtai st shahe sh",
    "自研 · 生活事务 AI 工具": "shenghuo shouwu sw gongju gj",
    "量化套件 · 预测与校准": "yuce yc jiaozhun jz lianghua lh",
    "量化套件 · 时间·精力·能量": "shijian sj jingli jl nengliang nl",
    "量化套件 · 决策·风险·AI 治理": "juece jc fengxian fx zhili zl",
    "量化套件 · 叙事·记忆·梦境": "xushi xs jiyi jy mengjing mj",
    "量化套件 · 价值观·关系·治理·习惯": "jiazhi jz guanxi gx xiguan xg",
    "自研 · 运维与活动分析看板": "yunwei yw huodong hd kanban kb",
    "第三方 AI 应用（仅提及，未部署/未使用）": "disanfang dsf tijiting tt",
}


# 分类出处：前四类与部分后段分类的「无独立页」条目（模型名/平台/第三方应用）
# 本身没有可点页面，用户只能看图；这里给每个分类挂一篇最完整的出处文章，
# 把死胡同变成可继续阅读的入口。
CAT_SRC = {
    "AI 编程与终端工具": ("/web/13-ClaudeHermes排障手册.html", "Claude Code 与 Hermes 排障手册"),
    "模型网关与 API 路由": ("/web/11-Hermes9router热切换部署.html", "9 个模型 1 条链：热切换实战"),
    "AI Agent 平台与工作台": ("/web/12-AI工作台部署运维复盘.html", "云端 AI 工作台部署运维复盘"),
    "LLM 模型 · 推理引擎 · 视觉/OCR": ("/web/mp-20261022-family-keeper-app.html", "AI 家庭事务管家：OCR/VL 选型与成本"),
    "自研 · 运维与活动分析看板": ("/web/mp-20261030-csdn-vibe-board.html", "437 个 AI 造物里挑出 18 个"),
    "第三方 AI 应用（仅提及，未部署/未使用）": (
        "/web/mp-20261022-ai-super-app-missing.html", "为什么 AI 时代还没出现微信"),
}


def all_cats():
    """返回 13 类清单，并自动纳入 chip 为「AI互动」的新增条目。

    「AI互动」是 2026-11 起站内新增的一类多模态互动体验（NeuroVerse /
    涌现 · 活体算法博物馆 / 梦笔 PoemVerse …），功能同构（浏览器内实时
    模拟或生成、单文件零外链），无需逐条人工分类。新增条目只需在
    render.py 的 DIY_ARTICLES 里挂 chip「AI互动」，本页下次构建自动收录；
    已在 CATS 中显式出现的 URL 不重复添加（幂等）。
    """
    cats = [{"name": c["name"], "basis": c["basis"], "note": c["note"],
             "en": (CAT_EN.get(c["name"], "") + " " + CAT_PY.get(c["name"], "")).strip(),
             "apps": list(c["apps"])}
            for c in CATS]
    try:
        from build_v2.render import DIY_ARTICLES
    except Exception:                                       # noqa: BLE001
        return cats
    known = {u for c in cats for (_n, u, _f) in c["apps"] if u}
    for a in DIY_ARTICLES:
        u = a.get("url") or ""
        if a.get("chip") != "AI互动" or not u or u in known:
            continue
        name = (a.get("name") or u).split(" · ")[0].strip()
        cats[4]["apps"].append((name, u, ""))
        known.add(u)
    return cats


def write_json(out_dir, cats=None, new_map=None):
    """机器可读导出 `<out_dir>/data/ai-apps.json`。

    与页面同源（all_cats + 状态机），零额外维护；供外部脚本、LLM 检索、
    站长统计消费，也让「目录内容」可被程序化核对而不必解析 HTML。
    """
    cats = cats if cats is not None else all_cats()
    new_map = new_map if new_map is not None else _compute_new_urls(cats)
    payload = {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "source": "build_v2/ai_apps.py",
        "new_window_days": NEW_DAYS,
        "categories": [
            {
                "name": c["name"],
                "basis": c["basis"],
                "note": c["note"],
                "source_article": (CAT_SRC.get(c["name"]) or (None, None))[0],
                "apps": [
                    {"name": n, "url": u or None,
                     "live": bool(u and _live(u)),
                     "new": bool(u and u in new_map),
                     "first_seen": new_map.get(u) if u else None,
                     "flag": f or None}
                    for (n, u, f) in c["apps"]
                ],
            } for c in cats
        ],
        "shells": [{"name": a, "members": b, "note": x, "url": u}
                   for (a, b, x, u) in SHELLS],
        "aliases": [{"alias": a, "app": b, "basis": x} for (a, b, x) in ALIAS],
        "disambiguation_same": [{"name": a, "pointers": b}
                                for (a, b) in DISAMB_SAME],
        "conflicts": [{"item": a, "conflict": b} for (a, b) in CONFLICT],
    }
    p = os.path.join(out_dir, "data", "ai-apps.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)
    return p, len(payload["categories"]), os.path.getsize(p)


def render_page():
    cats = all_cats()
    # 「新」集合来自状态文件（首见 45 天内），随构建自动登记
    new_map = _compute_new_urls(cats)
    new_set = frozenset(new_map)
    total_apps = sum(len(c["apps"]) for c in cats)
    live = sum(1 for c in cats for (_n, u, _f) in c["apps"] if u and _live(u))
    # 最近新增条：按首见日期倒序，只收站内可直达的，最多 8 个
    fresh_items = sorted(
        ((n, u) for c in cats for (n, u, _f) in c["apps"]
         if u in new_map and _live(u)),
        key=lambda x: (new_map[x[1]], x[0]), reverse=True)[:8]
    # 页顶「最近新增」条：把构建期算出的新应用直接摊在首屏，
    # 用户不必滚动或依赖搜索就能看到站点最近在长什么
    fresh_html = ""
    if fresh_items:
        links = "".join(
            f'<a href="{esc(u)}">{esc(n)}'
            f'<em>{esc(new_map[u][5:].replace("-", "/"))}</em></a>'
            for (n, u) in fresh_items)
        fresh_html = ('<div class="fresh"><span class="fresh-hd">近期新增</span>'
                      f'<div class="fresh-ls">{links}</div></div>')
    nav = "".join(
        f'<a href="#c{i}" title="{esc(c["name"])}">'
        f'{esc(CAT_SHORT.get(c["name"], c["name"]))}</a>'
        for i, c in enumerate(cats, 1)
    )
    blocks = []
    for i, c in enumerate(cats, 1):
        chips = "".join(_chip(n, u, f, new_set) for (n, u, f) in c["apps"])
        blocks.append(
            f'<section class="cat" id="c{i}" '
            f'data-cat="{esc(c["name"].lower())} {esc(c.get("en") or "")}">'
            f'<h2>{i}. {esc(c["name"])}<em>{len(c["apps"])} 项</em></h2>'
            f'<p class="basis">{esc(c["basis"])}</p>'
            f'<p class="note">{esc(c["note"])}</p>'
            f'{_src_line(c["name"])}'
            f'<div class="chips">{chips}</div></section>'
        )

    shell_rows = "".join(_shell_row(*s) for s in SHELLS)
    alias_rows = "".join(
        f'<tr><th>{esc(a)}</th><td>{esc(b)}</td><td>{esc(x)}</td></tr>'
        for a, b, x in ALIAS
    )
    same_rows = "".join(
        f'<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in DISAMB_SAME
    )
    brand_rows = "".join(
        f'<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in DISAMB_BRAND
    )
    conflict_rows = "".join(
        f'<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in CONFLICT
    )
    bd_items = "".join(
        f"<li><strong>{esc(t)}</strong>：{esc(x)}</li>" for t, x in BOUNDARY
    )
    # 提前 join，避免在 f-string 表达式里出现同种引号（兼容 Python 3.10）
    nav_html = nav
    blocks_html = "".join(blocks)

    body = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark" data-theme-mode="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">
<title>AI 应用全景目录 · DIY 专栏 · AI 每日晨报</title>
<meta name="description" content="AI 晨报 DIY 专栏全部 AI 应用的全景目录：13 类、{total_apps} 项，含 AI 编程工具、模型网关、Agent 平台、模型与视觉服务、自研应用与第三方提及；14 个聚合壳折叠、同源识别与原文矛盾一并写明。">
<link rel="canonical" href="https://xn--888-vw3e05fxyzc07e.cn:9006/web/ai-apps.html">
<meta property="og:type" content="article">
<meta property="og:title" content="AI 应用全景目录 · DIY 专栏">
<meta property="og:description" content="13 类、{total_apps} 项：从 AI 编程工具、模型网关到 61 个自研应用，含聚合壳折叠与同源识别。">
<style>{CSS}</style>
</head>
<body id="top">
<a class="skip" href="#content">跳到目录内容</a>
<div class="wrap">
  <div class="top"><a href="/web/">← 返回首页</a><a href="/web/#pane=server-diy">DIY 专栏</a><a href="/web/#pane=cats">分类浏览</a></div>
  <h1>AI 应用全景目录</h1>
  <p class="lede">DIY 专栏里出现的全部 AI 应用，按「核心功能 × 典型场景」归为 {len(cats)} 类。
  与首页「AI 应用」栏（9 类 61 个站内可直达应用）互补：本页是<b>全专栏视角</b>，
  额外收录散落在专栏文章区的 AI 编程工具、模型网关、Agent 平台、模型与视觉服务，
  以及仅被提及的第三方应用。</p>
  <div class="meta">
    <span><b>{len(cats)}</b> 个分类</span>
    <span><b>{total_apps}</b> 项应用</span>
    <span><b>{live}</b> 项站内可直达</span>
    <span><b>{len(SHELLS)}</b> 个聚合壳已折叠</span>
    <span><b>{len(fresh_items)}</b> 项近期新增</span>
  </div>
  <div class="find" id="find" hidden>
    <input id="q" type="search" inputmode="search" autocomplete="off"
           placeholder="搜索应用名或分类（如：网关 / 校准 / FORGE / wg）" aria-label="搜索应用">
    <label class="fnew" id="fnew"><input type="checkbox" id="qnew">只看新增</label>
    <span class="find-n" id="qn" aria-live="polite"></span>
  </div>
  <main id="content">
  <nav class="nav" aria-label="分类导航">{nav_html}</nav>
  {fresh_html}
  {blocks_html}
  <details class="cat">
    <summary>附表 A · 已折叠的聚合壳与成员对照（{len(SHELLS)} 个）</summary>
    <div class="dbody"><div class="tblwrap"><table>
    <thead><tr><th>聚合壳</th><th>成员</th><th>处理</th></tr></thead>
    <tbody>{shell_rows}</tbody></table></div></div>
  </details>
  <details class="cat">
    <summary>附表 B · 同源识别（中英双名 / 同名不同应用 / 同品牌不同产品）</summary>
    <div class="dbody">
      <h3 style="font-size:13.5px;margin:4px 0 6px">B-1 同一应用的中英双名 → 合并</h3>
      <div class="tblwrap"><table>
      <thead><tr><th>中文别名</th><th>实为</th><th>依据</th></tr></thead>
      <tbody>{alias_rows}</tbody></table></div>
      <h3 style="font-size:13.5px;margin:16px 0 6px">B-2 同名不同应用 → 不合并</h3>
      <div class="tblwrap"><table>
      <thead><tr><th>名称</th><th>指向</th></tr></thead>
      <tbody>{same_rows}</tbody></table></div>
      <h3 style="font-size:13.5px;margin:16px 0 6px">B-3 同品牌不同产品 → 按场景分列</h3>
      <div class="tblwrap"><table>
      <thead><tr><th>品牌</th><th>形态</th></tr></thead>
      <tbody>{brand_rows}</tbody></table></div>
    </div>
  </details>
  <details class="cat">
    <summary>附表 C · 原文自相矛盾（{len(CONFLICT)} 处，如实保留未擅改）</summary>
    <div class="dbody"><div class="tblwrap"><table>
    <thead><tr><th>条目</th><th>矛盾</th></tr></thead>
    <tbody>{conflict_rows}</tbody></table></div></div>
  </details>
  <details class="cat" open>
    <summary>归类边界与合并说明</summary>
    <div class="dbody"><ul class="bd">{bd_items}</ul></div>
  </details>
  <p class="foot">范围仅限 AI 晨报 DIY 专栏；应用名称照抄专栏原文，未出现的名称一律未补充。
  标「描述不足」者为原文仅出现名称或描述极简，标「存疑」者为原文未明确声明 AI 能力
  或自述非 AI。站内无可直达页面者以虚线标签展示，不做外链兜底。<br>
  AI 每日晨报 · DIY 专栏 · 本页由构建脚本自动生成 ·
  <a href="/web/data/ai-apps.json">JSON 数据</a></p>
  <a class="totop" href="#top">↑ 回到顶部</a>
  </main>
</div>
{FIND_JS}
</body>
</html>
"""
    # 生成即注入：产物上的注入层会被下一次构建覆盖（本站已踩多次），
    # 所以让生成器对自己的产出负责 —— 写完立刻 strip+inject，
    # 产物天生带 READ 层与主题层（与 topics_pages.py 同一策略）。
    try:
        import patch_subpages_theme as _pst
        body = _pst.inject(_pst.strip_layer(body))
    except Exception:                                       # noqa: BLE001
        pass
    return body
