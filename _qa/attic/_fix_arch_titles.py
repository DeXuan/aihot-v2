# -*- coding: utf-8 -*-
"""更新 assets.py 归档标题表中 6 篇已改写标题的旧条目。"""
import io, re, sys

p = "build_v2/assets.py"
s = io.open(p, encoding="utf-8").read()

# 新标题（取自标题改写计划，2026-10-16）
plan = {
 "mp-20261007-ai-wardrobe-season.html": "换季衣柜整理：胶囊衣橱 33 件目标与 AI 分类的边界",
 "mp-20261008-ai-kphone-compare.html": "2026 年 10 月千元机横评：按使用场景选机的三步方法",
 "mp-20261009-ai-chongyang-plan.html": "重阳节陪父母清单：礼物、体检与陪诊的提前规划",
 "mp-20261009-ai-subtitle.html": "口播视频字幕：AI 识别与人工校对的分工",
 "mp-20261009-ai-wechat-collection.html": "微信「收藏」清单清理：3000 条留下 300 条的筛选流程",
 "mp-20261009-ai-weekly-report.html": "周报写法的核心是整理不是写作：三件事原则与素材记录",
}

targets = list(plan.keys())

n = 0
for f in targets:
    new_t = plan[f]
    key = "/web/" + f
    pat = re.compile(r'("%s":\s*")((?:[^"\\]|\\.)*)(")' % re.escape(key))
    m = pat.search(s)
    if not m:
        print("MISS", f); continue
    if m.group(2) == new_t:
        print("same", f); continue
    s = s[:m.start(2)] + new_t + s[m.end(2):]
    n += 1
    print("ok", f, "->", new_t[:30])

if n:
    io.open(p, "w", encoding="utf-8").write(s)
    print("WROTE %d 处" % n)
else:
    print("无改动，未写盘")
