#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成《专题分类方案》与《完整归属清单》两份文档"""
import collections, datetime, json, sys
sys.path.insert(0, "/opt/aihot-v2")
import topic_classify as tc

TODAY = datetime.date.today().isoformat()
rows = json.load(open("/tmp/topic_classify.json", encoding="utf-8"))
N = len(rows)
cnt = collections.Counter(r["section"] for r in rows)
by = collections.defaultdict(list)
for r in rows:
    by[r["section"]].append(r)

# ══════════ 文档 1：专题分类方案 ══════════
L = []
A = L.append
A("# AI 晨报站 · 全站文章专题分类方案\n")
A(f"- 生成日期：{TODAY}")
A("- 数据范围：站内 **1192 篇文章**（已排除专题聚合页、工具页、看板等非文章页）")
A("- 分类方式：**单值主专题**，每篇有且仅有一个归属")
A("- 归属理由：每篇均记录命中的关键词与应用的判定规则，可逐条复核\n")
A("---\n")

A("## 一、分类原则\n")
A("### 1.1 按「解决什么问题」归类，不按「用了什么手段」\n")
A("站内 **52.7% 的标题含 AI 相关词**。如果按「含 AI 就归 AI 专题」来分，AI 类会吞掉大部分内容")
A("（实测按多值标签统计时 AI 类达 626/1188）。\n")
A("所以本方案的核心是：**场景优先于手段**。\n")
A("| 标题 | 含 AI？ | 归属 | 为什么 |\n|---|---|---|---|")
A("| AI 帮我算基金定投的再平衡 | 是 | 家庭财务 | 读者要解决的是理财问题 |\n")
A("| 辅导作业用 AI 的第一步是禁掉答案 | 是 | 教育与学习 | 场景是育儿辅导 |")
A("| 用 AI 练口语学外语 | 是 | 教育与学习 | 场景是语言学习 |")
A("| 汇报被领导打断三次后：我用 AI 重排结构 | 是 | 职场与副业 | 场景是职场汇报 |")
A("| 语音转写的错不在模型 | 是 | AI 工具与办公 | 无具体场景，讨论的是模型本身 |\n")
A("### 1.2 单值归属，零重叠\n")
A("此前 `topics[]` 是多值标签（33.3% 的文章跨 2 个以上主题），适合搜索筛选；")
A("本方案用于归档与导航，每篇只落一个专题，**重叠率为 0**。")
A("边界模糊的情况由固定优先级裁决（见第三节），并在清单里写明理由。\n")
A("### 1.3 宁可有一个明确的「杂项」\n")
A("未命中任何关键词的内容统一进「综合与观点」，不硬塞进其他专题——")
A("稀释某个专题的语义纯度，比多一个明确的杂项更有害。当前兜底占比 6.5%（阈值 10%）。\n")
A("---\n")

A("## 二、专题定义（12 个）\n")
for i, (key, name, pos, basis, kws, edge) in enumerate(tc.SECTIONS, 1):
    n = cnt.get(key, 0)
    A(f"### {i}. {name}　`{key}`　{n} 篇（{n/N*100:.1f}%）\n")
    A(f"- **定位**：{pos}")
    A(f"- **归属依据**：{basis}")
    A(f"- **边界**：{edge}")
    if kws:
        shown = "、".join(kws[:26])
        more = f" 等 {len(kws)} 个" if len(kws) > 26 else ""
        A(f"- **关键词**（{len(kws)} 个）：{shown}{more}")
    else:
        A("- **关键词**：无（兜底专题）")
    ex = by.get(key, [])[:3]
    if ex:
        A("- **典型篇目**：")
        for r in ex:
            A(f"  - {r['title'][:52]}")
    A("")

# 判定顺序
A("---\n")
A("## 三、判定规则与优先级\n")
A("当一篇内容可能命中多个专题时，**按下列顺序取第一个命中的专题**（越靠前优先级越高）。")
A("顺序的设计逻辑：**具体生活场景 → 通用技术领域 → 工具手段 → 兜底**。\n")
A("| 顺序 | 专题 | 为什么排在这里 |\n|---|---|---|")
_order_note = {
    "finance": "金融标的非常明确，命中即确定",
    "health": "医疗与照护是强场景，且常与 AI/生活词共现",
    "gov": "办事与维权场景明确，优先级高于泛化的生活类",
    "education": "教育阶段明确，且优先于「用 AI 学习」的工具类归属",
    "career": "职场场景明确，优先于 AI 提效",
    "home": "居住家务场景明确",
    "travel": "旅游与交通场景明确",
    "digital": "数码产品的选购决策",
    "tech": "硬科技产业（排在数码之后：产品购买优先于产业分析）",
    "ai-tools": "AI 作为手段，无具体场景时才归此",
    "life": "通用生活方法，不含特定领域",
    "misc": "兜底",
}
for i, (key, name, *_r) in enumerate(tc.SECTIONS, 1):
    A(f"| {i} | **{name}** | {_order_note.get(key, '')} |")
