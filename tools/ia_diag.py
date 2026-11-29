"""IA 诊断：主题聚类 vs 现有分类的错位程度（只读分析）

方法：用人工定义的主题关键词组匹配标题（比无分词器的 n-gram 更准，也便于解释），
统计两件事：
  1) 全站真实主题分布（一篇可命中多主题）
  2) 每个现有分类的「主题纯度」= 该分类内最大主题占比。纯度越低说明分类越混杂。
"""
import json, collections

rows = json.load(open("/tmp/all_items.json", encoding="utf-8"))

TOPICS = {
    "AI工具与办公": ["AI", "ChatGPT", "Claude", "Codex", "Gemini", "DeepSeek", "Kimi",
                 "提示词", "办公", "PPT", "文档", "周报", "知识库", "字幕", "述职",
                 "智能体", "Agent", "模型", "大模型", "Cursor", "Hermes", "9router"],
    "科技产业": ["芯片", "算力", "机器人", "量子", "核聚变", "数据中心", "半导体",
             "3D打印", "脑机", "自动驾驶", "Robotaxi", "制造", "工厂", "光刻",
             "存储", "token", "推理", "训练", "产业"],
    "数码选购": ["手机", "笔记本", "平板", "手表", "手环", "耳机", "相机", "显示器",
             "键盘", "鼠标", "买", "比价", "选购", "值不值", "价格", "国补", "以旧换新"],
    "装修家居": ["装修", "增项", "家电", "衣柜", "甲醛", "阳台", "橱柜", "水电",
             "整装", "报价", "地板", "窗帘", "收纳"],
    "出行旅游": ["旅游", "自驾", "机票", "酒店", "行程", "攻略", "景点", "高铁",
             "签证", "露营", "出行"],
    "金融理财": ["基金", "股票", "国债", "利率", "保险", "定投", "收益", "预算",
             "资产", "理财", "存款", "贷款", "房贷", "汇率"],
    "政务办事": ["证件", "公积金", "社保", "报销", "征信", "身份证", "签证办理",
             "落户", "税务", "年检", "执照"],
    "健康医疗": ["体检", "医保", "过敏", "睡眠", "就医", "药", "医院", "健身",
             "作息", "营养", "心理", "视力"],
    "职场成长": ["面试", "简历", "述职", "跳槽", "加班", "职场", "汇报", "裁员",
             "副业", "收入", "求职"],
    "教育学习": ["孩子", "教育", "学校", "单词", "学习", "考试", "考研", "英语",
             "阅读", "启蒙"],
    "法律权益": ["遗嘱", "合同", "维权", "律师", "纠纷", "赔偿", "诉讼", "消费者"],
    "生活实用": ["清单", "指南", "怎么", "如何", "攻略", "注意事项", "避坑", "省钱",
             "诈骗", "二手", "闲置", "礼物", "祝福"],
}

def topics_of(title):
    t = title or ""
    hit = []
    for name, kws in TOPICS.items():
        for k in kws:
            if k in t:
                hit.append(name)
                break
    return hit

# 1) 全站主题分布
topic_cnt = collections.Counter()
multi = 0
for r in rows:
    ts = topics_of(r["t"])
    if len(ts) > 1:
        multi += 1
    for t in ts:
        topic_cnt[t] += 1
    r["_topics"] = ts

print("总条数:", len(rows), " 命中多主题:", multi, "(%.1f%%)" % (multi / len(rows) * 100))
print("\n=== 真实主题分布（一篇可命中多主题）===")
for k, v in topic_cnt.most_common():
    print("  %-12s %4d  (%.1f%%)" % (k, v, v / len(rows) * 100))

# 2) 每个现有分类的主题纯度
print("\n=== 现有分类的「主题纯度」（最大主题占比，越低越混杂）===")
by_cat = collections.defaultdict(list)
for r in rows:
    by_cat[(r["c"], r["s"])].append(r)

report = []
for (c, s), rs in by_cat.items():
    cnt = collections.Counter()
    for r in rs:
        for t in r["_topics"]:
            cnt[t] += 1
    if not cnt:
        purity, top = 0.0, "（无主题命中）"
    else:
        top, n = cnt.most_common(1)[0]
        purity = n / len(rs)
    report.append((len(rs), "%s/%s" % (c, s or "-"), purity, top, dict(cnt.most_common(4))))

report.sort(reverse=True)
for size, name, purity, top, dist in report:
    print("  %-26s n=%-4d 纯度=%4.0f%%  主主题=%-10s 分布=%s" % (
        name, size, purity * 100, top, list(dist.items())[:3]))

# 3) 无主题命中（说明标题信息不足或主题表未覆盖）
print("\n=== 未命中任何主题的条目（前 10）===")
none = [r for r in rows if not r["_topics"]]
print("  共", len(none), "条")
for r in none[:10]:
    print("   ", (r["t"] or "")[:56])
