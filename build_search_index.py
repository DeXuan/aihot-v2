#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_search_index.py — 生成搜索索引（双层结构，Pagefind 式分片思想）

产物 1（全量）：/var/www/aihot-v2/data/search-index.json（压缩键 u/t/s/b/g/src/tp/d/c/cs/rc）
产物 2（L1 ）：/var/www/aihot-v2/data/search-titles.json（标题级 u/t/src/c/cs/d，+gz 伴生）
                —— 【v24-f2】双层索引：浏览器搜索面板首选拉 L1 小文件
                （目标 <60KB gz，对标 Pagefind 分片），命中后点击直接跳文章页
                （L2 = 文章本身，零新端点）。全量文件保留：topic-filter.js /
                topics_pages.py / apps-admin.html / ops-probe.py 等消费端仍依赖
                s/b/g/tp 字段（契约见 docs/schemas/data-contracts.md §3）。

由 aihot-v2-build-search.service 每日 0:12 触发（在 build_v2 之后 2 min）。

数据源：/var/www/aihot-v2/*.html + server-diy/*.html
字段：url / title / summary / body / tags / source / topics / day / name
      primary_cat / primary_sub / related_cats
      · tags   = 主题语义标签（关键词命中，供标签聚合与搜索加权）
      · source = 来源/体裁（公众号、AI日报…）—— 不是标签，不进标签体系
      · topics = 多值主题 key（topics.py），解决单值分类的互斥问题
大小：目标 <500KB（可全量塞进前端 fetch 后内存索引）。

零外部依赖。
"""
import argparse, datetime, html, json, os, re, sys

# F8 分类标签（2026-10-15）：复用 taxonomy.classify_content 的 primary/related。
# 导入失败（如 taxonomy 语法错）不得阻断索引构建 —— 退化为「无分类字段」，
# 索引其余能力（标题/摘要/tags 检索）照常可用。
sys.path.insert(0, "/opt/aihot-v2")
try:
    from taxonomy import classify_content as _classify_content
except Exception:  # noqa: BLE001
    _classify_content = None

# 轴 2：多值主题维度（topics.py）。导入失败降级为「无主题字段」，
# 其余索引能力照常 —— 与上面 classify_content 的降级策略一致。
try:
    import topics as _topics
except Exception:  # noqa: BLE001
    _topics = None

WEB_ROOT = "/var/www/aihot-v2"
OUT = os.path.join(WEB_ROOT, "data", "search-index.json")
# 【v24-f2】L1 标题索引文件名（与全量索引同目录）
TITLES_NAME = "search-titles.json"
SUBDIRS = ["", "server-diy"]  # 递归扫描这两个目录


SOURCE_FROM_PREFIX = [
    (r"^mp-", "公众号"),
    (r"^ai-news-daily-", "AI日报"),
    (r"^ai-news-weekly-", "AI周报"),
    (r"^ai-news-monthly-selected-", "AI月报精选"),
    (r"^ai-news-monthly-", "AI月报"),
    (r"^ai-news-quarterly-selected-", "AI季报精选"),
    (r"^ai-news-quarterly-", "AI季报"),
    (r"^ai-news-", "AI资讯"),
    (r"^fund-daily-", "基金日报"),
    (r"^fund-report-", "基金报告"),
    (r"^fund-group-", "基金群策"),
    (r"^fed-hike-analysis-", "美联储"),
    (r"^national-day-analysis-|guoqing-", "国庆"),
    (r"^el-nino-impact-", "气候"),
    (r"^integrated-diagnosis-|deep-diagnosis-", "诊断"),
    (r"^devtop-", "DevTop"),
    (r"^visitor-", "访客监控"),
    (r"^home-", "部署"),
    (r"^srmon-", "服务器监控"),
    (r"^(1[0-3]|[0-9]{2})-", "专题"),
    (r"^starry-music|starry-music", "游戏"),
    (r"^mole-game|melon-game|hodl-or-fold", "游戏"),
    (r"^token-dashboard", "工具"),
    (r"^side-income", "副业"),
]

TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
META_DESC_RE = re.compile(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', re.I)
META_KEYWORDS_RE = re.compile(r'<meta[^>]+name="keywords"[^>]+content="([^"]*)"', re.I)
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
P_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")


def clean_html(s):
    return html.unescape(TAG_RE.sub(" ", s)).strip()


def derive_day(name):
    m = re.search(r"(20\d{2})(?:-?(\d{2}))?-?(\d{2})(?:\.html|[-])", name)
    if not m:
        return ""
    y, mo, d = m.group(1), m.group(2) or "", m.group(3) or ""
    if mo and d:
        return f"{y}-{mo}-{d}"
    if mo:
        return f"{y}-{mo}"
    if d:
        # 只有 2 位数字（如 ai-news-monthly-202608.html）：正则回溯后 mo 为空、
        # d 拿到 "08"。原实现直接 return y 会输出 "2026"，丢掉月份。
        return f"{y}-{d}"
    return y


# tags 只保留「主题语义标签」。来源/体裁（公众号、AI日报…）走 source 字段。
# 为什么分开：实测「公众号」覆盖 1087/1188 条（91.5%），单一值占九成时
# 它就不再是标签，而是属性 —— 混在一起会让标签体系整体失去聚合意义。
TAG_KEYWORDS = [
    "codex", "deepseek", "claude", "openai", "anthropic", "cursor", "gemini",
    "kimi", "hermes", "9router", "workbuddy", "github", "postgres", "redis",
    "kubernetes", "docker", "linux", "windows", "iphone", "android", "termux",
    "基金", "股票", "相亲", "装修", "手机", "电脑", "装机", "键盘", "鼠标",
    "服务器", "部署", "运维", "双11", "国补", "以旧换新", "体检", "遗嘱",
    "公积金", "驾照", "考研", "副业", "闲鱼", "甲醛", "自驾", "旅游",
]


def source_for(name):
    """来源/体裁（独立字段，不进 tags）。"""
    for pat, tag in SOURCE_FROM_PREFIX:
        if re.match(pat, name):
            return tag
    return ""


def tags_for(name, title=""):
    """主题语义标签（关键词命中）。

    ⚠️ 必须同时看标题：文件名多为拼音/英文（mp-20261018-ai-xianyu-…），
    中文关键词（装修、基金、体检…）在文件名里命中率极低 —— 只匹配 name
    会让 44 个关键词只剩 14 个有命中，中文标签体系等于不存在。
    """
    low = (name + " " + (title or "")).lower()
    tags = [kw for kw in TAG_KEYWORDS if kw in low]
    return list(dict.fromkeys(tags))[:8]


def extract(url_prefix, full_path, fname):
    try:
        with open(full_path, encoding="utf-8", errors="ignore") as f:
            raw = f.read(400000)  # 只读前 400KB
    except Exception:
        return None
    title_m = TITLE_RE.search(raw)
    title = clean_html(title_m.group(1)) if title_m else fname[:-5]
    if "·" in title and ("AI 每日晨报" in title or "· 2026" in title):
        # 去掉 "· AI 每日晨报" 尾巴
        title = title.split("·")[0].strip()
    meta_desc = META_DESC_RE.search(raw)
    summary = html.unescape(meta_desc.group(1)).strip() if meta_desc else ""
    if not summary:
        # fallback: 抓首个 <h1> 之后的首个 <p>
        h1 = H1_RE.search(raw)
        if h1:
            after = raw[h1.end():h1.end() + 8000]
            pm = P_RE.search(after)
            if pm:
                summary = clean_html(pm.group(1))[:280]
    kw_m = META_KEYWORDS_RE.search(raw)
    kw_tags = [t.strip() for t in kw_m.group(1).split(",") if t.strip()][:6] if kw_m else []
    url = url_prefix + fname

    # F8 分类标签：primary 主主题（唯一归属）+ related 相关主题（不参与计数）
    primary_cat = primary_sub = None
    related_cats = []
    if _classify_content is not None:
        try:
            _cls = _classify_content(url, title, summary)
            primary_cat = _cls["cat"]
            primary_sub = _cls["sub"]
            related_cats = [list(r.key())
                            for r in (getattr(_cls, "related", None) or [])]
        except Exception as exc:                                # noqa: BLE001
            # 单篇归类异常降级（400001）：该条不写分类字段，不阻断整份索引
            sys.stderr.write("WARN 索引分类异常（400001）%s: %s\n"
                             % (fname, type(exc).__name__))

    # 正文抽取：title 之后的段落/列表/引言/小标题文本拼接，供全局搜索命中正文关键词
    # 去标签后压缩空白，截断 200 字控制索引体积（首访性能优化 2026-10-17：
    # 800 字 → 索引 raw 0.83MB/gzip ~0.5MB；200 字 → raw ~0.28MB/gzip ~0.15MB。
    # 正文关键词命中只需片段，200 字已覆盖文章开头核心信息）
    body = ""
    try:
        ti = title_m.end() if title_m else 0
        seg = raw[ti:ti + 300000]
        # 2026-10-20：必须先剔除 script/style。否则 <script type="application/ld+json">
        # 里的 JSON 会被当正文（曾致 93 条索引 body 全是 schema.org 原文，
        # 且夹带未修正的旧 <title> 值）。
        seg = re.sub(r"<script\b[^>]*>.*?</script>", " ", seg, flags=re.S | re.I)
        seg = re.sub(r"<style\b[^>]*>.*?</style>", " ", seg, flags=re.S | re.I)
        seg = re.sub(r"<noscript\b[^>]*>.*?</noscript>", " ", seg, flags=re.S | re.I)
        body_m = re.findall(r"<(?:p|li|blockquote|h2|h3)[^>]*>(.*?)</(?:p|li|blockquote|h2|h3)>",
                            seg, re.S | re.I)
        body = re.sub(r"\s+", " ", clean_html(" ".join(body_m))).strip()[0:120]   # 【v23-index】200 -> 120
    except Exception:
        body = ""

    # 【v23-index】压缩键输出（u/t/s/b/g/src/tp/d/c/cs/rc）：
    # 消费端（search.js / topic-filter.js）fetch 后映射回全名，下游零改动。
    # name 删除：= url 去 .html，消费端从 u 派生（保留英文检索能力）。
    return {
        "u": url,
        "t": title,
        "s": summary[:120],   # 【v23-index】280 -> 120
        "b": body,
        # tags 只放主题语义标签。meta keywords（kw_tags）不再并入：
        # 它是标签长尾的另一个来源（"TM1701"/"MNBP15-2018" 这类机型编号），
        # 且 meta keywords 在现代检索里权重极低，正文 body 已覆盖检索需求。
        "g": tags_for(fname, title),
        "src": source_for(fname),
        "tp": _topics.topics_of(title) if _topics else [],
        "d": derive_day(fname),
        "c": primary_cat,
        "cs": primary_sub,
        "rc": related_cats,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    # F8 为 P2 可选能力：整轮失败（如扫描/序列化异常）只告警（400001）并
    # **保留上一版 search-index.json**（不写坏）——绝不影响 build_v2 主流程
    # 与 categories.html 产物（G4 §3.2.M7 降级策略 / C5 保留上一版）。
    try:
        items = []
        seen = set()
        for sub in SUBDIRS:
            d = os.path.join(WEB_ROOT, sub) if sub else WEB_ROOT
            if not os.path.isdir(d):
                continue
            # 子目录必须是 /web/ 前缀：nginx 把 /web/ alias 到站点根，
            # 写成 /server-diy/xxx 会变成绝对路径 404（实测 4 条全挂）。
            # 根目录保持相对 url，在 /web/ 页面里能正确解析。
            prefix = "/web/" + sub + "/" if sub else ""
            for n in sorted(os.listdir(d)):
                if not n.endswith(".html"):
                    continue
                if n in ("index.html", "home.html", "404.html", "bookmarks.html"):
                    continue
                # 排除备份/临时文件：_bak_ / _ 前缀（避免垃圾条目混入搜索索引）
                if n.startswith("_"):
                    continue
                key = n + "|" + sub
                if key in seen:
                    continue
                seen.add(key)
                it = extract(prefix, os.path.join(d, n), n)
                if it:
                    items.append(it)

        items.sort(key=lambda x: (x.get("day") or "", x.get("title") or ""), reverse=True)

        # 标签体系收敛（#477 P0-3，2026-11-12）：剔除只出现 1 次的标签。
        # 只出现 1 次的词在聚合上无意义（点开只有 1 篇），属长尾噪音；
        # 其文本仍在 title/summary/body/name 中，搜索打分对这四处均有权重
        # → 召回不退化，只是不再作为标签参与 +25 加权。
        # ⚠️ 动态统计而非硬编码黑名单：某词涨到 2 篇会自动回到标签体系。
        from collections import Counter as _Ctr
        _df = _Ctr()
        for _d in items:
            for _t in (_d.get("tags") or []):
                _df[_t] += 1
        _singles = {_t for _t, _n in _df.items() if _n <= 1}
        if _singles:
            for _d in items:
                _tg = _d.get("tags") or []
                _kept = [_t for _t in _tg if _t not in _singles]
                if len(_kept) != len(_tg):
                    _d["tags"] = _kept
        sys.stderr.write("tags 收敛：剔除单次 %d 种（%s）；剩余 %d 种，"
                         "≥2 次 %d 种\n"
                         % (len(_singles), " ".join(sorted(_singles)[:12]),
                            len(_df) - len(_singles),
                            sum(1 for _t, _n in _df.items() if _n >= 2)))

        out = {
            "v": datetime.datetime.now().isoformat(timespec="seconds"),
            "n": len(items),
            "i": items,
        }
        text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))

        # 【v24-f2】L1 标题索引文本：仅标题级字段 u/t/src/c/cs/d（键与全量
        # 索引同一套压缩键约定，消费端映射规则不变，见 data-contracts.md §3）。
        # c（primary_cat）比契约最初规划（u/t/src/cs）多留一个单词级字段：
        # 搜索面板的分类筛选栏（全部/工具/新闻…）靠它计数，去掉会退化成
        # 只有「全部」。排序：日期新→旧，同日按标题（L1 是新文件，无兼容包袱）。
        titles = sorted(
            ({"u": _x.get("u") or "", "t": _x.get("t") or "",
              "src": _x.get("src") or "", "c": _x.get("c"),
              "cs": _x.get("cs"), "d": _x.get("d") or ""}
             for _x in items),
            key=lambda _r: (_r["d"], _r["t"]), reverse=True)
        titles_obj = {"v": out["v"], "n": len(titles), "i": titles}
        titles_text = json.dumps(titles_obj, ensure_ascii=False,
                                 separators=(",", ":"))
    except Exception as exc:                                    # noqa: BLE001
        print("WARN 索引构建失败（400001）%s: %s —— 保留上一版 %s"
              % (type(exc).__name__, exc, OUT), file=sys.stderr)
        return 0

    if args.dry_run:
        print(f"[dry-run] full {len(items)} items, {len(text)} bytes · "
              f"L1 titles {len(titles)} items, {len(titles_text)} bytes")
        return

    # --out 之前被忽略（恒写 OUT）；v24-f2 起真正生效：L1 titles 与 out 同目录，
    # 便于体积测试时用 --out /tmp/... 全程避开 docroot 写入。
    out_path = args.out
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, out_path)
    # 【v23.1】同步重生成预压缩 .gz：nginx gzip_static on 直发 .gz，
    # 不更新的话用户会一直拿到旧索引（本次事故根因）。
    import gzip as _gzip
    gz_tmp = out_path + ".gz.tmp"
    with open(out_path, "rb") as fin, _gzip.open(gz_tmp, "wb", compresslevel=9) as fout:
        fout.write(fin.read())
    os.replace(gz_tmp, out_path + ".gz")
    print(f"OK {out_path} · {len(items)} 条 · {len(text)} bytes")

    # 【v24-f2】L1 标题索引 + gz 伴生（同目录 search-titles.json(.gz)）。
    # 独立兜底：L1 写失败只 WARN + 保留上一版，不影响刚写好的全量索引。
    titles_path = os.path.join(os.path.dirname(os.path.abspath(out_path)),
                               TITLES_NAME)
    try:
        t_tmp = titles_path + ".tmp"
        with open(t_tmp, "w", encoding="utf-8") as f:
            f.write(titles_text)
        os.replace(t_tmp, titles_path)
        tg_tmp = titles_path + ".gz.tmp"
        with open(titles_path, "rb") as fin, _gzip.open(tg_tmp, "wb",
                                                        compresslevel=9) as fout:
            fout.write(fin.read())
        os.replace(tg_tmp, titles_path + ".gz")
        print(f"OK {titles_path} · {len(titles)} 条 · {len(titles_text)} bytes")
    except Exception as exc:                                    # noqa: BLE001
        sys.stderr.write("WARN L1 titles 索引写入失败 %s: %s —— 保留上一版 %s\n"
                         % (type(exc).__name__, exc, titles_path))


if __name__ == "__main__":
    sys.exit(main())
