#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""section_pages.py — 主题分类归档页生成器

与 topics_pages.py 的区别（两个正交维度，命名刻意分开）
----------------------------------------------
| 维度 | 页面 | 组织方式 | 数量 |
|------|------|---------|------|
| 议题专题 | `topic-*.html` | 人工定义议题 + 主线阅读顺序 | 6 |
| 主题归档 | `section-*.html` | 全量文章按主题单值归类 | 12 |

前者回答「这一组内容解决什么问题」（有导读、有顺序）；
后者回答「这个主题下有哪些内容」（全量、无遗漏、按时间倒序）。

分类规则来自 topic_classify.py（单值、互斥、可复核），本模块只负责渲染。
生成后立刻 strip+inject —— 产物上的注入层会被下一次生成覆盖（本项目已踩三次）。
"""
import argparse, datetime, html as _html, os, shutil, sys

sys.path.insert(0, "/opt/aihot-v2")
import topic_classify as tc
from index_items import load_items as _idx_load

try:
    import patch_subpages_theme as _pst
except Exception:  # noqa: BLE001
    _pst = None

WEB_ROOT = "/var/www/aihot-v2"

# 非文章页不参与归档
_SKIP_PREFIX = ("topic-", "section-", "ai-apps", "token-dashboard", "starry-music",
                "melon-game", "mole-game", "hodl-or-fold", "goofish_probe", "index",
                "404", "bookmarks")


# ── 专题链接（2026-10-20 4.2：弱入口 topic-* 页在每个 section 归档页加「相关专题」入口）──
TOPIC_LINKS = {
    # topic-phone-cluster 命中「手机」→ digital；topic-d11 命中「国补」→ digital
    "digital": [("topic-phone-cluster.html", "手机集群 DIY \u00b7 旧手机二次利用"),
               ("topic-digital-buy.html", "数码选购 \u00b7 2026 年度推荐"),
               ("topic-d11.html", "双十一攻略 \u00b7 购物决策专题")],
    "ai-tools": [("topic-ai-office.html", "AI 办公 \u00b7 工具实操合集")],
    "health": [("topic-family-care.html", "家庭照护 \u00b7 健康与养老")],
    "finance": [("topic-fund-asset.html", "基金与资产配置 \u00b7 理财决策")],
    "tech": [], "misc": [], "gov": [], "education": [],
    "career": [], "home": [], "travel": [], "life": [],
}


def esc(s):
    return _html.escape(str(s or ""), quote=True)


CSS = """
:root{color-scheme:dark light}
*{box-sizing:border-box}
body{margin:0;background:var(--bg,#101418);color:var(--text,#e8ecf1);
  font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;padding:0 0 64px}
.wrap{max-width:780px;margin:0 auto;padding:0 20px}
.top{display:flex;align-items:center;gap:12px;padding:18px 0 10px;flex-wrap:wrap}
.top a{color:var(--text2,#98a3b1);text-decoration:none;font-size:14px}
.top a:hover{color:var(--accent,#4f8cff)}
h1{font-size:26px;line-height:1.3;margin:8px 0 6px;font-weight:700}
.sub{color:var(--text2,#98a3b1);font-size:15px;margin:0 0 16px}
.basis{background:var(--card,#171c22);border:1px solid var(--border,rgba(255,255,255,.09));
  border-radius:12px;padding:14px 16px;margin:0 0 22px;font-size:14px;color:var(--text2,#a8b3c0)}
.basis p{margin:0 0 6px}
.basis .edge{margin:0;color:var(--text3,#7d8899);font-size:13px}
h2{font-size:16px;margin:24px 0 10px;font-weight:700;display:flex;align-items:center;gap:8px}
h2 span{font-size:12px;font-weight:500;color:var(--text3,#7d8899)}
.list{list-style:none;padding:0;margin:0}
.list li{padding:10px 0;border-bottom:1px solid var(--border,rgba(255,255,255,.06));
  display:flex;gap:10px;align-items:baseline}
.list a{color:var(--text,#e8ecf1);text-decoration:none;font-size:14.5px;flex:1;min-width:0}
.list a:hover{color:var(--accent,#4f8cff)}
.list time{color:var(--text3,#7d8899);font-size:12px;flex-shrink:0}
.list .why{color:var(--text3,#7d8899);font-size:12px;flex-shrink:0}
.nav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 18px}
.nav a{font-size:12.5px;color:var(--text2,#98a3b1);text-decoration:none;
  border:1px solid var(--border,rgba(255,255,255,.12));border-radius:999px;padding:3px 9px}
.nav a:hover{border-color:var(--accent,#4f8cff);color:var(--accent,#4f8cff)}
.nav a.on{border-color:var(--accent,#4f8cff);color:var(--accent,#4f8cff);font-weight:600}
@media (max-width:600px){h1{font-size:22px}.wrap{padding:0 16px}
  .list li{flex-wrap:wrap}.list .why{order:3}}
"""


def build_page(key, name, pos, basis, edge, rows):
    rows = sorted(rows, key=lambda r: (r.get("day") or "", r.get("title") or ""), reverse=True)
    nav = "".join(
        '<a href="/web/section-%s.html"%s>%s</a>' % (
            k, ' class="on"' if k == key else "", esc(nm))
        for k, nm, *_ in tc.SECTIONS
    )
    items = ""
    for r in rows[:120]:
        why = (r.get("rule") or "").replace("标题命中", "").replace("标题未命中，摘要命中", "摘要:")
        why = why.strip().strip("「」→").split("→")[0].strip()
        items += ('<li><a href="%s">%s</a><span class="why">%s</span><time>%s</time></li>'
                  % (esc(r.get("url")), esc(r.get("title")), esc(why[:14]),
                     esc(r.get("day") or "")))
    if not items:
        items = '<li><span style="color:var(--text3,#7d8899)">暂无内容</span></li>'
    more = ('<p style="color:var(--text3,#7d8899);font-size:13px">'
            '共 %d 篇，页面展示最近 120 篇</p>' % len(rows)) if len(rows) > 120 else ""

    # 相关专题入口（4.2：弱入口 topic-* 多一个内链来源）
    _tlinks = ""
    for _turl, _tname in TOPIC_LINKS.get(key, []):
        _tlinks += ('<li><a href="/web/%s">%s</a>'
                    '<span class="why">专题</span><time></time></li>'
                    % (_turl, esc(_tname)))
    topics_block = ""
    if _tlinks:
        topics_block = ('<h2>相关专题 <span>深度阅读</span></h2>'
                        '<ul class="list">' + _tlinks + "</ul>")

    return f"""<!DOCTYPE html>

<html lang="zh-CN" data-theme="dark" data-theme-mode="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">
<title>{esc(name)} · 主题归档 · AI 每日晨报</title>
<meta name="description" content="{esc(pos)}——{esc(name)}主题下的全部内容，按发布时间倒序排列。">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <div class="top"><a href="/web/">← 返回首页</a><a href="/web/#pane=cats">分类浏览</a><a href="/web/#pane=archive">全量归档</a></div>
  <h1>{esc(name)}</h1>
  <p class="sub">{esc(pos)}</p>
  <div class="basis">
    <p><b>归属依据</b>：{esc(basis)}</p>
    <p class="edge"><b>边界</b>：{esc(edge)}</p>
  </div>
  <nav class="nav" aria-label="主题归档导航">{nav}</nav>
  <h2>全部内容 <span>{len(rows)} 篇 · 时间倒序</span></h2>
  <ul class="list">{items}</ul>
  {topics_block}
  {more}
</div>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    items = _idx_load()
    items = [i for i in items
             if not (i.get("url") or "").rstrip("/").split("/")[-1].startswith(_SKIP_PREFIX)]

    grouped = {}
    for it in items:
        key, kw, rule = tc.classify(it.get("title"), it.get("summary") or "", it.get("primary_cat"))
        row = {"title": it.get("title") or "", "day": it.get("day") or "",
               "url": it.get("url") or "", "rule": rule}
        grouped.setdefault(key, []).append(row)

    print("文章总数:", len(items))
    for key, name, pos, basis, kws, edge in tc.SECTIONS:
        rows = grouped.get(key, [])
        out = os.path.join(WEB_ROOT, "section-%s.html" % key)
        print("  %-10s %-12s %4d 篇 -> %s" % (key, name, len(rows), out))
        if args.dry_run:
            continue
        body = build_page(key, name, pos, basis, edge, rows)
        if _pst is not None:
            try:
                body = _pst.inject(_pst.strip_layer(body))
            except Exception as exc:                            # noqa: BLE001
                sys.stderr.write("WARN 注入失败 %s: %s\n" % (key, exc))
        with open(out, "w", encoding="utf-8") as f:
            f.write(body)
    if not args.dry_run:
        print("已生成", len(tc.SECTIONS), "个主题归档页")
    return 0


if __name__ == "__main__":
    sys.exit(main())
