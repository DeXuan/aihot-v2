#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_related.py — 文章页底部「同主题推荐」（构建期静态注入）

为什么现在能做
--------------
此前否决这个功能，理由是「为 3 条推荐要在前端 fetch 391KB 索引，成本倒挂」。
现在有了 topic_classify 的单值分类，**推荐可以在构建期算好并静态写进页面**，
前端零请求、零 JS —— 成本结构完全不同。

推荐策略
--------
同专题内取「日期邻居」：当前文章前 1 篇 + 后 2 篇（按发布日期排序）。
比「同专题最新 3 篇」更有连贯性——日期接近的内容通常在同一波话题里。

幂等与顺序
----------
· 用 `<!--v2related-->` 标记，已存在则跳过（可反复跑）
· 插在 </body> 之前；悬浮件是 fixed 定位，不受影响
· 🔴 内容页有 250+ 页带内联 style 会压掉注入样式 → 关键声明必须 !important
"""
import argparse, html as _html, os, re, shutil, sys, collections

sys.path.insert(0, "/opt/aihot-v2")
import topic_classify as tc
from index_items import load_items as _idx_load

WEB_ROOT = "/var/www/aihot-v2"
MARKER = "<!--v2related-->"
RELATED_RE = re.compile(r"<!--v2related-->.*?<!--/v2related-->", re.S)

_SKIP_PREFIX = ("topic-", "section-", "ai-apps", "token-dashboard", "starry-music",
                "melon-game", "mole-game", "hodl-or-fold", "goofish_probe", "index",
                "404", "bookmarks")


def esc(s):
    return _html.escape(str(s or ""), quote=True)


CSS = """
.v2-related{margin:40px auto 24px;max-width:760px;padding:0 20px;
  border-top:1px solid var(--border,rgba(255,255,255,.10));padding-top:18px!important}
