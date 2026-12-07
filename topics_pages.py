#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""topics_pages.py — 专题聚合页生成器（IA 轴 1 的落地）

背景：站点此前没有专题聚合机制 —— 9 篇融合长文带的 chip 只是卡片角标，点不进去。
专题与「归档」的本质差异：**归档按时间倒序，专题按阅读顺序**（先总览、再分类深入、
最后避坑/案例）。所以每页由三块组成：
  1) 导语：这组内容解决什么问题
  2) 主线：人工指定的阅读顺序（不是时间序）
  3) 全量清单：按收录规则自动聚合，时间倒序

专题定义人工维护（保证「一句话说得清议题」），成员由规则自动收录
（topics / tags / 标题关键词三者命中任一即收录），避免每天手工加文章。

用法：
    python3 topics_pages.py            # 生成到 /var/www/aihot-v2/
    python3 topics_pages.py --dry-run  # 只打印收录数量，不写文件
"""
import argparse, datetime, html as _html, os, sys

sys.path.insert(0, "/opt/aihot-v2")
try:
    import topics as _topics
except Exception:  # noqa: BLE001
    _topics = None

from index_items import load_items as _idx_load

# 生成即注入：产物上的手工修复/注入会被下一次生成覆盖（本项目已踩三次），
# 所以让生成器对自己的产出负责 —— 写完立刻 strip+inject，产物天生带 READ 层与主题层。
try:
    import patch_subpages_theme as _pst
except Exception:  # noqa: BLE001
    _pst = None

WEB_ROOT = "/var/www/aihot-v2"

# ── 专题定义（人工维护）──────────────────────────────────────────────
# match 规则：topics / tags / kw 任一命中即收录（OR），max 用于上限保护。
PAGES = [
    {
        "key": "d11",
        "title": "双11 决策",
        "subtitle": "从领国补到开价保，六步把钱花明白",
        "intro": "双11 最大的成本不是花钱，是决策成本——同一台机器四个平台四个价，"
                 "同一叠券不知道能不能叠加。这个专题按「先定品类 → 再比价 → 再定顺序 "
                 "→ 最后开价保」的顺序组织，不写死价格（大促价按小时变，写死即过期）。",
        # #489 双11 已于 2026-11-11 24:00 收官，首页仍在导流，须显式告知
        "note": "2026 双11 已于 11 月 11 日 24:00 收官，本文按归档保留。"
                "文中「今晚开抢」「今天下单」等时点表述均已过期，"
                "但比价方法、叠加顺序、国补规则三类内容不受时间影响，下次大促仍可用。",
        "thread": [
            ("mp-20261014-d11-complete-guide.html", "总览：六步决策法（先读这篇）"),
            ("mp-20261014-d11-rules-v2.html", "玩法与叠加：今年变了，值得记的是叠加顺序"),
            ("mp-20261015-gb-double11-critical.html", "国补省钱公式：数码卡 3333、家电卡 10000 的断崖"),
            ("mp-20261015-tradein-subsidy-2026.html", "国补规则：6 类家电 + 4 类数码该领多少"),
            ("mp-20261013-d11-crosscheck.html", "比价：同一个 iPhone 四平台四种价，必须交叉校验"),
        ],
        "match": {"topics": [], "tags": ["双11", "国补", "以旧换新"],
                  "kw": ["双11", "11.11", "国补", "以旧换新", "价保", "大促", "购物节"]},
    },
    {
        "key": "ai-office",
        "title": "AI 办公提效",
        "subtitle": "哪些工具真省时间，哪些只是看着热闹",
        "intro": "把 AI 用进日常工作，最怕的是「学会了一堆工具，活没少多少」。"
                 "这组内容只留能算清时间账的部分：写、读、算、汇报四类场景，"
                 "每类给到具体工具和具体步骤。",
        "thread": [
            ("mp-20261014-ai-office-guide.html", "总览：八件事里哪几件真省时间"),
            ("mp-20261014-workplace-guide.html", "职场场景：周报、述职、汇报"),
            ("mp-20261014-digital-hygiene-guide.html", "信息管理：知识库与收藏夹"),
        ],
        # 不收 topics=["ai-tools"]：那是 626 篇的整个 AI 主题，专题要聚焦
        # 「把 AI 用进日常工作」这个具体场景，只靠办公场景词收窄。
        "match": {"topics": [],
                  "tags": [],
                  "kw": ["办公", "PPT", "文档", "周报", "述职", "会议纪要", "表格",
                         "字幕", "知识库", "提示词", "工作流", "写作", "文案",
                         "效率", "自动化", "打工人", "汇报"]},
    },
    {
        "key": "family-care",
        "title": "家庭照护与生活",
        "subtitle": "老人、家务、健康、数字环境，一年盘一次",
        "intro": "家庭里真正耗神的不是大事，是那些「看不见但一直在」的事：老人的照护与"
                 "体检、家里的资产与合同、季节切换时的健康日程、以及数字环境里堆积的"
                 "账号与应用。这个专题把它们放在一起，按一年一次的节奏来盘。",
        "thread": [
            ("mp-20261014-eldercare-guide.html", "老人照护：一年必须盘的五件事"),
            ("mp-20261014-home-inventory-guide.html", "家庭整理：看不见的资产清单"),
            ("mp-20261014-health-rhythm-guide.html", "健康日程：换季时怎么排"),
            ("mp-20261014-digital-hygiene-guide.html", "数字环境：账号、应用、收藏夹"),
        ],
        "match": {"topics": ["home-living"],
                  "tags": ["体检"],
                  "kw": ["养老", "照护", "老人", "月子", "产假", "监护", "独居",
                         "遗嘱", "家庭", "家务", "收纳"]},
    },
    {
        "key": "digital-buy",
        "title": "数码选购",
        "subtitle": "买之前和卖之前，都要先定用途再定预算",
        "intro": "数码产品的坑不在参数，在「买回来才发现不符合用途」。这个专题按品类"
                 "组织：每篇都从用途出发倒推配置，同时给到二手出手的时机与价格区间。",
        "thread": [
            ("mp-20261014-digital-shopping-guide.html", "总览：先定用途再定预算"),
            ("mp-20261018-ai-xianyu-2000-report.html", "2000 元档行情：482 款真实数据"),
            ("mp-20261018-ai-xianyu-hot-gadgets-report.html", "热卖小玩意：300 款真实数据"),
        ],
        "match": {"topics": ["digital-buy"], "tags": ["手机", "iphone", "电脑", "闲鱼"],
                  "kw": ["手机", "笔记本", "平板", "手表", "耳机", "显示器", "键盘",
                         "鼠标", "固态", "显卡", "报价值不值"]},
    },
    {
        "key": "phone-cluster",
        "title": "手机集群与 DIY",
        "subtitle": "四台旧手机，一个能跑的服务集群",
        "intro": "旧手机不是电子垃圾。这组报告从跑分开始，把四台不同年份的机器改造成"
                 "可用的计算节点，再谈到调度与资源盘点的完整方案——每一步都有实测数据。",
        "thread": [
            ("server-diy/phone-cluster-report.html", "总览：CoreMark 基准与二次利用方案"),
            ("server-diy/coremark-bench-report.html", "跑分：盒子 vs Turbo vs EPYC vs hw-pc"),
            ("server-diy/nodes-comparison-report.html", "节点对比：系统与 DIY 可行性"),
            ("server-diy/fleet-hpc-report.html", "调度：异构舰队资源清单"),
        ],
        "match": {"topics": [], "tags": [],
                  "kw": ["集群", "Termux", "CoreMark", "手机改造", "旧手机", "Armbian",
                         "电视盒子", "节点", "调度", "服务器"]},
    },
    {
        "key": "fund-asset",
        "title": "基金与家庭资产",
        "subtitle": "定投、限购、再平衡，把家庭的账算清楚",
        "intro": "家庭资产的难点不是选品，是纪律：什么时候买、买多少、限购了怎么办、"
                 "多久再平衡一次。这组内容围绕 QDII 限购约束下的定投策略与月度盘点展开。",
        "thread": [
            ("fund-report-20260922.html", "月度复盘：持仓与再平衡"),
            ("fed-hike-analysis-20260917.html", "宏观：利率路径对资产的影响"),
        ],
        "match": {"topics": ["finance"], "tags": ["基金", "股票"],
                  "kw": ["基金", "定投", "QDII", "持仓", "再平衡", "资产", "国债",
                         "利率", "保险", "理财"]},
    },
]


def load_items():
    # 索引已压缩（items->i，字段 u/t/...），经共享消费端展开回全名（e6c0084 遗漏修复）
    return _idx_load()


def rec_match(item, m):
    """专题收录判定：topics / tags / 标题关键词任一命中即收录。"""
    tp = set(item.get("topics") or [])
    tg = set(item.get("tags") or [])
    title = item.get("title") or ""
    if m.get("topics") and tp & set(m["topics"]):
        return True
    if m.get("tags") and tg & set(m["tags"]):
        return True
    for k in (m.get("kw") or []):
        if k in title:
            return True
    return False


def esc(s):
    return _html.escape(str(s or ""), quote=True)


def norm_url(u):
    """把索引里的 url 归一成「相对站点根的裸路径」，供比对与去重。

    search-index.json 的前缀并不统一：根目录页是裸文件名（mp-xxx.html），
    server-diy 子目录页是 /web/server-diy/xxx.html（build_search_index.py
    为了避免绝对路径 404 而显式加的前缀）。两边直接字符串比较永远不相等，
    后果是主线标题回退成文件名、去重集合失配导致文章重复出现。
    """
    u = (u or "").strip()
    if u.startswith("/web/"):
        u = u[len("/web/"):]
    return u.lstrip("/")


CSS = """
:root{color-scheme:dark light}
*{box-sizing:border-box}
body{margin:0;background:var(--bg,#101418);color:var(--text,#e8ecf1);
  font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;padding:0 0 64px}
.wrap{max-width:760px;margin:0 auto;padding:0 20px}
.top{display:flex;align-items:center;gap:12px;padding:18px 0 10px}
.top a{color:var(--text2,#98a3b1);text-decoration:none;font-size:14px}
.top a:hover{color:var(--accent,#4f8cff)}
h1{font-size:26px;line-height:1.3;margin:8px 0 6px;font-weight:700}
.sub{color:var(--text2,#98a3b1);font-size:15px;margin:0 0 20px}
.intro{background:var(--card,#171c22);border:1px solid var(--border,rgba(255,255,255,.09));
  border-radius:12px;padding:16px 18px;margin:0 0 26px;font-size:14.5px;color:var(--text2,#a8b3c0)}
.intro p{margin:0}
.note{background:color-mix(in srgb,var(--accent,#4f8cff) 10%,transparent);
  border:1px solid color-mix(in srgb,var(--accent,#4f8cff) 28%,transparent);
  border-radius:12px;padding:13px 16px;margin:0 0 20px;font-size:13.5px;
  line-height:1.65;color:var(--text2,#a8b3c0)}
.note strong{color:var(--text,#e8ecf1);font-weight:700}
.note::before{content:"归档提示 · ";font-weight:700;color:var(--accent,#4f8cff)}
h2{font-size:17px;margin:28px 0 12px;font-weight:700;display:flex;align-items:center;gap:8px}
h2 span{font-size:12px;font-weight:500;color:var(--text3,#7d8899)}
.thread{list-style:none;padding:0;margin:0;counter-reset:s}
.thread li{counter-increment:s;position:relative;padding:12px 0 12px 40px;
  border-bottom:1px solid var(--border,rgba(255,255,255,.07))}
.thread li::before{content:counter(s);position:absolute;left:0;top:12px;width:24px;height:24px;
  border-radius:50%;background:color-mix(in srgb,var(--accent,#4f8cff) 18%,transparent);
  color:var(--accent,#4f8cff);font-size:12px;font-weight:700;display:flex;
  align-items:center;justify-content:center}
.thread a{color:var(--text,#e8ecf1);text-decoration:none;font-weight:500;font-size:15px}
.thread a:hover{color:var(--accent,#4f8cff)}
.thread .role{display:block;color:var(--text3,#7d8899);font-size:12.5px;margin-top:2px}
.list{list-style:none;padding:0;margin:0}
.list li{padding:10px 0;border-bottom:1px solid var(--border,rgba(255,255,255,.06));
  display:flex;gap:10px;align-items:baseline}
.list a{color:var(--text,#e8ecf1);text-decoration:none;font-size:14.5px;flex:1;min-width:0}
.list a:hover{color:var(--accent,#4f8cff)}
.list time{color:var(--text3,#7d8899);font-size:12px;flex-shrink:0}
.list .src{color:var(--text3,#7d8899);font-size:12px;flex-shrink:0;
  border:1px solid var(--border,rgba(255,255,255,.12));border-radius:999px;padding:1px 7px}
.empty{color:var(--text3,#7d8899);font-size:14px;padding:14px 0}
@media (max-width:600px){h1{font-size:22px}.wrap{padding:0 16px}
  .list li{flex-wrap:wrap}.list .src{order:3}}
"""


def build_page(spec, items):
    recs = [i for i in items if rec_match(i, spec["match"])]
    recs.sort(key=lambda x: (x.get("day") or "", x.get("title") or ""), reverse=True)
    # 主线里的 url 从全量清单里剔除（避免同一篇出现两次）
    thread_urls = set()
    thread_html = ""
    for idx, (url, role) in enumerate(spec["thread"], 1):
        full = "/web/" + url
        # 主线是人工维护的，容易出现「推测的文件名其实不存在」→ 死链。
        # 生成期就跳过并告警，比上线后被 QA 抓到再回滚便宜得多。
        if not os.path.exists(os.path.join(WEB_ROOT, url)):
            sys.stderr.write("WARN 专题 %s 主线缺失，已跳过: %s\n" % (spec["key"], url))
            continue
        # 用归一化路径比对：索引里根目录页是裸名、server-diy 页带 /web/ 前缀，
        # 不归一就永远匹配不上（标题回退成文件名、去重失配）。
        thread_urls.add(norm_url(url))
        t = next((i.get("title") for i in items
                  if norm_url(i.get("url")) == norm_url(url)), None)
        if not t:
            t = url
        thread_html += ('<li><a href="%s">%s</a><span class="role">%s</span></li>'
                        % (full, esc(t), esc(role)))
    if not thread_html:
        thread_html = '<li><span class="role">（待补充主线）</span></li>'

    rows = ""
    rest = [r for r in recs if norm_url(r.get("url")) not in thread_urls]
    for r in rest[:80]:
        rows += ('<li><a href="%s">%s</a><span class="src">%s</span><time>%s</time></li>'
                 % (esc("/web/" + (r.get("url") or "")), esc(r.get("title")),
                    esc(r.get("source") or ""),
                    esc(r.get("day") or "")))
    if not rows:
        rows = '<li><span class="empty">暂无更多内容</span></li>'

    today = datetime.date.today().isoformat()
    _note = spec.get("note")
    note_html = ('  <div class="note">%s</div>\n' % esc(_note)) if _note else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark" data-theme-mode="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">
<title>{esc(spec['title'])} · 专题 · AI 每日晨报</title>
<meta name="description" content="{esc(spec['subtitle'])}">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <div class="top"><a href="/web/">← 返回首页</a><a href="/web/#pane=cats">分类浏览</a><a href="/web/#pane=archive">全量归档</a></div>
  <h1>{esc(spec['title'])}</h1>
  <p class="sub">{esc(spec['subtitle'])}</p>
  {note_html}  <div class="intro"><p>{esc(spec['intro'])}</p></div>
  <h2>主线阅读 <span>按顺序读，不是按时间读</span></h2>
  <ol class="thread">{thread_html}</ol>
  <h2>全部内容 <span>{len(recs)} 篇 · 时间倒序</span></h2>
  <ul class="list">{rows}</ul>
</div>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=WEB_ROOT)
    args = ap.parse_args()
    items = load_items()
    print("索引条目:", len(items))
    for spec in PAGES:
        recs = [i for i in items if rec_match(i, spec["match"])]
        out = os.path.join(args.out, "topic-%s.html" % spec["key"])
        print("  %-14s %-16s 收录 %3d 篇 -> %s" % (spec["key"], spec["title"], len(recs), out))
        if not args.dry_run:
            body = build_page(spec, items)
            if _pst is not None:
                try:
                    body = _pst.inject(_pst.strip_layer(body))
                except Exception as exc:                        # noqa: BLE001
                    sys.stderr.write("WARN 专题页注入失败 %s: %s\n" % (spec["key"], exc))
            with open(out, "w", encoding="utf-8") as f:
                f.write(body)
    if not args.dry_run:
        print("已生成", len(PAGES), "个专题页")
    return 0


if __name__ == "__main__":
    sys.exit(main())
