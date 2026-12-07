# -*- coding: utf-8 -*-
"""SEO fixup for aihot-v2 (P1-2 / P1-3 / P3-1, 2026-10-15).

在 build_v2.py 构建末尾调用（幂等，可重复执行）：
  1. 为产物页注入 canonical / description / og:* / JSON-LD(Article)
  2. 把通用标题「AI 每日晨报 · 专题文章」替换为文章 H1 标题
  3. 全量重建 sitemap.xml（此前仅 149 条，覆盖不到 mp/bookmarks/server-diy）

只新增标签、不改动已有 meta（含 VIEWPORT_GUARD 修过的 viewport），
注入位置统一为 </head> 之前；无 </head> 的页前置到文件头。

A4 SEO 审计 2026-11-29 增量（改动待重建生效）：
  a. og:image 全站兜底注入（缺失 3033/3239 页），JSON-LD 同步补 image
  b. _pages() 递归子目录：80 个 AI 应用单页目录 / agora / wanxiang /
     parallax / web 杂项纳入 fix_page + sitemap（此前仅 server-diy）
  c. 目录页 canonical/sitemap URL 统一尾斜杠（/web/echo/）
  d. <title> 双重转义修复：cardmap 锚文本先 unescape 再 _esc
     （此前 40 篇文章 title 显示字面 &quot;）
"""
import html as _htmlmod
import io
import json
import os
import re
import datetime

SITE = "https://恭喜发财888.cn:9006"
WEB = "/web/"
UA = "AI 每日晨报"
GENERIC_TITLE = "AI 每日晨报 · 专题文章"
# token-dashboard.html 已 no-store + robots disallow 且含可爬敏感数据，
# 不应出现在 sitemap 里（进 sitemap 等于主动邀请收录，与 robots 信号自相矛盾）。
SKIP = {"404.html", "token-dashboard.html"}
# A4 审计 2026-11-29：全站 og:image 缺失率 ~96%（3033/3239 页）。
# 在提供专用 1200x630 封面前，先用站点级兜底图（180x180 PNG，已验证 200 可达）。
OG_IMAGE = SITE + WEB + "apple-touch-icon.png"
# A4 审计 2026-11-29：子目录页此前完全不进 fix_page/sitemap ——
# 80 个 AI 应用单页目录里 76 页无 canonical、27 页无 description、
# 0 页进 sitemap。这些目录是纯静态资产/数据/字体时必须跳过。
SUBDIR_SKIP = {"node_modules", "assets", "data", "fonts"}
# 标题锁定：这些页的 <title> 由生成器精确控制，不能用首页卡片锚文本覆盖。
# ai-apps.html 的首页入口是行动号召「查看「AI 应用全景目录」（13 类 · …）→」，
# 一旦被 cardmap 当成标题，<title> 与 og:title 会变成一句 CTA（2026-11-18 实测）。
TITLE_LOCKED = {"ai-apps.html"}
# ── 死链修复表（C1b 2026-10-18）─────────────────────────────────────────
# 内容源已删除、但历史页面仍引用其 URL 的情况会随内容迭代持续出现。
# 上游 aihot-daily 是只读真源（数据流单向铁律），不能改它；构建产物上的
# 手工修复又会被下一轮构建覆盖 —— 所以收口到这里：构建末段统一改写 href。
# 键=失效目标（相对 web 根），值=兜底目标。
DEAD_LINKS = {
    "ai-news-daily-20261015.html": "/web/",   # 2026-10-15 日报已删，返回链接改指首页
}


def _fix_deadlinks(path):
    """把指向已删除页面的 href 改写为兜底目标；返回改写处数（0 表示无变化）。"""
    try:
        s = io.open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return 0
    orig = s
    for bad, good in DEAD_LINKS.items():
        s = s.replace('href="%s"' % bad, 'href="%s"' % good)
        s = s.replace("href='%s'" % bad, 'href="%s"' % good)
    if s == orig:
        return 0
    _write(path, s)
    return 1




