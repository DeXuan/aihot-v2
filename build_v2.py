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
import time
import datetime
import fcntl


# ── 构建健康度（2026-11-18）──────────────────────────────────────────
# 动机：此前只有 journal 文本，构建变慢 / 产物膨胀 / 告警增多都发现不了趋势。
# 每次正式构建写 build-reports/health.json + health-history.jsonl（保留 60 条），
# 记录分阶段耗时、产物体积、告警数。失败不阻断主流程。
_HEALTH = {"phases": [], "t0": 0.0, "last": 0.0, "warnings": 0}


def _mark(name: str) -> None:
    """标记一个阶段的结束点，累计到 _HEALTH。"""
    now = time.time()
    if not _HEALTH["t0"]:
        _HEALTH["t0"] = _HEALTH["last"] = now
        return
    _HEALTH["phases"].append({"name": name,
                              "seconds": round(now - _HEALTH["last"], 2)})
    _HEALTH["last"] = now


def _write_health(out_dir: str, dry_run: bool = False) -> None:
    if dry_run or not _HEALTH["t0"]:
        return
    now = time.time()
    phases = list(_HEALTH["phases"])
    phases.append({"name": "其余收尾", "seconds": round(now - _HEALTH["last"], 2)})
    arts = {}
    for rel in ("index.html", "ai-apps.html", "data/search-index.json",
                "data/ai-apps.json", "data/rank.json", "data/stats.json",
                "sitemap.xml"):
        try:
            arts[rel] = os.path.getsize(os.path.join(out_dir, rel))
        except OSError:
            pass
    rec = {
        "built_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_seconds": round(now - _HEALTH["t0"], 2),
        "phases": phases,
        "artifacts": arts,
        "warnings": _HEALTH["warnings"],
        "python": sys.version.split()[0],
    }
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build-reports")
    try:
        os.makedirs(base, exist_ok=True)
        tmp = os.path.join(base, "health.json.tmp")
        with io.open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(base, "health.json"))
        hp = os.path.join(base, "health-history.jsonl")
        try:
            with io.open(hp, encoding="utf-8") as fh:
                hist = fh.read().strip().splitlines()
        except OSError:
            hist = []
        hist.append(json.dumps(rec, ensure_ascii=False))
        with io.open(hp, "w", encoding="utf-8") as fh:
            fh.write("\n".join(hist[-60:]) + "\n")
        log("健康度：%.1fs / %d 阶段 / 告警 %d → build-reports/health.json"
            % (rec["total_seconds"], len(phases), rec["warnings"]))
    except OSError as exc:                                  # noqa: BLE001
        log("warn: 健康度写出失败（%s）" % type(exc).__name__)


from taxonomy import (CATEGORIES, CAT_KEYS, CAT_MAP, classify_content,
                      sort_cards)
from renderers import (
    EXPIRING_RE, SITE_NAME, SITE_SUB, NEW_SITE_URL, OLD_SITE_URL, RECENT_DAYS_IN_TIMELINE, CSS_HREF, JS_SRC, THEME_BOOT, HREF_REWRITE, MORE_BLOCKS, esc, rewrite_anchor, _link_attrs, render_card, render_day_group, render_flat_grid, render_block_head, render_block, render_links, render_checkin, render_page,
)
# 推荐榜打分引擎：构建期依赖。rank_* 都在 tools/ 下，sys.path 需先追加 tools/。
# 顺序：先把项目根加入 sys.path（renderers 依赖），再把 tools/ 加入（rank_render 依赖）。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import rank_engine  # noqa: E402
from build_v2.parse import (UPSTREAM_ROOT_PREFIX, FRIENDLINK_IP_REWRITE,
                          read_file, clean, find_section, parse_cards,
                          section_intro, _file_summary)
from build_v2.assets import STATIC_ASSETS, MERGED_MP_CARDS, _TITLE_OF_URL, ARCHIVED_MP_TITLES, ARCHIVED_MP_URLS, _attach_pv_to_cards, inject_archive_banners, inject_pv_badges, sync_static_assets, sync_v2_only_subpages, write_cat_report, sync_subpages, _ensure_subpage_theme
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