A("")
A("### 匹配方式：标题优先，摘要兜底\n")
A("先用标题匹配；标题未命中再用摘要匹配。")
A("**不能把标题与摘要拼在一起匹配**——实测《大数据与隐私：AI 时代你的数据到底归谁》")
A("被摘要里的「耳机」一词误判进了数码选购。\n")
A("**短词保护**：`AI` 这类 2 字母词要求前后不是英文字母，避免把 `AIR`、`MAIL`、`HAIR` 误判。\n")
A("---\n")

A("## 四、分布统计\n")
A("| 专题 | 篇数 | 占比 |\n|---|---|---|")
for key, name, *_r in tc.SECTIONS:
    n = cnt.get(key, 0)
    A(f"| {name} | {n} | {n/N*100:.1f}% |")
A(f"| **合计** | **{N}** | 100% |\n")
A("---\n")

A("## 五、与现有分类体系的关系\n")
A("现有 `primary_cat`（资讯中心 / 研究专题 / 工具产品 / 观点洞察 等）是**按内容性质**划分的，")
A("其中「观点洞察 / 公众号长文」296 篇是按**来源**归类的（主题纯度仅 29%）。\n")
A("本方案按**主题**重新划分，两者是正交维度，可并存：\n")
A("| 旧分类 | 篇数 | 本方案下主要流向 |\n|---|---|---|")
_old = collections.Counter(r["old_cat"] for r in rows)
for oc, n in _old.most_common(10):
    flows = collections.Counter(r["section"] for r in rows if r["old_cat"] == oc)
    top = "、".join(f"{tc.SECTION_NAME[k]}({v})" for k, v in flows.most_common(3))
    A(f"| {oc} | {n} | {top} |")
A("")
A("> 读法：旧分类里最大的「insight/wechat（公众号长文）」被拆散到了多个主题专题——")
A("> 这正是本次重分类要解决的问题：来源不是主题。\n")
A("---\n")

A("## 六、已知局限与维护建议\n")
A("1. **关键词匹配有误差**：规则透明、可复核，但无法理解语义反讽或隐含主题。"
  "当前抽样误差主要在「某场景提及某物」与「专讲某物」的区分上（如「用 AI 练口语…手机里」）。")
A("2. **兜底专题 78 篇（6.5%）**：控制在 10% 阈值内；若后续超过，说明关键词表需要补充，"
  "而不是把这些内容摊到其他专题。")
A("3. **新增内容**：`topics.py` 与本模块共用关键词表，新增热点（如新平台、新政策）时应同步补词。")
A("4. **可复核性**：完整清单记录了每篇的命中词与规则，发现误归时改词表重跑即可，"
  "不需要人工逐篇调整。\n")
A("---\n")
A(f"*生成方式：`topic_classify.py` 对 {N} 篇文章全量跑规则，无抽样。*\n")

open("/opt/aihot-v2/docs/专题分类方案-20261019.md", "w", encoding="utf-8").write("\n".join(L))
print("方案文档已生成")

# ══════════ 文档 2：完整归属清单 ══════════
M = []
B = M.append
B("# AI 晨报站 · 全站文章专题归属清单\n")
B(f"- 生成日期：{TODAY}　·　共 **{N} 篇**")
B("- 每篇列出：标题、发布日期、归属专题、归类理由（命中的词与规则）")
B("- 专题内按发布日期倒序排列\n")
B("| 专题 | 篇数 | 占比 |\n|---|---|---|")
for key, name, *_r in tc.SECTIONS:
    n = cnt.get(key, 0)
    B(f"| {name} | {n} | {n/N*100:.1f}% |")
B("")
B("---\n")

for key, name, *_r in tc.SECTIONS:
    rs = sorted(by.get(key, []), key=lambda x: (x.get("day") or "", x.get("title") or ""), reverse=True)
    B(f"## {name}　（{len(rs)} 篇）\n")
    B("| # | 标题 | 日期 | 归类理由 |\n|---|---|---|---|")
    for i, r in enumerate(rs, 1):
        t = (r["title"] or "").replace("|", "／").replace("\n", " ").strip()
        if len(t) > 60:
            t = t[:58] + "…"
        B(f"| {i} | {t} | {r['day'] or '-'} | {r['rule']} |")
    B("")
open("/opt/aihot-v2/docs/专题归属清单-20261019.md", "w", encoding="utf-8").write("\n".join(M))
print("清单文档已生成")
