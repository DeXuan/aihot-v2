#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_rank_preview.py — 生成推荐榜预览页（供 tests/rank_audit.js 用）

为什么要单独脚本而不是让审计脚本自己造：
  审计脚本是 Node 的，要它跑 Python 得靠 child_process + 解释器路径，
  在 Windows/沙箱环境里容易踩PATH 问题。拆开后：
    · Python 侧单测直接 import renderers / rank_* 验证渲染
    · Node 侧只管浏览器行为
  职责清晰，且预览页可以手工打开肉眼检查。

用法：
    python tools/make_rank_preview.py                 # 写 _rank_preview.html
    python tools/make_rank_preview.py --out /tmp/x.html
"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)

import rank_builder as B                                # noqa: E402
import rank_engine as E                                 # noqa: E402
import renderers as R                                   # noqa: E402

NOW = datetime.datetime.now()


def fake_items(n=30):
    """造候选集。刻意混入：零 PV（测冷启动）、featured（测编辑榜）、
    不同 human_quality（测质量分）、跨多天（测时效）。"""
    out = []
    for i in range(n):
        out.append({
            "url_hash": "%064x" % i,
            "url": "https://example.com/%d.html" % i,
            "title": "文章标题内容示例 %d —— 摘要与正文占位" % i,
            "summary": "这是摘要内容，用于测试信息密度计算。" * 6,
            "day": (NOW.date() - datetime.timedelta(days=i % 8)).isoformat(),
            "source": "AI HOT",
            "cat": "news",
            "published_at": None,
            "pv": (50 - i) if i % 4 else 0,
            "click": i % 7,
            "bookmark": i % 3,
            "featured": (i % 9 == 0),
            "human_quality": (i % 6) if i % 5 == 0 else None,
        })
    return out


def fake_cards(n=12):
    return [{"url": "https://example.com/%d.html" % i,
             "title": "占位标题 %d" % i,
             "summary": "占位摘要内容",
             "source": "AI HOT", "chip": "测试",
             "day": NOW.date().isoformat()} for i in range(n)]


def build(pv_available=True):
    cfg = os.path.join(ROOT, "web", "rank_config.json")
    items = fake_items()
    boards = B.load_board_config(cfg)
    window_start = (NOW.date() - datetime.timedelta(days=7)).isoformat()
    payloads, meta = {}, []
    for b in boards:
        bb = dict(b)
        bb["window_start"] = window_start
        ranked, level, detail = B.compute_board(
            bb, [dict(x) for x in items], pv_available, NOW)
        payloads[b["key"]] = E.board_payload(b, ranked, level)
        meta.append({"key": b["key"], "title": b["title"]})
    return payloads, meta


def fake_sites():
    """签到站点（占位）。

    ⚠️ 必须非空：tests/test_themes.js 的 T10b/T10c断言「切风格后签到按钮
    仍渲染 / 仍跳转」，sites 为空时这两项必然失败 —— 那是预览页的构造缺陷，
    会被误当成「改了 aihot-v2.js 导致签到坏掉」的假回归。
    """
    return [
        {"id": "s1", "name": "示例站点 A", "initial": "A",
         "url": "https://example.com/a", "reward": "每日签到得积分",
         "daily": 10, "unit": "分", "deadline": "长期活动",
         "auto": False, "note": "预览页占位数据"},
        {"id": "s2", "name": "示例站点 B", "initial": "B",
         "url": "https://example.com/b", "reward": "连续签到递增",
         "daily": 20, "unit": "分", "deadline": "长期活动",
         "auto": False, "note": "预览页占位数据"},
        {"id": "s3", "name": "示例站点 C", "initial": "C",
         "url": "https://example.com/c", "reward": "每日可领",
         "daily": 5, "unit": "分", "deadline": "长期活动",
         "auto": False, "note": "预览页占位数据"},
        {"id": "s4", "name": "示例站点 D", "initial": "D",
         "url": "https://example.com/d", "reward": "签到有奖",
         "daily": 8, "unit": "分", "deadline": "长期活动",
         "auto": False, "note": "预览页占位数据"},
    ]


def render_ctx(payloads, meta):
    cards = fake_cards()
    return {
        "cat_groups": {"news": [("daily", cards)]},
        "cat_extra": {},
        "archive_items": cards,
        "date_cn": "%d年%d月%d日" % (NOW.year, NOW.month, NOW.day),
        "built_at": NOW.strftime("%m-%d %H:%M"),
        "build_ver": NOW.strftime("%Y%m%d%H%M"),
        "timeline_html": '<p class="v2-empty">预览页占位</p>',
        "archive_html": '<div class="v2-grid">%s</div>'
                        % "".join(R.render_card(c) for c in cards),
        "archive_intro_html": "",
        "blocks": {},
        "diy_html": '<p class="v2-empty">预览页占位</p>',
        "sites": fake_sites(),
        "links": [],
        "rank_payloads": payloads,
        "rank_boards_meta": meta,
    }


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="生成推荐榜预览页")
    ap.add_argument("--out", default=os.path.join(ROOT, "_rank_preview.html"))
    ap.add_argument("--no-pv", action="store_true",
                    help="模拟无 PV 数据（L2 降级），验证降级提示是否出现")
    args = ap.parse_args(argv)

    payloads, meta = build(pv_available=not args.no_pv)
    html = R.render_page(render_ctx(payloads, meta))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)

    items = sum(len((p or {}).get("items") or []) for p in payloads.values())
    notes = [(k, (v or {}).get("note") or "-") for k, v in payloads.items()]
    print("写出 %s（%d B）" % (args.out, len(html)))
    print("  榜单 %d 个 / 条目 %d 条" % (len(payloads), items))
    for k, n in notes:
        print("  %-14s note=%s" % (k, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())