# 主流程执行顺序（与下方注释编号一一对应，便于快速定位）：
#   1 上游 → 2 解析 → 3 时间线分组 → 4 入库 → 5 渲染
#   → 5.1 信息架构分发 → 5.2 计数聚合+守恒断言 → 5.3 推荐榜
#   → 5.5 同步内容子页 → 5.5c PV 徽章 → 5.6 站点静态资源 → 5.6b 主题层注入
#   → 5.7 搜索索引 → 6 原子写 → 7 SEO fixup → 8 gzip 预压缩
#
# ⚠️ 注意 5.6 必须在 5.6b 之前（#460-7）：STATIC_ASSETS 会以无注入真源
#    覆盖产物，注入层必须收口在其后，否则每轮构建都被冲掉。
# ── 构建互斥锁（R1，2026-11-30）──────────────────────────────────────
# 背景：2026-11-30 00:05 调度构建与另一条并行流水线在 9 分钟内互相覆盖
# docroot 产物（00:05 cats 空壳 1.26MB，00:14 被覆盖为 1.57MB）。本锁保证
# 任意时刻至多一个构建进程写 docroot：flock 排他锁，持锁贯穿整个构建，
# 进程退出（含异常 / SIGKILL）由内核自动释放，无死锁残留。
# systemd 层兜底见 drop-in zz-r1-build-lock.conf；机制说明 RUNBOOK §7.6。
BUILD_LOCK_PATH = "/var/lock/aihot-build.lock"
BUILD_LOCK_WAIT_S = 480        # 锁被占用时最长排队等待 8 分钟（< TimeoutStartSec 900s）
BUILD_LOCK_POLL_S = 5          # 每 5 秒重试抢锁一次
BUILD_LOCK_TIMEOUT_EXIT = 3    # 排队超时退出码（非零 → ExecStartPost/QA/guard 全不跑）


def _acquire_build_lock():
    """抢构建互斥锁；成功返回锁 fd（调用方负责 _release_build_lock），排队超时返回 None。

    行为：非阻塞抢锁，失败则每 5 秒重试、最长等 480 秒（选等待而非立即
    放弃：调度构建代表上游/PG 有新数据，快速放弃会整轮丢失更新；480s
    覆盖一次正常构建的时长，且 < systemd TimeoutStartSec=900，不会被先杀）。
    --dry-run / --check 不写 docroot，不经过本锁（分派见 __main__）。
    """
    fd = os.open(BUILD_LOCK_PATH, os.O_RDWR | os.O_CREAT, 0o644)
    deadline = time.time() + BUILD_LOCK_WAIT_S
    waited = False
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() >= deadline:
                os.close(fd)
                return None
            if not waited:
                log("[build-lock] %s 被其他构建占用，最长等待 %ds（排障：fuser -v %s）"
                    % (BUILD_LOCK_PATH, BUILD_LOCK_WAIT_S, BUILD_LOCK_PATH))
                waited = True
            time.sleep(BUILD_LOCK_POLL_S)
    # 持锁痕迹，仅诊断线索（释放后残留，判活以 journal / fuser 为准）
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        os.truncate(fd, 0)
        os.write(fd, ("locked pid=%d at %s cmd=%s\n"
                      % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S"),
                         " ".join(sys.argv[:4]))).encode("utf-8"))
        os.fsync(fd)
    except OSError:
        pass
    return fd