def _esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def _pages(root):
    # 根目录页（原有行为保持不变）
    for name in sorted(os.listdir(root)):
        if (name.endswith(".html") and not name.startswith(".")
                and not name.startswith("_")  # H1 2026-10-18：构建碎片/备份页不收录 sitemap
                and name not in SKIP):
            yield name
    # A4 审计 2026-11-29：子目录页（AI 应用单页目录、server-diy、agora、
    # wanxiang/parallax/web 杂项）此前只有 server-diy 被覆盖，其余 80+ 页
    # 全部游离在 fix_page 与 sitemap 之外。统一改为递归遍历。
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir == ".":
            dirnames[:] = [d for d in dirnames
                           if not d.startswith((".", "_")) and ".bak" not in d
                           and d not in SUBDIR_SKIP]
            continue
        dirnames[:] = [d for d in dirnames
                       if not d.startswith((".", "_")) and ".bak" not in d]
        parts = rel_dir.replace(os.sep, "/").split("/")
        if any(p in SUBDIR_SKIP for p in parts):
            dirnames[:] = []
            continue
        for name in sorted(filenames):
            if (not name.endswith(".html") or name.startswith((".", "_"))
                    or name in SKIP):
                continue
            rel = "/".join(parts + [name])
            # web/index.html 是 SPA 首页的重复副本（/web/web/index.html 实测 404），
            # tests/ 是自测页，均不属于可收录内容。
            if rel == "web/index.html" or "/tests/" in rel or "%" in rel:
                continue
            yield rel


def _page_url(rel):
    # A4 审计 2026-11-29：目录页 canonical 统一为尾斜杠形式（/web/echo/），
    # 与手写页（emergence/humanport 等）已有约定一致，也避免
    # /web/echo/index.html 与 /web/echo/ 双 URL 分权重。
    if rel.endswith("/index.html"):
        return SITE + WEB + rel[:-len("index.html")]
    return SITE + WEB + rel


