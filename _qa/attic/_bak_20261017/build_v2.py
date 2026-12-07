#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_v2.py — aihot-v2 站点构建器

职责（依据 重构方案-v3.md §5.3）：
  1. 读取上游老站产物（/var/www/aihot-daily/index.html + home.html），校验完整性
  2. 解析卡片 → upsert PG aihot.news_item（best-effort，失败不阻断构建）
  3. 读取 PG 配置（checkin_site / friendlink / page_block），失败回退本地缓存再回退内置默认
  4. 渲染 v3 结构（时间线优先 + 更多抽屉）→ 原子写出 /var/www/aihot-v2/index.html
  5. 失败时保留上一版（C5：页面内容永不白屏）

设计约束：
  - 零硬编码口令（S1）：凭据只从环境变量 / /etc/aihot/pg.env 读取
  - 输出 HTML 中所有外部数据经 html.escape 转义（S5）
  - 原子写：tmp + os.replace（P5）
  - 上游完整性校验：必须含 </html>（S8）

用法：
    python3 build_v2.py                 # 正式构建
    python3 build_v2.py --dry-run       # 只渲染到 stdout，不写文件、不写库
    python3 build_v2.py --check         # 只做上游完整性 + PG 连通性检查
"""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import sys
import datetime

from taxonomy import (CATEGORIES, CAT_KEYS, CAT_MAP, classify_content,
                      sort_cards)
from renderers import (
    EXPIRING_RE, SITE_NAME, SITE_SUB, NEW_SITE_URL, OLD_SITE_URL, RECENT_DAYS_IN_TIMELINE, CSS_HREF, JS_SRC, THEME_BOOT, HREF_REWRITE, MORE_BLOCKS, esc, rewrite_anchor, render_card, render_day_group, render_flat_grid, render_block_head, render_block, render_links, render_checkin, render_page,
)
# 推荐榜打分引擎：构建期依赖。rank_* 都在 tools/ 下，sys.path 需先追加 tools/。
# 顺序：先把项目根加入 sys.path（renderers 依赖），再把 tools/ 加入（rank_render 依赖）。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import rank_engine  # noqa: E402
from build_v2.parse import (UPSTREAM_ROOT_PREFIX, FRIENDLINK_IP_REWRITE,
                          read_file, clean, find_section, parse_cards,
                          section_intro, _file_summary)
from build_v2.assets import STATIC_ASSETS, MERGED_MP_CARDS, _TITLE_OF_URL, ARCHIVED_MP_TITLES, ARCHIVED_MP_URLS, _attach_pv_to_cards, inject_archive_banners, inject_pv_badges, sync_static_assets, write_cat_report, sync_subpages, _ensure_subpage_theme
from build_v2.db import pg_ingest
from build_v2.render import (_classify_summary, render_diy_hero, render_diy_all, section_inner, derive_day, classify_source_type, scan_special_reports, TODAY_SECTION_IDS, ARCHIVE_SECTION_ID, LATEST_FLAT_IN_TIMELINE, TEASER_PER_BLOCK, DIY_ARTICLES, BM_LINK, SITE_SPECIAL)
from build_v2.config import (SCHEMA, OUT_DIR, UPSTREAM_DIR, STATE_DIR,
                             DEFAULT_FRIENDLINKS, DEFAULT_CHECKIN,
                             load_pg_env, pg_connect, pg_load_config,
                             load_config)
from build_v2.logutil import log


# --------------------------------------------------------------------------
# 配置
# --------------------------------------------------------------------------

# 状态目录：构建备份等中间产物必须放 Web 根之外（否则可被公网下载，QA 高危 D16）

# 不同步/不上线的文件（调试页、开发产物，QA1 孤儿页审计发现）

# 正文摘要缓存：classify_content 依赖 summary 做内容归类，但站点文章模板
# 从不写 <p class="summary">，导致 303 篇归档的 summary 全为空——内容归类
# 实际只在 title 上生效，而标题常很短且文学化（如「四份账单丢给 AI」不含
# 任何主题词），于是错落 insight.wechat 兜底。此函数在读不到 summary 时
# 退化取正文前 N 字（跳过 author-note / script / style）。
#
# ⚠️ 不能只判「summary 是否为空」：parse_cards 的兜底正则会抓到文章第二段的
# 散文当 summary（例如「她用的是老人机…78 这个数字怎么看都不对」共 51 字），
# 非空但无主题词，短路掉兜底后仍落 insight.wechat。故改用「摘要字数不足
# _SUMMARY_MIN 就用正文兜底」的判断——见 _classify_summary()。






# 上游 home.html 是为 9004 站点（aihot-daily）编写的：其中的根相对路径
# （如 /shihui/、/srmon/）由 9004 的 nginx location 解析，在该站下有效。
# 但本站（9006）nginx 没有这些 location，直接搬过来会是死链 404。
# 故抓取后统一重写为 9004 绝对 URL；锚点(#xxx)与 /web/ 本站路径保持原样。

# 上游 home.html 内网友链 IP → 9006 域名反代（P0-1 2026-10-15：只改构建，不动上游真源）


# 内置兜底配置（PG 与缓存均不可用时使用；与 seed_config.py 保持一致）


# 本站自建专题页（不在上游目录，需手动收录，防孤儿页）

# 《更多内容》区置顶：本地书签入口（bookmark.js 的列表页）
# 服务器DIY专栏文章（priority 小=靠前；首篇 feature=True 作为主打横幅）


















# --------------------------------------------------------------------------
# 卡片解析
# --------------------------------------------------------------------------





# 临期语义关键词：命中则给 chip 打 data-sem="expiring"（CSS 着琥珀色）
# 克制用法——只在措辞明确表达时效紧迫时命中，避免批量染色造成视觉噪音






# --------------------------------------------------------------------------
# PG
# --------------------------------------------------------------------------









# --------------------------------------------------------------------------
# 渲染
# --------------------------------------------------------------------------





# renderers.py 在 HTML 中引用的站点级静态资源（相对仓库根的 web/ 目录）。









# ---------------------------------------------------------------------------
# 公众号文章重构（2026-10-14 P0）
#
# 背景：站内 mp 卡片的唯一来源是**上游** aihot-daily/index.html 的 #mp 区块，
#       而上游 index.html 每日被 generate.py 覆盖重写。
#       因此"注册融合长文""剔除已归档碎片"必须写在本站构建代码里，
#       绝不能反向改上游（铁律：数据流单向 aihot-daily → aihot-v2）。
#
# 归档策略：移出卡片入口与推荐索引，HTML 文件保留原路径可访问（可逆、不死链），
#           并由 inject_archive_banners() 在页顶插入指向新文的提示。
# ---------------------------------------------------------------------------

# 融合长文（新上线，置顶于 mp 区块）

# 新文 URL -> 标题（归档专区分组标题用）。
# ⚠️ 必须在 MERGED_MP_CARDS 之后定义，放前面会 NameError。

# 已归档文章的标题（用于「历史文章归档」专区渲染，保证老文仍有可点入口）

# 已归档：文件保留可访问，并在「历史文章归档」专区保留入口


# 注意：sync_subpages() 只同步上游 *.html + favicon.ico，**不含 js/css**，
# 因此必须在此显式拷贝 —— 漏拷会导致 /web/share.js 404、分享功能静默失效。
# 推荐榜（2026-10-10）：rank.css 样式 + rank.js tab 切换 + rank_config.json 权重配置。
# ⚠️ 新增静态资源必须登记在此，漏登记 → 线上 404 → 功能静默失效（无报错）。








def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="渲染到 stdout，不写文件不写库")
    ap.add_argument("--check", action="store_true", help="仅检查上游完整性与 PG 连通性")
    args = ap.parse_args()

    # ---- 1. 上游 ----
    upstream_index = os.path.join(UPSTREAM_DIR, "index.html")
    upstream_home = os.path.join(UPSTREAM_DIR, "home.html")
    if not os.path.exists(upstream_index):
        log(f"ERROR 上游缺失：{upstream_index}")
        return 2
    doc = read_file(upstream_index)
    if "</html>" not in doc:
        log("ERROR 上游 HTML 不完整（缺 </html>），跳过本轮（S8）")
        return 3
    log(f"上游 OK：index.html {len(doc)}B")
    home_doc = read_file(upstream_home) if os.path.exists(upstream_home) else ""
    for _o, _n in FRIENDLINK_IP_REWRITE:
        home_doc = home_doc.replace(_o, _n)

    if args.check:
        conn = pg_connect()
        log("PG 连通：" + ("OK" if conn else "不可用（将降级）"))
        if conn:
            conn.close()
        return 0

    # ---- 2. 解析 ----
    today_cards, today_items = [], []
    for sid in TODAY_SECTION_IDS:
        sec = find_section(doc, sid)
        cards = parse_cards(sec) if sec else []
        today_cards.extend(cards)
        log(f"  {sid}: {len(cards)} 张卡")

    archive_sec = find_section(doc, ARCHIVE_SECTION_ID)
    archive_cards = parse_cards(archive_sec) if archive_sec else []
    archive_intro = section_intro(archive_sec) if archive_sec else ""
    log(f"  {ARCHIVE_SECTION_ID}: {len(archive_cards)} 张卡" +
        (f"（含说明段 {len(archive_intro)} 字）" if archive_intro else ""))

    blocks = {}
    block_cards = {}
    for key in ["mp", "fund", "money", "games"]:
        sec = find_section(doc, key)
        if sec:
            cards = parse_cards(sec)
            if cards:
                block_cards[key] = cards
                intro = section_intro(sec)
                head = f'<p class="v2-intro">{esc(intro)}</p>' if intro else ""
                blocks[key] = head + f'<div class="v2-grid">{"".join(render_card(c) for c in cards)}</div>'

    # ---- 公众号文章重构（2026-10-14）----
    # ① 剔除已归档碎片：仍在文件系统可访问，但不再占据卡片入口与推荐位
    # ② 置入融合长文：因为卡片源在上游（每日被覆盖），只能在此注入
    _archived = ARCHIVED_MP_URLS
    for _k in list(block_cards.keys()):
        _before = len(block_cards[_k])
        block_cards[_k] = [c for c in block_cards[_k]
                           if c.get("url") not in _archived]
        if len(block_cards[_k]) != _before:
            log(f"  归档剔除 {_k}: {_before} → {len(block_cards[_k])} 张卡")
    if "mp" in block_cards:
        _merged = [dict(c) for c in MERGED_MP_CARDS]
        for _c in _merged:
            _c.setdefault("summary", "")
            _c.setdefault("source", "")
            _c.setdefault("chip", "公众号")
        block_cards["mp"] = _merged + block_cards["mp"]
        _intro = ""
        _sec = find_section(doc, "mp")
        if _sec:
            _intro = section_intro(_sec) or ""
        _head = f'<p class="v2-intro">{esc(_intro)}</p>' if _intro else ""
        blocks["mp"] = _head + '<div class="v2-grid">' + \
            "".join(render_card(c) for c in block_cards["mp"]) + '</div>'
        log(f"  融合长文注入 mp: +{len(_merged)} → 共 {len(block_cards['mp'])} 张卡")

    # ---- 历史文章归档专区（2026-10-14）----
    # 需求：老文章被融合后必须**保留可点入口**，不能只剩文件直链。
    # 做法：按"归档到哪篇新文"分组，在 mp 区块末尾渲染专区列出全部老文。
    if "mp" in blocks and ARCHIVED_MP_URLS:
        _grp = {}
        for _u, _t in ARCHIVED_MP_URLS.items():
            _grp.setdefault(_t, []).append(_u)
        _h = ['<section class="v2-block" id="mp-archive">',
              '<div class="v2-block-head"><h2 class="v2-h2">历史文章归档</h2>',
              '<span class="v2-cnt">%d 篇 · 已合并，保留原链接可查</span></div>' % len(ARCHIVED_MP_URLS),
              '<p class="v2-intro">以下文章的内容已合并进对应的完整版。'
              '原始页面保留可访问，便于对照与追溯。</p>']
        for _tgt, _urls in _grp.items():
            _tn = _TITLE_OF_URL.get(_tgt, "合并后的完整版")
            _h.append('<div class="v2-arch-group">')
            _h.append('<h3 class="v2-arch-target">合并进：<a href="%s">%s</a></h3>' % (_tgt, esc(_tn)))
            _h.append('<ul class="v2-arch-list">')
            for _u in sorted(_urls):
                _h.append('<li><a href="%s">%s</a>'
                          '<span class="v2-arch-tag">已归档</span></li>'
                          % (_u, esc(ARCHIVED_MP_TITLES.get(_u, _u.rsplit("/", 1)[-1]))))
            _h.append('</ul></div>')
        _h.append('</section>')
        blocks["mp"] = blocks["mp"] + "".join(_h)
        log("  历史文章归档专区：%d 篇 / %d 组" % (len(ARCHIVED_MP_URLS), len(_grp)))

    # 配置提前加载：「更多内容」去重需要友情链接清单（cfg["links"]）
    # 用短生命连接，不影响下方入库步骤的 conn 时序
    _cfg_conn = pg_connect()
    cfg = load_config(_cfg_conn) if _cfg_conn is not None else load_config(None)
    if _cfg_conn is not None:
        _cfg_conn.close()
    log(f"配置加载：{len(cfg['sites'])} 站点 / {len(cfg['links'])} 友链")

    # 「更多内容」：取 home.html 的 hub-tile
    items = []  # 兜底：home_doc 缺失或无 tile 时也要有定义
    if home_doc:
        tiles = re.findall(
            r'<a class="hub-tile"[^>]*href="([^"]+)"[^>]*>.*?<span class="h-ico"[^>]*>(.*?)</span>'
            r'.*?<span class="h-name"[^>]*>(.*?)</span>.*?<span class="h-desc"[^>]*>(.*?)</span>',
            home_doc, re.S)
        if tiles:
            # 去重：外部站点已在「友情链接」模块（PG friendlink 表）收录，
            # 这里只保留站内锚点（#xxx）与本地页面，避免两模块重复展示同一批站点
            _seen = set()
            for i, (u, ico, n, dsc) in enumerate(tiles):
                url = html.unescape(u)
                # 跨站路径重写：上游根相对路径 → 9004 绝对 URL（避免本站 9006 下 404）
                if (url.startswith("/") and not url.startswith("//")
                        and not url.startswith("/web")):
                    url = UPSTREAM_ROOT_PREFIX + url
                if not url.startswith("#"):
                    _norm = url.rstrip("/").lower()
                    if _norm in _seen:
                        continue
                    _seen.add(_norm)
                    if any(str(lk.get("url", "")).rstrip("/").lower() == _norm for lk in cfg["links"]):
                        continue  # 友情链接已有，跳过
                items.append({"id": f"tool{i}", "name": clean(n), "desc": clean(dsc), "url": url,
                              "icon": clean(ico), "chip": "工具"})
    blocks["tools"] = render_links(BM_LINK + items)
    log(f"  tools: hub-tile 去重后保留 {len(items)} 项（BM_LINK {len(BM_LINK)} 项，合计 {len(BM_LINK) + len(items)}）")

    # 专题报告（优化项4）：孤儿专题页收录
    special_items = SITE_SPECIAL + scan_special_reports(UPSTREAM_DIR)
    if special_items:
        blocks["special"] = render_links(special_items)
        log(f"  专题报告: {len(special_items)} 项")

    # 服务器DIY专栏：统计口径（内容渲染在 ctx["diy_html"]，pane 结构见 renderers.py）
    log(f"  服务器DIY: {len(DIY_ARTICLES)} 篇文章")

    # ---- 3. 时间线分组（按天，日期来自归档文件名） ----
    today_iso = datetime.date.today().isoformat()
    groups = {}
    if today_cards:
        groups[today_iso] = list(today_cards)
    for c in archive_cards:
        day = derive_day(c.get("url", "")) or ""
        groups.setdefault(day, []).append(c)

    ordered_days = sorted([d for d in groups if d], reverse=True)
    loose = groups.get("", [])

    # 今日要闻（独立成组）
    today_html = ""
    if groups.get(today_iso):
        today_html = render_day_group(today_iso, groups[today_iso], today_label=True)

    # 归档全量按日期倒序摊平（排除「今日」，今日已在上面单独成组）
    arch_flat = []
    for day in ordered_days:
        if day == today_iso:
            continue
        arch_flat.extend(groups[day])
    arch_flat.extend(loose)

    # 时间线：最近 N 条平铺（密集、避免 1 条/组的稀疏感）
    latest_flat = arch_flat[:LATEST_FLAT_IN_TIMELINE]
    older = arch_flat[LATEST_FLAT_IN_TIMELINE:]

    # 「更早归档」：数据形态为「多数日期仅 1 条」，按天分组会产生大量 1 条空组
    # → 改为平铺密集网格（日期语义由卡片内的来源/标题体现；顶部「今天」保留日期分组）

    timeline_html = today_html
    if latest_flat:
        timeline_html += ('<section class="v2-block" id="latest">'
                          + render_block_head("最近归档", "%d 条" % len(latest_flat))
                          + render_flat_grid(latest_flat) + '</section>')
    if older:
        timeline_html += ('<section class="v2-block" id="older">'
                          + render_block_head("更早归档", "%d 条" % len(older))
                          + render_flat_grid(older) + '</section>')

    # 时间线底部「更多内容」预览（把藏在「更多」分区的内容拉到首页可见）
    teaser_cards = []
    for key in ("mp", "fund", "money", "games"):
        teaser_cards.extend(block_cards.get(key, [])[:TEASER_PER_BLOCK])
    if teaser_cards:
        timeline_html += ('<section class="v2-block" id="teaser">'
                          + render_block_head("更多内容", "公众号 / 基金 / AI 赚钱 / 游戏 精选")
                          + render_flat_grid(teaser_cards)
                          + '<p class="v2-tip">以上为各分区精选；完整列表请切换顶部「更多」分区查看。</p>'
                          + '</section>')

    # 归档 pane：全量平铺（密集完整）
    # ⚠️ 必须先补 day：列表模式（data-view=list）需要日期列，
    # 而 arch_flat 的卡片此刻还没有 day 字段（分类分发在后面才补），
    # 不补则归档区的列表模式左侧日期列为空。
    for _c in arch_flat:
        if not _c.get("day"):
            _c["day"] = derive_day(_c.get("url", ""))
    archive_html = render_flat_grid(arch_flat)
    log("时间线：今日 1 组 + 最近归档 %d 条 + 更早 %d 条 + 预览 %d 条；归档 pane %d 条"
        % (len(latest_flat), len(older), len(teaser_cards), len(arch_flat)))

    # ---- 4. 入库（best-effort） ----
    conn = pg_connect()
    all_items = []
    for sid in TODAY_SECTION_IDS:
        sec = find_section(doc, sid)
        for c in (parse_cards(sec) if sec else []):
            if not c.get("url"):
                continue
            all_items.append({"day": today_iso, "title": c["title"], "url": c["url"],
                              "summary": c["summary"], "source": c["source"],
                              "source_type": classify_source_type(c["source"]),
                              "section_key": sid})
    for c in archive_cards:
        if not c.get("url"):
            continue
        all_items.append({"day": derive_day(c["url"]) or today_iso, "title": c["title"],
                          "url": c["url"], "summary": c["summary"], "source": c["source"],
                          "source_type": classify_source_type(c["source"]),
                          "section_key": ARCHIVE_SECTION_ID})
    # ⚠️ 必须把 block_cards（mp/fund/money/games）也加入 all_items，
    #    否则 143 篇公众号爆款等分类分发用到了但没进 news_item 表 →
    #    永远不会出现在任何推荐榜（rank_builder 从 news_item 拉候选）。
    #    与第 851 行分类分发共用同一个 block_cards，去重靠 section_key。
    _BLOCK2SECT = {"mp": "mp", "fund": "fund", "money": "money", "games": "games"}
    for bkey, cards in block_cards.items():
        sk = _BLOCK2SECT.get(bkey, bkey)
        for c in cards:
            if not c.get("url"):
                continue
            all_items.append({"day": derive_day(c["url"]) or today_iso,
                              "title": c["title"], "url": c["url"],
                              "summary": c["summary"], "source": c["source"],
                              "source_type": classify_source_type(c["source"]),
                              "section_key": sk})
    if not args.dry_run:
        pg_ingest(conn, all_items)
    if conn is not None:
        conn.close()

    # attach_pv_calls: 在分类分发前，把 PG 里的 PV 挂到每张 card 上
    _pv_by_url = {}
    try:
        _pv_conn = pg_connect()
        if _pv_conn is not None:
            try:
                with _pv_conn.cursor() as _cur:
                    _sql = ('SELECT ni.url, SUM(ns.pv) FROM ' + SCHEMA +
                            '.news_stat ns JOIN ' + SCHEMA +
                            '.news_item ni ON ni.url_hash = ns.url_hash '
                            'GROUP BY ni.url HAVING SUM(ns.pv) > 0')
                    _cur.execute(_sql)
                    _pv_by_url = {u: int(pv or 0) for u, pv in _cur.fetchall()}
            finally:
                _pv_conn.close()
    except Exception as _exc:
        log("warn: PV 查询失败 %s，卡片不显示 pv" % type(_exc).__name__)
    for _att_target in (archive_cards, special_items):
        _attach_pv_to_cards(_att_target, None, _pv_by_url)
    for _b_cards in block_cards.values():
        _attach_pv_to_cards(_b_cards, None, _pv_by_url)

    # ---- 5. 渲染 ----
    now = datetime.datetime.now()
    # ---- 5.1 信息架构：按分类体系分发内容（2026-10-09 重构）----
    # 数据来源不变：archive_cards（归档区卡片）+ special_items（专题页）。
    # 只调整「归类与排序」，不改上游 HTML 解析、不改数据源。
    cat_buckets = {k: {} for k in CAT_KEYS}      # cat -> sub|None -> [cards]
    cat_unmatched = []
    cat_unmatched_meta = []   # F5 归类报表：未归类清单（URL + 标题 + 兜底去向）
    classify_errors = []      # F5 归类报表：单篇异常兜底清单（错误码 100001）
    _classified_urls = []     # 守恒基准：进入分类流程的文章 URL（含重复，后按去重计数）
    _put_seen_urls = set()    # 主主题唯一去重集（方案A 硬约束 1）
    _put_first = {}           # URL -> 首次归属 [cat, sub]，供重复项报表对照
    _put_dupes = []           # 重复归属清单（去重丢弃项，供报表抽检）
    _empty_url_puts = [0]     # 无 URL 卡片计数（仍入桶，须计入守恒基准）
    aggregate_meta = []        # 聚合页清单（matched_by="aggregate"）

    def _safe_classify(url, title, summary):
        """单篇归类容错（G4 §3.2.M4 异常路径 2 / 错误码 100001）。

        任一篇文章的归类异常都不得阻断整轮构建：异常时按纯前缀兜底
        归入默认 (cat, sub)，并在归类报表标记「异常兜底」供人工抽检。
        异常兜底篇仍正常参与计数，故守恒断言不受影响。
        """
        try:
            return classify_content(url, title, summary)
        except Exception as exc:                                # noqa: BLE001
            from taxonomy import Classification as _Cls
            _base = os.path.basename((url or "").split("?", 1)[0])
            if _base.startswith("fund-"):
                _cat, _sub = "research", "fund"
            elif _base.startswith("ai-news-"):
                _cat, _sub = "news", "daily"
            elif _base.startswith("mp-"):
                _cat, _sub = "insight", "wechat"
            else:
                _cat, _sub = "tools", None
            classify_errors.append({
                "url": url or "", "title": title or "",
                "err": "%s: %s" % (type(exc).__name__, exc),
                "fallback": (_cat, _sub)})
            log("WARN 归类异常兜底（100001）%s: %s" % (url, type(exc).__name__))
            return _Cls(primary=(_cat, _sub), matched=False,
                        matched_by="fallback-error", score=0)

    def _put(cat, sub, card):
        """把一个卡片放入 (cat, sub) 桶，并登记守恒基准 URL。

        ⚠️ 按 URL 全局去重（方案A 硬约束 1：**主主题唯一**）。
        上游同一篇文章可能同时出现在归档区（ainews）与 mp 区块——它们是
        不同解析批次产生的不同对象（`_seen_card` 用 `id()` 只挡得住同一
        对象），若不去重会被计入两个子类，导致「Σ 子分类计数 > 实际文章
        总数」而守恒断言（200001）必然失败，且读者会看到同文两处重复。
        先到先得：保留首次归属，重复的丢弃并登记，供报表抽检。
        """
        _u = card.get("url") or ""
        if _u:
            if _u in _put_seen_urls:
                _put_dupes.append({"url": _u, "cat": cat, "sub": sub,
                                   "kept": _put_first.get(_u)})
                return
            _put_seen_urls.add(_u)
            _put_first[_u] = [cat, sub]
            _classified_urls.append(_u)
        else:
            # 无 URL 卡片（解析残缺/特殊条目）仍入桶，故必须计入守恒基准，
            # 否则 Σsub_counts 会比基准多出这些条目 → 断言误报 200001。
            _empty_url_puts[0] += 1
        cat_buckets[cat].setdefault(sub, []).append(card)

        # 聚合页登记（matched_by="aggregate"，见 taxonomy.is_aggregate_page）：
        # 这类页面已按 insight/wechat 入桶并正常参与计数，但性质是
        # 「一期汇总多篇」的索引页，报表需单独成列便于内容侧核对。
        if card.get("_match_by") == "aggregate":
            aggregate_meta.append({"url": card.get("url", "") or "",
                                   "title": (card.get("title", "") or "")[:80],
                                   "bucket": "%s/%s" % (cat, sub if sub else "-")})

    # 归档卡片按 URL 前缀归类；derive_day 已在卡片上（render 前补齐）
    for c in arch_flat:
        cls = _safe_classify(c.get("url", ""), c.get("title", ""),
                             _classify_summary(c.get("url", ""), c.get("summary", "")))
        c["day"] = derive_day(c.get("url", ""))
        if not cls["matched"]:
            cat_unmatched.append(c.get("url", ""))
            cat_unmatched_meta.append({
                "url": c.get("url", ""), "title": c.get("title", ""),
                "src": "archive", "by": cls.get("matched_by"),
                "primary": (cls["cat"], cls["sub"])})
        # 主次主题附卡（G4 方案A）：primary 参与 _put 分桶；related 供相关区块
        c["related_topics"] = [r.key() for r in getattr(cls, "related", None) or []]
        c["_match_by"] = cls.get("matched_by")
        _put(cls["cat"], cls["sub"], c)

    # 今日卡片统一进资讯中心日报（时效性最强，不按文件名归类）
    for c in groups.get(today_iso, []):
        c["day"] = today_iso
        _put("news", "daily", c)

    # ⚠️ 第二个内容来源：block_cards（上游 index.html 的 mp/fund/money/games 区块）。
    # 归档区（ainews）只有 60 条，而站点实际有 235 个内容页 —— 绝大部分
    # 公众号长文与基金日报来自这里。漏掉它会导致分类严重不完整。
    # 按各区块语义直接归类（区块本身就是分类信号，比文件名更可靠）。
    # mp 区块走 classify_content（2026-10-13：新增 shopping/travel 分类后，
    # mp-* 文件名需要按主题分发，不能再硬映射 insight.wechat）。
    # 其余区块语义仍直接用分类信号（fund/money/games）。
    _BLOCK2CAT = {
        "fund": ("research", "fund"),        # 基金日报
        "money": ("research", "macro"),      # AI 赚钱 → 归研究（实战分析）
        "games": ("tools", None),             # 休闲游戏 → 工具
    }
    _seen_card = set()
    for c in arch_flat:
        _seen_card.add(id(c))
    for bkey, cards in block_cards.items():
        if bkey == "mp":
            for c in cards:
                if id(c) in _seen_card:
                    continue
                cls = _safe_classify(c.get("url", ""), c.get("title", ""),
                                     _classify_summary(c.get("url", ""), c.get("summary", "")))
                if not cls["matched"]:
                    cat_unmatched.append(c.get("url", ""))
                    cat_unmatched_meta.append({
                        "url": c.get("url", ""), "title": c.get("title", ""),
                        "src": "mp", "by": cls.get("matched_by"),
                        "primary": (cls["cat"], cls["sub"])})
                c["related_topics"] = [r.key() for r in getattr(cls, "related", None) or []]
                c["_match_by"] = cls.get("matched_by")
                c["day"] = derive_day(c.get("url", ""))
                _put(cls["cat"], cls["sub"], c)
            continue
        tgt = _BLOCK2CAT.get(bkey)
        if not tgt:
            continue
        ck, sk = tgt
        for c in cards:
            if id(c) in _seen_card:      # 同一条已在归档流里，避免重复
                continue
            c["day"] = derive_day(c.get("url", ""))
            _put(ck, sk, c)

    # 专题报告页（guoqing/dating/game等）归入对应分类
    for it in special_items:
        _c = {"url": it.get("url", ""), "title": it.get("name", ""),
              "summary": it.get("desc", ""), "chip": it.get("chip", ""),
              "source": "专题", "day": "", "url": it.get("url", "")}
        cls = _safe_classify(_c["url"], _c.get("title", ""),
                             _classify_summary(_c["url"], _c.get("summary", "")))
        if cls["cat"] == "tools":       # 专题已在工具/行业分类下，不重复进 tools 指南
            continue
        _c["related_topics"] = [r.key() for r in getattr(cls, "related", None) or []]
        _c["_match_by"] = cls.get("matched_by")
        _put(cls["cat"], cls["sub"], _c)

    # 组装为 {cat: [(sub, cards已排序), ...]}，子类别顺序按 CATEGORIES 声明
    cat_groups = {}
    for c in CATEGORIES:
        ck = c["key"]
        buckets = cat_buckets[ck]
        if not buckets:
            continue
        order = [s["key"] for s in (c["children"] or [])]
        seq = [k for k in order if k in buckets]
        seq += [k for k in buckets if k not in order]      # 未声明子类兜底
        cat_groups[ck] = [(k, sort_cards(buckets[k])) for k in seq]
        # sort_cards = 发布时间倒序 → 同日发布文件名倒序（见 taxonomy.sort_key）
        # 渲染层只做分页切片，因此分页顺序与此处排序严格一致。

    # 分类附加模块：签到 + 友情链接挂在工具站；专题报告挂行业动态
    cat_extra = {}
    cat_extra["tools"] = render_block(
        "toolkit", "效率工具与签到", "免费积分 / Token 收割 · 友情链接",
        # idpfx：同一页面在「工具与签到」分区还会再渲染一份签到，必须加前缀
        # 避免重复 id —— 否则 DOM 中第二份的元素绑不到事件，点了毫无反应
        render_checkin(cfg["sites"], None, "cat-") +
        ('<div class="v2-block-head"><h2 class="v2-h2">友情链接</h2>'
         f'<span class="v2-cnt">我的个人项目 · 共 {len(cfg["links"])} 个</span></div>'
         + render_links(cfg["links"])))
    if blocks.get("special"):
        cat_extra["industry"] = render_block(
            "special", "专题报告", "深度分析 · 持续更新", blocks["special"], "cat-")

    log("分类分发：" + " ".join(
        "%s=%d" % (k, sum(len(v) for _sk, v in gs))
        for k, gs in cat_groups.items())
        + (" | 未归类 %d" % len(cat_unmatched) if cat_unmatched else ""))

    # ---- 5.2 计数聚合 + 守恒断言（G4 §3.2.M4，2026-10-15 新增）----
    # 口径（方案A 硬约束 5）：仅统计 primary（唯一主主题）参与计数；
    # related 只进相关区块展示、**绝不参与计数** ——
    # 这正是「子分类计数之和 = 实际文章总数」得以成立的前提。
    # 守恒基准 actual_article_total = 进入分类流程的文章总数（按 URL 去重）。
    #   ⚠️ 与「文件系统文章总数」刻意区分：分类流程额外含上游卡片流里的外链文章
    #   （公众号外链，本地无对应文件），且不含未被上游 index.html 收录的孤立页。
    #   断言目的是检测**归类环节自身**的漏计 / 重复计数，故必须以流程输入为基准；
    #   文件系统口径仅作报表参考，不参与断言（否则必然失败，见 G4 §3.2.M4 偏差处理）。
    sub_counts = {}          # (cat, sub) -> n
    cat_counts = {}          # cat -> n
    articles_by_sub = {}     # (cat, sub) -> [cards]（已按时间倒序，与首页 pane 同源）
    related_map = {}         # (cat, sub) -> [(rcat, rsub), ...] 去重上限 5
    for _ck, _groups in cat_groups.items():
        _cat_n = 0
        for _sk, _cards in _groups:
            _key = (_ck, _sk)
            sub_counts[_key] = len(_cards)
            articles_by_sub[_key] = _cards
            _cat_n += len(_cards)
            _rel = []
            for _c in _cards:
                for _r in (_c.get("related_topics") or []):
                    if _r != _key and _r not in _rel:
                        _rel.append(_r)
            if _rel:
                related_map[_key] = _rel[:5]
        cat_counts[_ck] = _cat_n

    # 守恒基准 = 唯一非空 URL 数（_put 内已去重） + 无 URL 卡片数
    actual_article_total = len(_classified_urls) + _empty_url_puts[0]
    _sum_sub = sum(sub_counts.values())
    _conservation_ok = (_sum_sub == actual_article_total)
    log("计数聚合（M4）：Σ子分类计数=%d  实际文章总数=%d  子类数=%d  守恒=%s"
        % (_sum_sub, actual_article_total, len(sub_counts),
           "PASS" if _conservation_ok else "FAIL")
        + (" | 去重丢弃 %d" % len(_put_dupes) if _put_dupes else "")
        + (" | 无URL %d" % _empty_url_puts[0] if _empty_url_puts[0] else ""))
    if aggregate_meta:
        log("聚合页（aggregate，一期汇总多篇、非单一主题）%d 篇：%s"
            % (len(aggregate_meta),
               " ".join(a["title"][:22] for a in aggregate_meta[:8])))

    # F5 归类报表（build-reports/，站点根之外，不对外）
    # 聚合页（matched_by="aggregate"）单独成列：它们已按 insight/wechat 归类，
    # 但性质是「一期汇总多篇」的索引页，混在 unmatched 里看不出全貌。
    write_cat_report({
        "built_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "actual_article_total": actual_article_total,
        "sum_sub_counts": _sum_sub,
        "conservation_ok": _conservation_ok,
        "deviation": _sum_sub - actual_article_total,
        "aggregate_pages": aggregate_meta,
        "aggregate_total": len(aggregate_meta),
        "sub_counts": {"%s/%s" % (c, s if s is not None else "-"): n
                       for (c, s), n in sorted(sub_counts.items(), key=lambda kv: -kv[1])},
        "cat_counts": dict(sorted(cat_counts.items(), key=lambda kv: -kv[1])),
        "related_map": {"%s/%s" % (c, s if s is not None else "-"):
                        [[rc, rs] for rc, rs in v]
                        for (c, s), v in sorted(related_map.items())},
        "unmatched": [dict(u, primary=(u["primary"][0], u["primary"][1]))
                      for u in cat_unmatched_meta],
        "duplicate_puts": _put_dupes,
        "empty_url_puts": _empty_url_puts[0],
        "classify_errors": classify_errors,
    }, dry_run=args.dry_run)

    if not _conservation_ok:
        log("ERROR 守恒断言失败（200001）：Σ子分类计数=%d ≠ 实际文章总数=%d，偏差 %+d"
            % (_sum_sub, actual_article_total, _sum_sub - actual_article_total))
        if not args.dry_run:
            log("ERROR 本轮不落盘，保留上一版产物（N2 / C5）；"
                "未归类与异常清单见 build-reports/cat-report.json")
            return 5
        log("WARN dry-run 模式：仅诊断不阻断，继续渲染以便比对")

    # ---- 6. 推荐榜（2026-10-10新增）----
    # 独立于主构建流程：榜单失败绝不能拖垮整站（首页不白屏是 C5铁律）。
    # 但**权重非法必须让构建失败**（错榜单比没榜单危险），故只吞异常不吞 WeightError。
    rank_payloads, rank_meta = {}, []
    try:
        import rank_builder
        _cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "web", "rank_config.json")
        _boards = rank_builder.load_board_config(_cfg)
        rank_meta = [{"key": b["key"], "title": b["title"]} for b in _boards]
        # 复用已建立的连接会与后面的写库时序冲突，这里新开一条短连接
        _rconn = pg_connect()
        try:
            rank_payloads, _r, _d = rank_builder.build_all(_rconn, SCHEMA, _cfg)
        finally:
            if _rconn is not None:
                _rconn.close()
        log("推荐榜：%d 个榜单 %s"
            % (len(rank_payloads),
               " ".join("%s=%d" % (k, len((v or {}).get("items") or []))
                        for k, v in rank_payloads.items())))
    except rank_engine.WeightError as exc:
        # 权重配错 → 显式失败。宁可站点停在上一版，也不发布错误排名。
        log("ERROR 推荐榜权重非法：%s —— 本轮构建中止" % exc)
        return 4
    except Exception as exc:                                    # noqa: BLE001
        log("WARN 推荐榜计算失败 %s: %s —— 榜单降级为占位（不影响整站）"
            % (type(exc).__name__, exc))
        rank_payloads, rank_meta = {}, []

    # 首屏数据落静态 JSON（tab 切换的兜底源；服务端HTML 仍是主路径）
    if rank_payloads:
        try:
            _data_dir = os.path.join(OUT_DIR, "data")
            if not args.dry_run:
                os.makedirs(_data_dir, exist_ok=True)
                _tmpj = os.path.join(_data_dir, ".rank.json.tmp")
                with open(_tmpj, "w", encoding="utf-8") as fh:
                    json.dump(rank_payloads, fh, ensure_ascii=False, separators=(",", ":"))
                os.replace(_tmpj, os.path.join(_data_dir, "rank.json"))
            log("推荐榜 JSON：%d 榜" % len(rank_payloads))
        except Exception as exc:                                # noqa: BLE001
            log("WARN 写 rank.json 失败 %s: %s（不影响页面）"
                % (type(exc).__name__, exc))

    ctx = {
        "cat_groups": cat_groups,
        "cat_extra": cat_extra,
        "archive_items": arch_flat,
        "date_cn": f"{now.year}年{now.month}月{now.day}日",
        "built_at": now.strftime("%m-%d %H:%M"),
        "build_ver": now.strftime("%Y%m%d%H%M"),
        "stats": [
            (len(groups.get(today_iso, [])), "今日要闻"),
            (len(arch_flat), "归档条目"),
            (len(block_cards.get("mp", [])), "公众号长文"),
            (len(block_cards.get("fund", [])), "基金日报"),
        ],
        "timeline_html": timeline_html,
        "archive_html": archive_html,
        "archive_intro_html": (f'<p class="v2-intro">{esc(archive_intro)}</p>'
                               if archive_intro else ""),
        "blocks": blocks,
        "diy_html": render_diy_hero() + render_diy_all(),
        "sites": cfg["sites"],
        "links": cfg["links"],
        "rank_payloads": rank_payloads,
        "rank_boards_meta": rank_meta,
    }
    out_html = render_page(ctx)
    log(f"渲染完成：{len(out_html)}B")

    if args.dry_run:
        sys.stdout.write(out_html)
        return 0

    # ---- 5.5 同步内容子页 ----
    # 卡片链接指向 /web/xxx.html，这些子页只存在于上游目录；
    # 不复制则新站全部内容链接 404（旧版遗留缺陷）。
    sync_subpages(UPSTREAM_DIR, OUT_DIR, dry_run=args.dry_run)

    # ---- 5.5b 同步会冲掉本站已注入的主题层，必须立即补注入 ----
    # 否则存在「已覆盖 / 未注入」窗口（最长 10min，取决于 timer 周期），
    # 期间子页无返回栏与 FAB，QA I1 判据会误报 tb0/fab0。
    _ensure_subpage_theme(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.5c 注入 PV 徽章（详情页显示阅读量）----
    inject_pv_badges(OUT_DIR, dry_run=args.dry_run)
    inject_archive_banners(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.6 同步站点静态资源（自愈，防漏跑 deploy.sh 的 cp 步骤） ----
    sync_static_assets(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.7 重建全局搜索索引（发布即更新；失败不阻断主流程，保留上一版）----
    try:
        import subprocess
        sx = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "build_search_index.py")
        r = subprocess.run([sys.executable, sx], capture_output=True,
                           text=True, timeout=300)
        tail = (r.stdout or "").strip().splitlines()
        log("搜索索引：" + (tail[-1].strip() if tail else "无输出"))
        if r.returncode != 0:
            log("warn: 搜索索引重建返回 %s：%s"
                % (r.returncode, (r.stderr or "").strip()[:200]))
    except Exception as exc:                                # noqa: BLE001
        # 失败不阻断：search-index.json 保留上一版，站点仍可用
        log("warn: 搜索索引重建失败（%s）——保留上一版" % type(exc).__name__)

    # ---- 6. 原子写（备份放状态目录，禁止落 Web 根 —— QA 高危 D16）----
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(STATE_DIR, exist_ok=True)
    prev = os.path.join(OUT_DIR, "index.html")
    if os.path.exists(prev):
        try:
            with io.open(prev, encoding="utf-8") as fh:
                prev_data = fh.read()
            with io.open(os.path.join(STATE_DIR, "index.html.prev"), "w", encoding="utf-8") as fh:
                fh.write(prev_data)
        except OSError:
            pass
    tmp = prev + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as fh:
        fh.write(out_html)
    os.replace(tmp, prev)
    log(f"写出 {prev}")

    # ---- 7. SEO fixup（P1-2/P1-3/P3-1 2026-10-15）：canonical/og/JSON-LD + sitemap 全量 ----
    if not args.dry_run:
        try:
            import seo_fixup
            st = seo_fixup.run(OUT_DIR)
            log("SEO fixup：%d 页扫描 / %d 页注入 / sitemap %d 条"
                % (st["pages"], st["patched"], st["sitemap_urls"]))
        except Exception as exc:                            # noqa: BLE001
            log("warn: SEO fixup 失败（%s）——保留上一版标签" % type(exc).__name__)

    return 0


if __name__ == "__main__":
    sys.exit(main())