def _release_build_lock(fd) -> None:
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="渲染到 stdout，不写文件不写库")
    ap.add_argument("--check", action="store_true", help="仅检查上游完整性与 PG 连通性")
    args = ap.parse_args()

    # 健康度计时起点 + 告警计数（包装 log，统计 warn/ERROR 行数）
    global log
    _orig_log = log
    _HEALTH["t0"] = _HEALTH["last"] = time.time()

    def _logged(msg: str) -> None:
        low = msg.lstrip().lower()
        if low.startswith("warn") or low.startswith("error"):
            _HEALTH["warnings"] += 1
        _orig_log(msg)

    log = _logged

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
    _mark("解析上游")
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

        # 首访瘦身（2026-10-17 P0-C）：mp 块常超 800 张卡、纯 DOM 512KB，
        # 默认隐藏的 more pane 里也全量直出。改为前 MP_FOLD_KEEP 张完整卡
        # + 剩余进 <details> 折叠的轻量标题列表（每条约 90B vs 完整卡 411B）。
        _MP_FOLD_KEEP = 36
        _mp_cards = block_cards["mp"]
        _mp_vis, _mp_fold = _mp_cards[:_MP_FOLD_KEEP], _mp_cards[_MP_FOLD_KEEP:]
        _mp_html = '<div class="v2-grid">' + "".join(render_card(c) for c in _mp_vis) + '</div>'
        if _mp_fold:
            _items = []
            for _c in _mp_fold:
                _u = _c.get("url")
                if not _u:
                    continue
                _t = _c.get("title") or _u
                _ch = _c.get("chip") or ""
                _d = _c.get("day") or ""
                _dd = _d[5:] if len(_d) >= 7 else _d
                _badge = f'<span class="v2-fold-chip">{esc(_ch)}</span>' if _ch else ""
                _date = f'<span class="v2-fold-date">{esc(_dd)}</span>' if _dd else ""
                _items.append(
                    f'<li class="v2-fold-item"><a href="{esc(_u)}"{_link_attrs(_u)}>'
                    f'{_badge}{_date}{esc(_t)}</a></li>')
            _mp_html += (
                f'<details class="v2-fold" id="mp-fold">'
                f'<summary>展开全部 {len(_mp_fold)} 篇公众号文章<span class="v2-fold-cnt">'
                f'{len(_mp_fold)}</span></summary>'
                f'<ul class="v2-fold-list">' + "".join(_items) + '</ul></details>')
        blocks["mp"] = _head + _mp_html
        log(f"  融合长文注入 mp: +{len(_merged)} → 共 {len(block_cards['mp'])} 张卡"
            f"（折叠 {len(_mp_fold)} 张）")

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
    # P0-2 收尾（2026-10-18）：mp 区块已从 more pane 去重（迁至 cats #insight-wechat），
    # teaser 不再拉 mp 卡——否则提示「完整列表请切换更多分区」对 mp 卡不成立（死承诺）。
    teaser_cards = []
    for key in ("fund", "money", "games"):
        teaser_cards.extend(block_cards.get(key, [])[:TEASER_PER_BLOCK])
    if teaser_cards:
        timeline_html += ('<section class="v2-block" id="teaser">'
                          + render_block_head("更多内容", "基金 / AI 赚钱 / 游戏 精选")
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
    # 首访瘦身（2026-10-17 #452）：archive pane 此前 1106 张完整卡全量直出
    # （约 565KB raw，占首页 65%）。改为前 ARCHIVE_FOLD_KEEP 张完整卡 +
    # 剩余进 <details> 折叠的轻量标题列表（复用 mp 折叠模式，每条约 90B）。
    # 归档 pane 聚合全站内容（2026-10-18 #460-3）：ainews 区 10-17 起因上游
    # 日报/周报文件被删而崩塌至 3 条，「全量归档」名不副实。改为聚合
    # ainews + mp/fund/money/games 块卡 + 专题页 + 今日卡（URL 去重、日期倒序），
    # 兑现「全部内容按时间倒序平铺」的产品承诺。
    _seen_arch_url = set()
    archive_all = []
    for _src in (list(archive_cards)
                 + [c for _cards in block_cards.values() for c in _cards]
                 + list(special_items or [])
                 + list(groups.get(today_iso, []))):
        _u = _src.get("url")
        if not _u or _u in _seen_arch_url:
            continue
        _seen_arch_url.add(_u)
        _cc = dict(_src)
        _cc["title"] = _cc.get("title") or _cc.get("name") or _u
        _cc["summary"] = _cc.get("summary") or _cc.get("desc") or ""
        _cc["chip"] = _cc.get("chip") or "专题"
        _cc["day"] = _cc.get("day") or derive_day(_u)
        archive_all.append(_cc)
    archive_all.sort(key=lambda c: c.get("day") or "", reverse=True)
    _ARCHIVE_FOLD_KEEP = 60
    _arch_vis, _arch_fold = archive_all[:_ARCHIVE_FOLD_KEEP], archive_all[_ARCHIVE_FOLD_KEEP:]
    archive_more_payload = []
    archive_html = '<div class="v2-grid">' + "".join(render_card(c) for c in _arch_vis) + '</div>'
    if _arch_fold:
        # 2026-10-31 首屏瘦身（B 期）：折叠区此前把 %d 条完整 <li> 内联进 index.html，
        # 占首页 gzip 的 37%（133KB/361KB），而折叠区默认关闭、2147 条链接又 100%
        # 与页面其它区块重复。改为构建期写 data/archive-more.json，首次展开时才 fetch
        # 并渲染。索引与可点入口不丢：搜索仍走 search-index.json，展开后列表完全一致。
        _a_items = []
        for _c in _arch_fold:
            _u = _c.get("url")
            if not _u:
                continue
            _d = _c.get("day") or ""
            _a_items.append({
                "url": _u,
                "title": _c.get("title") or _u,
                "chip": _c.get("chip") or "",
                "day": _d[5:] if len(_d) >= 7 else _d,
                "newtab": "1" in _link_attrs(_u),
            })
        archive_more_payload = _a_items
        archive_html += (
            f'<details class="v2-fold" id="archive-fold" data-more-src="/web/data/archive-more.json">'
            f'<summary>展开全部 {len(_arch_fold)} 条归档<span class="v2-fold-cnt">'
            f'{len(_arch_fold)}</span></summary>'
            f'<ul class="v2-fold-list" id="archive-fold-list" aria-live="polite">'
            f'<li class="v2-fold-loading">展开后加载…</li></ul></details>')
    log("归档 pane：聚合全站 %d 条（ainews %d + 块卡 + 专题 + 今日），前 %d 张完整卡 + 折叠 %d 条"
        % (len(archive_all), len(archive_cards), _ARCHIVE_FOLD_KEEP, len(_arch_fold)))
    log("时间线：今日 1 组 + 最近归档 %d 条 + 更早 %d 条 + 预览 %d 条；归档 pane 聚合 %d 条"
        % (len(latest_flat), len(older), len(teaser_cards), len(archive_all)))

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

    # ---- 5.3 推荐榜（2026-10-10新增）----
    # 注：本步执行在 5.1/5.2 之后、5.5 之前；历史上误编为「6」，与
    #     末尾「6. 原子写」撞号，此处更正为 5.3 以对齐真实执行顺序。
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

    # ---- 5.3b 外部热点第 5 块（F3 2026-11-30）----
    # 数据在 build_hot_external.py：HN + HelloGitHub 官方 API，统一契约
    # {source,title,url,score,fetchedAt}，60 分钟缓存 + 拉取失败沿用上次并标
    # stale（DailyHotApi 缓存免责思路）。独立产物 data/hot-external.json，
    # 上面的 rank.json 仍是四榜（F5 契约不变）；这里只把榜单投影并入渲染
    # payloads，让 rank_render 原样多渲染一个 data-rank-board 块 + tab。
    # C5 铁律：外部源故障绝不拖垮整站 —— 任何异常只跳过第 5 块。
    try:
        import build_hot_external                              # noqa: PLC0415
        _ext_payload, _ext_status = build_hot_external.refresh(
            OUT_DIR, version=now.strftime("%Y%m%d%H%M"),
            dry_run=args.dry_run, log=log)
        _ext_board = (build_hot_external.load_board(OUT_DIR)
                      or (_ext_payload or {}).get("board"))  # dry-run 无落盘时用内存投影
        if _ext_board:
            rank_payloads[_ext_board["key"]] = _ext_board
            rank_meta = (rank_meta or []) + [
                {"key": _ext_board["key"],
                 "title": _ext_board.get("title") or "外部热点"}]
        log("外部热点：status=%s fetchedAt=%s board_items=%d（含上述 JSON 落盘）"
            % (_ext_status, (_ext_payload or {}).get("fetchedAt") or "-",
               len((_ext_board or {}).get("items") or [])))
    except Exception as exc:                                    # noqa: BLE001
        log("WARN 外部热点构建失败 %s: %s —— 第 5 块跳过（不影响整站）"
            % (type(exc).__name__, exc))

    ctx = {
        "cat_groups": cat_groups,
        "cat_extra": cat_extra,
        "archive_items": archive_all,
        "archive_more_payload": archive_more_payload,
        "date_cn": f"{now.year}年{now.month}月{now.day}日",
        "built_at": now.strftime("%m-%d %H:%M"),
        "build_ver": now.strftime("%Y%m%d%H%M"),
        "stats": [
            (len(groups.get(today_iso, [])), "今日要闻"),
            (len(archive_all), "归档条目"),
            (len(block_cards.get("mp", [])), "公众号长文"),
            (len(block_cards.get("fund", [])), "基金日报"),
        ],
        "timeline_html": timeline_html,
        "archive_html": archive_html,
        "archive_intro_html": (
            '<p class="v2-intro">全站内容按时间倒序平铺：AI 新闻月报、公众号长文、'
            '基金日报、AI 赚钱案例与专题报告'
            + ('；前 %d 篇完整展示，其余 %d 篇以轻量列表折叠，点击即读。'
               % (_ARCHIVE_FOLD_KEEP, len(_arch_fold)) if _arch_fold else '。')),
        "blocks": blocks,
        "diy_html": render_diy_hero() + render_diy_all(),
        "sites": cfg["sites"],
        "links": cfg["links"],
        "rank_payloads": rank_payloads,
        "rank_boards_meta": rank_meta,
    }
    out_html = render_page(ctx)
    log(f"渲染完成：{len(out_html)}B")
    _mark("渲染首页")

    if args.dry_run:
        sys.stdout.write(out_html)
        return 0

    # ---- 5.5 同步内容子页 ----
    # 卡片链接指向 /web/xxx.html，这些子页只存在于上游目录；
    # 不复制则新站全部内容链接 404（旧版遗留缺陷）。
    sync_subpages(UPSTREAM_DIR, OUT_DIR, dry_run=args.dry_run)

    # ---- 5.5a 同步 v2 独有融合长文（2026-10-21 新增）----
    # 这 8 篇 mp-20261014-*-guide 上游不存在，sync_subpages() 不覆盖它们，
    # 导致真源 web/ 的修改永远进不了产物（双11 内容更新丢失的真因），
    # 且 PV 徽章幂等失效时每轮叠加一层（累积 489 个）。
    # 必须放在 inject_pv_badges 之前：先同步干净真源，再注入徽章。
    sync_v2_only_subpages(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.5c 注入 PV 徽章（详情页显示阅读量）----
    inject_pv_badges(OUT_DIR, dry_run=args.dry_run)
    inject_archive_banners(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.6 同步站点静态资源（自愈，防漏跑 deploy.sh 的 cp 步骤） ----
    sync_static_assets(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.6b 主题层注入必须放在静态同步之后（#460-7）----
    # STATIC_ASSETS 含 web/bookmarks.html，5.6 会以无注入真源覆盖产物；
    # 若注入仍在 5.6 之前，bookmarks 的主题层/FAB 每轮构建都被冲掉，
    # 只能靠 aihot-theme-inject.timer 最长 10min 后补，期间 QA I1
    # 抽到该页即误报 tb0/fab0。置于此后成为全部 HTML 的注入收口。
    _ensure_subpage_theme(OUT_DIR, dry_run=args.dry_run)

    # ---- 5.6c 字号下限规范化（2026-10-20）----
    # 上游同步来的 mp/老报告页自带 font-size:10~11.5px 与 .75~.86em 相对单位，
    # 每次构建 sync_subpages() 覆盖产物后这些页级修复必被冲掉；注入层只能兜
    # code/kbd 等标签，故在此统一规范化一次（幂等，失败不阻断构建）。
    if not args.dry_run:
        try:
            import subprocess as _sp
            _nf = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "tools", "normalize_font_size.py")
            if os.path.isfile(_nf):
                _r = _sp.run([sys.executable, _nf, OUT_DIR],
                             capture_output=True, text=True, timeout=180)
                _tail = (_r.stdout or "").strip().splitlines()
                log("字号规范化：" + (_tail[-1] if _tail else "无输出"))
            else:
                log("warn: 找不到 tools/normalize_font_size.py，跳过字号规范化")
        except Exception as exc:                            # noqa: BLE001
            log("warn: 字号规范化失败（%s），不阻断构建" % type(exc).__name__)

    # ---- 5.6d 强制全量重注入（2026-10-20）----
    # 5.6b 非 force 注入对「已有 MARK 且组件齐全」的页会 skip，导致这些页
    # 保留历史旧注入层（缺热区/深色表格兜底等新规则）。这里在构建末段再
    # 强制全量重注入一次，保证产物注入层与当前 patcher 源码严格一致。
    if not args.dry_run:
        try:
            _ensure_subpage_theme(OUT_DIR, dry_run=False, force=True)
        except Exception as exc:                        # noqa: BLE001
            log('warn: 强制重注入失败（%s），不阻断构建' % type(exc).__name__)

    # ---- 5.6e 二次字号规范化（2026-10-20）----
    # 5.6d 的 force 全量重注入会重写所有页面的注入层；若某些页在 5.6c 之后被
    # 重写回上游原始样式，字号会回退。这里在注入完成后再规范化一次（幂等），
    # 确保「注入层最新 + 字号 >= 12px」两个不变量同时成立于最终产物。
    if not args.dry_run:
        try:
            import subprocess as _sp2
            _nf2 = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "tools", "normalize_font_size.py")
            if os.path.isfile(_nf2):
                _r2 = _sp2.run([sys.executable, "-B", _nf2, OUT_DIR],
                               capture_output=True, text=True, timeout=300)
                _t2 = (_r2.stdout or "").strip().splitlines()
                log("字号规范化(终):" + (_t2[-1] if _t2 else "无输出"))
        except Exception as exc:                            # noqa: BLE001
            log("warn: 二次字号规范化失败（%s），不阻断构建" % type(exc).__name__)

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

    # ---- 6.5 归档折叠区数据外置（2026-10-31 B 期首屏瘦身）----
    # 折叠列表默认关闭，但此前 2147 条 <li> 内联在 index.html 里，占首页 gzip 的 37%。
    # 改写到 data/archive-more.json，由 aihot-v2.js 首次展开时 fetch（带超时与失败降级）。
    # 失败不阻断：页面仍可用，只是折叠区提示加载失败。
    try:
        import json as _json
        _am_path = os.path.join(OUT_DIR, "data", "archive-more.json")
        os.makedirs(os.path.dirname(_am_path), exist_ok=True)
        _am_tmp = _am_path + ".tmp"
        _am = {"count": len(archive_more_payload),
               "built_at": now.strftime("%Y-%m-%d %H:%M"),
               "items": archive_more_payload}
        with io.open(_am_tmp, "w", encoding="utf-8") as fh:
            fh.write(_json.dumps(_am, ensure_ascii=False, separators=(",", ":")))
        os.replace(_am_tmp, _am_path)
        log("归档折叠数据：%d 条 → data/archive-more.json (%.0fKB)"
            % (len(archive_more_payload), os.path.getsize(_am_path) / 1024.0))
    except Exception as exc:                                # noqa: BLE001
        log("warn: 归档折叠数据写出失败（%s）——折叠区将显示加载失败" % type(exc).__name__)

    # ---- 6.6 AI 应用全景目录页（2026-11-18）----
    # 首页 #server-diy-apps 是 9 类 61 个「站内可直达应用」的浏览入口；
    # 本页承载「全专栏视角」的 13 类全景：额外收录散在专栏文章区的 AI 编程工具、
    # 模型网关、Agent 平台、模型与视觉服务，以及仅被提及的第三方应用，并把
    # 14 个聚合壳折叠、同源识别（中英双名/同名/同品牌）、原文数字矛盾一并写明。
    # 位置：6.5 之后、7(SEO) 之前 —— 让 seo_fixup 补 JSON-LD 并把本页纳入 sitemap
    # （_pages() 只扫顶层，本页在顶层可收录）；patch_related / topic_classify /
    # section_pages 均已把 ai-apps 加入 SKIP，避免被当成文章注入推荐或归档。
    if not args.dry_run:
        try:
            from build_v2.ai_apps import (render_page as _render_ai_apps,
                                          all_cats as _all_cats, SHELLS as _AI_SHELLS,
                                          write_json as _write_ai_apps_json)
            from build_v2.render import DIY_APP_CATS as _HOME_CATS, DIY_ARTICLES as _DA
            # 漂移守卫：首页每个站内 AI 应用都必须出现在全景目录，否则说明新增
            # 应用只改了首页、漏改目录（NeuroVerse 上线时正是这种情形）。
            # 口径：主表 CATS 的站内 URL + 附表 A 折叠壳链接 + 「AI互动」chip
            # （后者自动纳入，不属首页 9 类，但同样是站内 AI 应用）。
            _home_urls = {u for c in _HOME_CATS for u in c["apps"]}
            _home_urls |= {a["url"] for a in _DA
                           if a.get("chip") == "AI互动" and a.get("url")}
            _cats = _all_cats()
            _page_urls = {u for c in _cats for (_n, u, _f) in c["apps"] if u}
            _page_urls |= {s[3] for s in _AI_SHELLS if s[3]}
            _miss = _home_urls - _page_urls
            if _miss:
                log("warn: 全景目录缺 %d 个首页应用（%s）——请补 build_v2/ai_apps.py"
                    % (len(_miss), ", ".join(sorted(_miss)[:4])))
            _ap = os.path.join(OUT_DIR, "ai-apps.html")
            _ap_tmp = _ap + ".tmp"
            with io.open(_ap_tmp, "w", encoding="utf-8") as _fh:
                _fh.write(_render_ai_apps())
            os.replace(_ap_tmp, _ap)
            log("AI 应用全景目录：写出 %s（%.0fKB，%d 项，覆盖首页应用 %d/%d）"
                % (_ap, os.path.getsize(_ap) / 1024.0,
                   sum(len(c["apps"]) for c in _cats),
                   len(_home_urls & _page_urls), len(_home_urls)))
            _mark("目录页生成")
            # 机器可读导出（同源、零额外维护），供外部脚本/统计消费
            try:
                _jp, _ncat, _jsz = _write_ai_apps_json(OUT_DIR, _cats)
                log("AI 应用目录 JSON：%s（%d 类 / %.0fKB）"
                    % (_jp, _ncat, _jsz / 1024.0))
            except Exception as exc2:                       # noqa: BLE001
                log("warn: AI 应用目录 JSON 写出失败（%s）——不影响页面"
                    % type(exc2).__name__)
        except Exception as exc:                            # noqa: BLE001
            log("warn: AI 应用全景目录生成失败（%s）——不影响主流程"
                % type(exc).__name__)

    # ---- 6.7 重建全局搜索索引（发布即更新；失败不阻断主流程，保留上一版）----
    # 🔴 2026-11-18：从 5.7 移到这里 —— 全景目录（6.6）在本轮才生成，
    #    索引若在其之前构建，站内搜索里该页的标题/摘要会落后一版
    #    （实测曾把首页入口的 CTA 文本「查看…→」当成页面标题）。
    #    仍早于 7.5 同主题推荐 / 7.6 聚合页（两者读索引做分类）。
    try:
        import subprocess
        sx = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "build_search_index.py")
        r = subprocess.run([sys.executable, sx], capture_output=True,
                           text=True, timeout=300)
        tail = (r.stdout or "").strip().splitlines()
        log("搜索索引：" + (tail[-1].strip() if tail else "无输出"))
        _mark("搜索索引")
        if r.returncode != 0:
            log("warn: 搜索索引重建返回 %s：%s"
                % (r.returncode, (r.stderr or "").strip()[:200]))
    except Exception as exc:                                # noqa: BLE001
        # 失败不阻断：search-index.json 保留上一版，站点仍可用
        log("warn: 搜索索引重建失败（%s）——保留上一版" % type(exc).__name__)

    # ---- 7. SEO fixup（P1-2/P1-3/P3-1 2026-10-15）：canonical/og/JSON-LD + sitemap 全量 ----
    if not args.dry_run:
        try:
            import seo_fixup
            st = seo_fixup.run(OUT_DIR)
            log("SEO fixup：%d 页扫描 / %d 页注入 / sitemap %d 条"
                % (st["pages"], st["patched"], st["sitemap_urls"]))
            _mark("SEO fixup")
        except Exception as exc:                            # noqa: BLE001
            log("warn: SEO fixup 失败（%s）——保留上一版标签" % type(exc).__name__)

    # ---- 7.5 同主题推荐（2026-10-19）：依赖 5.7 的索引做单值分类 ----
    # 🔴 必须收口在构建末段：手工跑 patch_related.py 注入的块会被下一次构建重建覆盖。
    #    这是本项目第四次踩「产物上的改动被构建覆盖」（前三次：F2/F3 注入层、
    #    C1 死链修复、topics/section 页面生成）。凡是改产物的，都要进构建流程。
    # 放在 SEO fixup 之后、gzip 之前：fixup 会改写页面，gzip 要压缩最终版本。
    if not args.dry_run:
        try:
            import subprocess as _sp
            _rp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "patch_related.py")
            _r = _sp.run([sys.executable, _rp], capture_output=True,
                         text=True, timeout=900)
            _tail = (_r.stdout or "").strip().splitlines()
            log("同主题推荐：" + (_tail[-1].strip() if _tail else "无输出"))
            if _r.returncode != 0:
                log("warn: 同主题推荐返回 %s：%s"
                    % (_r.returncode, (_r.stderr or "").strip()[:200]))
        except Exception as exc:                            # noqa: BLE001
            # 失败不阻断：没有推荐块不影响页面本身可读
            log("warn: 同主题推荐失败（%s）——不影响主流程" % type(exc).__name__)

    # ---- 7.6 聚合页重建（#478 P1-1，2026-11-12）----
    # 🔴 这是本项目第四次踩「产物上的改动被构建覆盖」的同一个坑（前三次见 7.5 注释）。
    #    topics_pages.py（6 个议题专题）/ section_pages.py（12 个主题归档）此前**从未**
    #    被任何自动化调用，只能手工跑 → 分类与收录一变，聚合页立刻与首页不一致。
    #    两者都读 5.7 产出的 search-index.json，故排在其后；又都写 *.html 并自行做
    #    strip+inject 主题层，必须早于第 8 步 gzip 预压缩（否则 .gz 与源不一致）。
    # 失败不阻断主流程：聚合页是次要入口，其缺失不影响首页可读。
    if not args.dry_run:
        import subprocess as _sp2
        _here = os.path.dirname(os.path.abspath(__file__))
        for _gen in ("topics_pages.py", "section_pages.py"):
            try:
                _r2 = _sp2.run([sys.executable, os.path.join(_here, _gen)],
                               capture_output=True, text=True, timeout=600)
                _t2 = (_r2.stdout or "").strip().splitlines()
                log("%s：" % _gen + (_t2[-1].strip() if _t2 else "无输出"))
                if _r2.returncode != 0:
                    log("warn: %s 返回 %s：%s"
                        % (_gen, _r2.returncode, (_r2.stderr or "").strip()[:200]))
            except Exception as exc:                        # noqa: BLE001
                log("warn: %s 失败（%s）——不影响主流程"
                    % (_gen, type(exc).__name__))
        _mark("聚合页重建")

    # ---- 7.7 SEO fixup 复跑（A4 审计 2026-11-29）----
    # 🔴 第 7 步的 seo_fixup 跑在 7.5(patch_related)/7.6(topics_pages /
    #    section_pages，自带 strip+inject 会剥掉旧 head) 之前 —— 聚合页与
    #    加了推荐块的页面每轮构建都被写回「无 canonical / 无 og / 不在
    #    sitemap 一致时间戳」状态（2026-11-29 实测 55 页缺 canonical）。
    #    seo_fixup 幂等（只新增不覆盖），复跑一遍即可收敛；必须早于第 8 步
    #    gzip 预压缩，否则 .gz 与改写后的源不一致。
    if not args.dry_run:
        try:
            import seo_fixup as _seo_fixup2
            _st2 = _seo_fixup2.run(OUT_DIR)
            log("SEO fixup 复跑：%d 页扫描 / %d 页注入 / sitemap %d 条"
                % (_st2["pages"], _st2["patched"], _st2["sitemap_urls"]))
            _mark("SEO fixup 复跑")
        except Exception as exc:                            # noqa: BLE001
            log("warn: SEO fixup 复跑失败（%s）——聚合页保留无 canonical 状态"
                % type(exc).__name__)

    # ---- 8. gzip 预压缩（#453 2026-10-17）：静态资源 + index.html 生成 .gz 副件 ----
    # nginx gzip_static on 后直接发送预压缩文件，省每次请求动态压缩 CPU。
    # 必须在 SEO fixup 之后执行（fixup 会改写 index.html）。
    if not args.dry_run:
        try:
            import precompress_gzip  # noqa: PLC0415  # tools/ 已在 sys.path
            precompress_gzip.gzip_precompress()
        except Exception as exc:                            # noqa: BLE001
            log("warn: gzip 预压缩失败（%s）——不影响页面" % type(exc).__name__)
        _mark("gzip 预压缩")

    _write_health(OUT_DIR, args.dry_run)
    return 0


if __name__ == "__main__":
    # R1 互斥锁分派（RUNBOOK §7.6）：--dry-run/--check 不写 docroot，免锁直行；
    # 正式构建先抢锁（占用则排队最长 480s），try/finally 确保异常路径也释放。
    if ("--dry-run" in sys.argv) or ("--check" in sys.argv):
        sys.exit(main())
    _lock_fd = _acquire_build_lock()
    if _lock_fd is None:
        log("[build-lock] 等待 %ds 仍抢不到锁，放弃本轮构建（exit %d）；"
            "上一版产物保持不变（C5）。" % (BUILD_LOCK_WAIT_S, BUILD_LOCK_TIMEOUT_EXIT))
        sys.exit(BUILD_LOCK_TIMEOUT_EXIT)
    log("[build-lock] 已获得互斥锁 %s" % BUILD_LOCK_PATH)
    try:
        sys.exit(main())
    finally:
        _release_build_lock(_lock_fd)
        log("[build-lock] 互斥锁已释放")