.v2-related-hd{font-size:13px!important;font-weight:700!important;margin:0 0 10px!important;
  color:var(--text,#e8ecf1)!important}
.v2-related-hd a{color:var(--accent,#4f8cff)!important;text-decoration:none!important;font-weight:500}
.v2-related ul{list-style:none!important;padding:0!important;margin:0!important}
.v2-related li{padding:8px 0!important;border-bottom:1px solid var(--border,rgba(255,255,255,.06))!important;
  display:flex!important;gap:10px;align-items:baseline}
.v2-related li:last-child{border-bottom:0!important}
.v2-related a{color:var(--text,#e8ecf1)!important;text-decoration:none!important;
  font-size:14.5px!important;flex:1;min-width:0}
.v2-related a:hover{color:var(--accent,#4f8cff)!important}
.v2-related time{color:var(--text3,#7d8899)!important;font-size:12px!important;flex-shrink:0}
@media (max-width:600px){.v2-related{padding:0 16px!important;padding-top:16px!important}
  .v2-related li{flex-wrap:wrap!important}}
"""


def abs_url(u):
    """统一成 /web/ 绝对路径。

    🔴 必须做：索引里根目录条目的 url 是相对形式（mp-xxx.html），直接写进
    server-diy/ 这类子目录页面会被解析成 /web/server-diy/mp-xxx.html → 404
    （实测引入 6 条死链）。统一成绝对形式后任何目录下的页面都能正确跳转。
    """
    u = u or ""
    if u.startswith("/web/"):
        return u
    if u.startswith("/"):
        return "/web" + u
    return "/web/" + u


def build_block(key, name, recs):
    if not recs:
        return ""
    items = "".join(
        '<li><a href="%s">%s</a><time>%s</time></li>'
        % (esc(abs_url(r["url"])), esc(r["title"][:60]), esc(r["day"] or ""))
        for r in recs
    )
    return (MARKER + '<nav class="v2-related" aria-label="同主题推荐">'
            '<p class="v2-related-hd">同主题推荐 · <a href="/web/section-%s.html">%s</a></p>'
            '<ul>%s</ul></nav><style>%s</style><!--/v2related-->' % (key, esc(name), items, CSS))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个文件（调试用）")
    ap.add_argument("--force", action="store_true", help="先剥离已有推荐块再重新注入")
    args = ap.parse_args()

    items = _idx_load()
    items = [i for i in items
             if not (i.get("url") or "").rstrip("/").split("/")[-1].startswith(_SKIP_PREFIX)]

    # 按专题分组，组内按日期排序
    grouped = collections.defaultdict(list)
    for it in items:
        key, _kw, _rule = tc.classify(it.get("title"), it.get("summary") or "",
                                      it.get("primary_cat"))
        grouped[key].append({"title": it.get("title") or "", "day": it.get("day") or "",
                             "url": it.get("url") or ""})
    for k in grouped:
        grouped[k].sort(key=lambda r: (r["day"] or "", r["title"] or ""))

    # 每篇 → 3 个邻居（前 1 后 2）
    # 🔴 治理补丁 2026-11-10：候选必须是磁盘上真实存在的文章页。
    # 索引可能包含已被下线/未同步的条目（如归档文摘页），不加这道闸
    # 就会把死链静态注进正文页（P0 下线后复发 3 例）。
    def exists_rel(u):
        rel = (u[5:] if u.startswith("/web/") else u.lstrip("/"))
        return os.path.exists(os.path.join(WEB_ROOT, rel)) or \
               os.path.exists(os.path.join("/var/www/aihot-daily", os.path.basename(rel)))
    for key in grouped:
        grouped[key] = [r for r in grouped[key] if exists_rel(r["url"])]
    rec_map = {}
    for key, rows in grouped.items():
        for i, r in enumerate(rows):
            picks = []
            # 候选要够宽：只取 i±1/i±2 的话，排在专题列表首尾的文章会凑不满 3 条
            # （实测抽样 3 篇全在边缘，都只有 2 条）。扩到 ±4 基本覆盖所有位置。
            for j in (i - 1, i + 1, i + 2, i - 2, i + 3, i - 3, i + 4, i - 4):
                if 0 <= j < len(rows) and j != i:
                    picks.append(rows[j])
                if len(picks) >= 3:
                    break
            rec_map[r["url"]] = (key, picks)

    # 写文件
    n_new = n_skip = n_fail = 0
    paths = []
    for r in items:
        u = r.get("url") or ""
        rel = u[5:] if u.startswith("/web/") else u.lstrip("/")
        paths.append((rel, u))

    if args.limit:
        paths = paths[:args.limit]

    for rel, url in paths:
        p = os.path.join(WEB_ROOT, rel)
        if not os.path.exists(p):
            n_fail += 1
            continue
        key, recs = rec_map.get(url, (None, []))
        if key is None:
            n_fail += 1
            continue
        try:
            s = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            n_fail += 1
            continue
        if MARKER in s:
            if not args.force:
                n_skip += 1
                continue
            s = RELATED_RE.sub("", s)   # 剥离旧块后重新注入
        if "</body>" not in s:
            n_fail += 1
            continue
        block = build_block(key, tc.SECTION_NAME[key], recs)
        if not block:
            n_fail += 1
            continue
        if args.dry_run:
            n_new += 1
            continue
        # ⚠️ 不在这里留 .pre-related 备份：产物目录里的备份会被 nginx 直接提供下载
        #    （nginx 只屏蔽 .bak/.prev/.tmp/~/.swp/.orig，QA D16 高危项）。
        #    幂等由 <!--v2related--> 标记保证，需要还原时重跑分类即可。
        open(p, "w", encoding="utf-8").write(s.replace("</body>", block + "\n</body>", 1))
        n_new += 1

    print("同主题推荐：新增=%d 已有跳过=%d 失败=%d%s"
          % (n_new, n_skip, n_fail, "（dry-run）" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