def _read(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def _write(p, s):
    tmp = p + ".seotmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(s)
    os.replace(tmp, p)


def _first_h1(s):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    if m:
        t = re.sub(r"<[^>]+>", "", m.group(1))
        t = re.sub(r"\s+", " ", t).strip()
        if t:
            return t
    return None


def _desc(s):
    for m in re.finditer(r"<p\b[^>]*>(.*?)</p>", s, re.S):
        t = re.sub(r"<[^>]+>", "", m.group(1))
        t = re.sub(r"\s+", " ", t).strip()
        if 30 <= len(t) <= 400:
            return t[:110]
    return None


def _cur_title(s):
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    return m.group(1).strip() if m else ""


# 2026-10-20 修复：折叠归档区（<details id="mp-fold">）的条目结构为
#   <a href=...><span class="v2-fold-chip">公众号爆款</span>
#     <span class="v2-fold-date">10-20</span>真标题</a>
# chip/date 是**装饰**，剥标签时必须一并去掉，否则卡片标题会变成
# 「公众号爆款10-20真标题」，再被 _fix_title 写进页面 <title>（曾污染 1084 篇）。
_DECO_SPAN = re.compile(
    r'<span[^>]*class="v2-fold-(?:chip|date)"[^>]*>.*?</span>', re.S)


def _card_titles(root):
    """首页 index.html 的 url→卡片标题映射（消除 PG/rank 标题下 HTML title 双源）。"""
    p = os.path.join(root, "index.html")
    if not os.path.exists(p):
        return {}
    s = _read(p)
    out = {}
    for m in re.finditer(r'<a[^>]*href="(/web/[^"]*\.html)"[^>]*>(.*?)</a>', s, re.S):
        u = m.group(1)
        inner = _DECO_SPAN.sub("", m.group(2))
        t = re.sub(r"<[^>]+>", "", inner)
        t = re.sub(r"\s+", " ", t).strip()
        if t and u not in out:
            out[u] = t
    return out


# 护栏：cardmap 值若仍带「公众号爆款10-20」这类折叠区装饰前缀特征，一律不采用。
# 宁可保留页面自身 title，也不把分类 chip / 日期写进 SEO 标题。
_TITLE_POLLUTE = re.compile(r"^(?:公众号爆款|专题|季报|AI 新闻月报|AI 新闻日报)"
                            r"\d{2}-\d{2}")


def _fix_title(s, rel, cardmap=None):
    cur = _cur_title(s)
    suffix = " · " + UA
    base = cur[: -len(suffix)] if cur.endswith(suffix) else cur
    card = None if rel in TITLE_LOCKED else (cardmap or {}).get(WEB + rel)
    if card:
        # A4 审计 2026-11-29：cardmap 取自 index.html 锚文本**源码**（内含
        # &quot; 等已转义实体）。此前直接拼进 <title> 再过 _esc 会把 & 变成
        # &amp;quot; 双重转义，40 篇文章标签页显示字面 &quot;。先解一重实体。
        card = _htmlmod.unescape(card)
        if _TITLE_POLLUTE.match(card):
            card = None
    # 卡片锚文本可能自带站点后缀（generate.py 从文章 <title> 读标题时带入），
    # 不剥掉会让 new = card[:60] + suffix 拼出「… · AI 每日晨报 · AI 每日晨报」。
    if card:
        for _sfx in (suffix, " · " + UA, UA):
            if card.endswith(_sfx):
                card = card[: -len(_sfx)].strip()
    if card and card != _htmlmod.unescape(base):
        new = card[:60] + suffix
        m = re.search(r"<title>(.*?)</title>", s, re.S)
        if m:
            s = s[:m.start(1)] + _esc(new) + s[m.end(1):]
        return s, new
    if cur != GENERIC_TITLE:
        # A4 2026-11-29：返回值必须是「显示文本」而非源码原文 —— 调用方
        # _sync_meta_titles 会再对它 _esc/_jesc，若带 &quot; 实体会被
        # 二次转义成 &amp;quot; 写进 og:title/JSON-LD（潜伏 bug，本次修复）。
        return s, _htmlmod.unescape(cur) or UA
    h1 = _first_h1(s)
    new = (h1[:60] + suffix) if h1 else (rel[:-5] + suffix)
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    if m:
        s = s[:m.start(1)] + _esc(new) + s[m.end(1):]
    return s, new


# 2026-10-20：不应被索引的页面（探针/调试残留）。
# 来源在上游且每轮构建同步，故在构建末段注入 noindex（页级改动会被覆盖）。
NOINDEX_PAGES = {"goofish_probe.html"}


def _jesc(t):
    """JSON 字符串内层转义（与 json.dumps(..., ensure_ascii=False) 一致）。"""
    return json.dumps(t, ensure_ascii=False)[1:-1]


def _sync_meta_titles(s, title):
    """把已存在的 og:title / JSON-LD headline 校正为当前 title。

    2026-10-20 加固：这两个 meta 原本是「一次性注入」——页面一旦有就永不再写，
    导致 `<title>` 被后续修正后，它们仍留着旧值（曾残留「公众号爆款10-12…」污染前缀）。
    此处只校正**已存在且值不一致**的，不存在则原样返回，仍由后续注入逻辑补。
    """
    want_og = _esc(title[:110])
    m = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^"]*)"', s)
    if m and m.group(1) != want_og:
        s = s[:m.start(1)] + want_og + s[m.end(1):]

    want_ld = _jesc(title[:110])
    m = re.search(r'"headline":\s*"((?:[^"\\]|\\.)*)"', s)
    if m and m.group(1) != want_ld:
        s = s[:m.start(1)] + want_ld + s[m.end(1):]

    # og:description / JSON-LD description 若以旧 title 生成，也一并校正
    want_ld_desc = _jesc(title[:110])
    m = re.search(r'"headline":\s*"(?:[^"\\]|\\.)*"\s*,\s*"description":\s*"((?:[^"\\]|\\.)*)"', s)
    if m and m.group(1).startswith("公众号爆款"):
        s = s[:m.start(1)] + want_ld_desc + s[m.end(1):]
    return s


_LD_BLOCK = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def _sync_ld_image(s):
    """给已存在的 Article JSON-LD 补 "image"（A4 审计 2026-11-29）。

    老页面此前已注入 ld+json（无 image 字段），按「只新增不改已有」原则
    一直不会被重建。这里做点例外：仅当块内含 "@type": "Article" 且无
    "image" 时，在末尾插入 og:image 同源地址；插入后 json.loads 校验，
    解析失败一律放弃（绝不产出损坏的结构化数据）。非 Article 块
    （BreadcrumbList/WebSite 等手写数据）原样返回。
    """
    changed = False

    def _repl(m):
        nonlocal changed
        body = m.group(2)
        if '"@type": "Article"' not in body or '"image"' in body:
            return m.group(0)
        nb = body.rstrip()
        if not nb.endswith("}"):
            return m.group(0)
        nb = nb[:-1].rstrip().rstrip(",") + (', "image": "%s"}' % OG_IMAGE)
        try:
            json.loads(nb)
        except ValueError:
            return m.group(0)
        changed = True
        return m.group(1) + nb + m.group(3)

    s2 = _LD_BLOCK.sub(_repl, s)
    return s2, changed


def fix_page(path, rel, cardmap=None):
    s = _read(path)
    orig = s
    url = _page_url(rel)
    is_home = (rel == "index.html")
    s, title = _fix_title(s, rel, cardmap)
    s = _sync_meta_titles(s, title)
    s, _ld_changed = _sync_ld_image(s)
    inject = []
    if rel in NOINDEX_PAGES and 'name="robots"' not in s:
        inject.append('<meta name="robots" content="noindex,nofollow">')
    if 'rel="canonical"' not in s and "rel='canonical'" not in s:
        inject.append('<link rel="canonical" href="%s">' % url)
    d = _desc(s)
    # 2026-10-20：部分页（月报/书签/mp 长文）抽不出首段，
    # 回退用标题生成 description，避免 18 个页面无描述。
    if not d:
        d = re.sub(r"\s+", " ", title).strip()[:120]
    if 'name="description"' not in s and d:
        inject.append('<meta name="description" content="%s">' % _esc(d))
    # A4 审计 2026-11-29：og:image 缺失 3033/3239 页（微信/Telegram 抓卡
    # 均依赖它）。独立于下方 og 块判断 —— 已有 og:title 的老页也要补。
    if 'property="og:image"' not in s:
        inject.append('<meta property="og:image" content="%s">' % OG_IMAGE)
    if 'property="og:' not in s:
        inject.append('<meta property="og:title" content="%s">' % _esc(title[:110]))
        inject.append('<meta property="og:url" content="%s">' % url)
        inject.append('<meta property="og:type" content="%s">' % ("website" if is_home else "article"))
        inject.append('<meta property="og:site_name" content="%s">' % UA)
        if d:
            inject.append('<meta property="og:description" content="%s">' % _esc(d))
    if "application/ld+json" not in s:
        if is_home:
            ld = {"@context": "https://schema.org", "@type": "WebSite",
                  "name": UA, "url": SITE + WEB,
                  "description": d or (title[:300]), "image": OG_IMAGE}
        else:
            ld = {"@context": "https://schema.org", "@type": "Article",
                  "headline": title[:110], "description": (d or title)[:300],
                  "mainEntityOfPage": url, "url": url, "image": OG_IMAGE}
        inject.append('<script type="application/ld+json">%s</script>'
                      % json.dumps(ld, ensure_ascii=False))
    if inject:
        if "</head>" in s:
            s = s.replace("</head>", "".join(inject) + "</head>", 1)
        else:
            s = "".join(inject) + s
    if s != orig:
        _write(path, s)
        return 1
    return 0


def _changefreq(rel, path):
    """URL 模式派生 changefreq：首页 always / section,topic weekly /
    server-diy monthly / 文章按月龄."""
    if rel == "index.html":
        return "always"
    if rel.startswith(("section-", "topic-")):
        return "weekly"
    if "server-diy/" in rel:
        return "monthly"
    try:
        age = (datetime.date.today() - datetime.date.fromtimestamp(os.path.getmtime(path))).days
        return "monthly" if age > 30 else "weekly"
    except OSError:
        return "weekly"


def _priority(rel):
    """URL 模式派生 priority（0.0-1.0）。首页 1.0 / 归档与专题 0.8 /
    DIY 子目录 0.6 / 普通文章 0.5 —— 不追求精确，只给出相对层级信号。"""
    if rel == "index.html":
        return "1.0"
    # 2026-11-18：AI 应用全景目录是导航索引页，与归档/专题同级（原落到 0.5）
    if rel == "ai-apps.html":
        return "0.8"
    if rel.startswith(("section-", "topic-")):
        return "0.8"
    if "server-diy/" in rel:
        return "0.6"
    return "0.5"


def build_sitemap(root):
    urls = []
    for rel in _pages(root):
        # 2026-10-20：URL 编码文件名（重复副本）与 noindex 页不进 sitemap
        if "%" in rel or rel in NOINDEX_PAGES:
            continue
        path = os.path.join(root, rel)
        try:
            mt = datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()
        except OSError:
            mt = "2026-10-15"
        urls.append((rel, mt, _changefreq(rel, path), _priority(rel)))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for rel, mt, freq, prio in urls:
        lines.append("  <url><loc>%s</loc><lastmod>%s</lastmod>"
                     "<changefreq>%s</changefreq><priority>%s</priority></url>"
                     % (_page_url(rel), mt, freq, prio))
    lines.append("</urlset>")
    _write(os.path.join(root, "sitemap.xml"), "\n".join(lines) + "\n")
    return len(urls)


def run(root):
    n_fix = 0
    n_all = 0
    cardmap = _card_titles(root)
    for rel in _pages(root):
        n_all += 1
        _p = os.path.join(root, rel)
        n_fix += fix_page(_p, rel, cardmap)
        n_fix += _fix_deadlinks(_p)
    n_sm = build_sitemap(root)
    return {"pages": n_all, "patched": n_fix, "sitemap_urls": n_sm}
