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

# --------------------------------------------------------------------------
# 配置
# --------------------------------------------------------------------------

UPSTREAM_DIR = os.environ.get("AIHOT_UPSTREAM_DIR", "/var/www/aihot-daily")
OUT_DIR = os.environ.get("AIHOT_V2_OUT_DIR", "/var/www/aihot-v2")
# 状态目录：构建备份等中间产物必须放 Web 根之外（否则可被公网下载，QA 高危 D16）
STATE_DIR = os.environ.get("AIHOT_V2_STATE_DIR", "/var/lib/aihot-v2")
SCHEMA = os.environ.get("AIHOT_PG_SCHEMA", "aihot")

# 不同步/不上线的文件（调试页、开发产物，QA1 孤儿页审计发现）
DEBUG_EXCLUDE = {"audio-debug.html"}

# 正文摘要缓存：classify_content 依赖 summary 做内容归类，但站点文章模板
# 从不写 <p class="summary">，导致 303 篇归档的 summary 全为空——内容归类
# 实际只在 title 上生效，而标题常很短且文学化（如「四份账单丢给 AI」不含
# 任何主题词），于是错落 insight.wechat 兜底。此函数在读不到 summary 时
# 退化取正文前 N 字（跳过 author-note / script / style）。
_SUMMARY_CACHE = {}


def _file_summary(url, limit=220):
    """取文章正文前 limit 字作为兜底摘要。读不到就返回空串。"""
    if not url:
        return ""
    key = url
    if key in _SUMMARY_CACHE:
        return _SUMMARY_CACHE[key]
    out = ""
    try:
        base = os.path.basename(url.split("?", 1)[0])
        path = os.path.join(UPSTREAM_DIR, base)
        if os.path.isfile(path):
            raw = io.open(path, encoding="utf-8", errors="ignore").read()
            # 先剥掉非正文块
            raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw,
                         flags=re.S | re.I)
            raw = re.sub(r'<div class="author-note">.*?</div>', " ", raw,
                         flags=re.S | re.I)
            raw = re.sub(r"<[^>]+>", " ", raw)
            out = re.sub(r"\s+", " ", raw).strip()[:limit]
    except OSError:
        out = ""
    _SUMMARY_CACHE[key] = out
    return out

# 上游 home.html 是为 9004 站点（aihot-daily）编写的：其中的根相对路径
# （如 /shihui/、/srmon/）由 9004 的 nginx location 解析，在该站下有效。
# 但本站（9006）nginx 没有这些 location，直接搬过来会是死链 404。
# 故抓取后统一重写为 9004 绝对 URL；锚点(#xxx)与 /web/ 本站路径保持原样。
UPSTREAM_ROOT_PREFIX = "https://恭喜发财888.cn:9004"

TODAY_SECTION_IDS = ["sec-0", "sec-1", "sec-3"]   # 今日要闻（分类）
ARCHIVE_SECTION_ID = "ainews"
LATEST_FLAT_IN_TIMELINE = 24                       # 时间线内「最近归档」平铺展示条数
TEASER_PER_BLOCK = 4                               # 时间线底部「更多内容」每区块预览条数

# 内置兜底配置（PG 与缓存均不可用时使用；与 seed_config.py 保持一致）
DEFAULT_FRIENDLINKS = [
    ("srmon", "服务器资源监控", "机队 9 台设备资源看板 · 每 2 分钟自动采集", "https://恭喜发财888.cn:9004/srmon/", "监", "看板"),
    ("fund-v2", "个人基金数据看板（重构版）", "基金持仓实时看板 · 2026-08 重构", "https://恭喜发财888.cn:9003/web", "基", "看板"),
    ("fund-v1", "个人基金数据看板（旧版）", "早期版本 · 存档对照", "https://恭喜发财888.cn:8686/web", "旧", "看板"),
    ("aihot-old", "AI 每日晨报（旧版）", "9004 并行保留版 · 单页合页入口", OLD_SITE_URL, "旧", "本站"),
    ("shihui", "拾惠 · 省钱情报", "外卖比价 · 优惠情报站", "https://恭喜发财888.cn:9004/shihui/", "惠", "本站"),
    ("gov-new", "政企履约平台（新）", "履约相关业务平台", "https://恭喜发财888.cn:5173/web", "履", "平台"),
    ("gov-old", "政企履约平台（旧）", "东区项目汇总看板", "https://恭喜发财888.cn:9999/web", "东", "看板"),
    ("photovault", "PhotoVault图片管理系统", "设备群健康巡检报告 · 照片管理", "https://恭喜发财888.cn:9001/web", "图", "看板"),
    ("study", "学习乐园", "学习资源平台", "https://恭喜发财888.cn:9002/web", "学", "平台"),
    ("soulquad", "灵魂象限", "灵魂象限分析", "http://111.229.32.106:9005/web", "灵", "分析"),
    ("exam", "考试宝题库", "考试题库", "http://111.229.32.106:9007/web", "题", "平台"),
    ("wiznote", "wiznote 为知笔记", "笔记管理", "http://111.229.32.106:9008/web", "笔", "平台"),
]

DEFAULT_CHECKIN = [
    {"id": "modelscope", "name": "ModelScope 魔方", "initial": "模",
     "url": "https://www.modelscope.cn/magicube/usage?tab=earn",
     "reward": "每日签到得魔粒（约 10/天，连续递增）", "daily": 10, "unit": "魔粒",
     "deadline": "长期活动", "auto": False, "note": "连续签到奖励递增，具体额度以官网为准"},
    {"id": "monkeycode", "name": "MonkeyCode 长亭", "initial": "M",
     "url": "https://monkeycode-ai.com/console/task/d693e75e-c017-4782-8535-c2ade4ba57bf",
     "reward": "每日签到 100 积分", "daily": 100, "unit": "积分",
     "deadline": "永久免费档（长期有效）", "auto": False, "note": "免费档另含 30M Token/天"},
    {"id": "sensenova", "name": "SenseNova 商汤", "initial": "商",
     "url": "https://platform.sensenova.cn/console",
     "reward": "每日签到领 Token（以平台为准）", "daily": 0, "unit": "Token",
     "deadline": "平台活动长期", "auto": False, "note": "商汤日日新平台 · 每日签到/任务可领 Token"},
    {"id": "workbuddy", "name": "WorkBuddy 成长中心", "initial": "W",
     "url": "https://www.workbuddy.cn/profile/growth-center",
     "reward": "每日签到领成长积分（以平台为准）", "daily": 0, "unit": "积分",
     "deadline": "平台活动长期", "auto": False, "note": "成长中心每日任务/签到可领积分"},
]

# 本站自建专题页（不在上游目录，需手动收录，防孤儿页）
SITE_SPECIAL = [
    {"chip": "专题", "name": "小白相亲实战圣经",
     "url": "/web/dating-guide-20260928.html",
     "desc": "行业级完整版 · 实操指南"},
]

# 《更多内容》区置顶：本地书签入口（bookmark.js 的列表页）
BM_LINK = [
    {"chip": "收藏", "name": "我的收藏",
     "url": "/web/bookmarks.html",
     "desc": "本地书签 · 支持导出与同步"},
]
# 服务器DIY专栏文章（priority 小=靠前；首篇 feature=True 作为主打横幅）
DIY_ARTICLES = [
    # 2026-10-13：去掉 feature=True 横幅地位，合并为 DIY 列表普通项。
    # 用户要求「内容统一归入 DIY 专栏下」—— 与其余 14 篇平级展示。
    {"chip": "服务器DIY", "name": "多节点系统对比与 DIY 可行性报告",
     "url": "/web/server-diy/nodes-comparison-report.html",
     "desc": "11 台节点全维度实测：云端沙箱 / 物理机 / 手机集群，含综合评分与改造路线",
     "priority": 0},
    {"chip": "手机改造", "name": "四台手机一个目标：CoreMark 基准 + 二次利用方案",
     "url": "/web/server-diy/phone-cluster-report.html",
     "desc": "Redmi K60 / 小米 MIX 2S / 红米 Note 4X / 红米 Note 7 四台手机全维度实测：单核多核基准 + P1-P5 落地方案", "priority": 2},
    {"chip": "手机改造", "name": "四台设备一个目标：每瓦特都干最合适的活",
     "url": "/web/09-全栈资源盘点与手机改造.html",
     "desc": "云容器 + ARM 魔盒 + 两台闲置手机：四维评分定分工，六步并行落地", "priority": 1},
    {"chip": "盒子改造", "name": "烽火 HG680-LC 魔盒极客改造手册",
     "url": "/web/10-魔盒极客改造手册.html",
     "desc": "S905L3B 运营商盒子到 3-5 瓦低功耗常驻服务器，刷 Armbian 完全手册", "priority": 3},
    {"chip": "手机改造", "name": "MIX2S 保留安卓双系统部署 Win11 ARM",
     "url": "/web/mp-20260917-mix2s-win11-arm.html",
     "desc": "老旗舰手机双系统改造完整指南：安卓 + Win11 ARM 共存", "priority": 4},
    {"chip": "部署运维", "name": "9 个模型 1 条链：Hermes 永不下线的热切换实战",
     "url": "/web/11-Hermes9router热切换部署.html",
     "desc": "Hermes Agent + 9router 网关 + 飞书机器人 + 容器保活", "priority": 5},
    {"chip": "部署运维", "name": "从能运行到可复用：云端 AI 工作台部署运维复盘",
     "url": "/web/12-AI工作台部署运维复盘.html",
     "desc": "Hermes + Claude Code + 飞书 + Tailscale + s6 全链路", "priority": 6},
    {"chip": "排障手册", "name": "3 分钟修复 Claude Code 与 Hermes 启动故障",
     "url": "/web/13-ClaudeHermes排障手册.html",
     "desc": "命令丢失 / SSL 自签证书 / 飞书配对 / HOME 错位 / 网关级故障", "priority": 7},
    {"chip": "服务器部署", "name": "WorkBuddy-DevTop CentOS 7.9 宿主部署版",
     "url": "/web/devtop-centos79.html",
     "desc": "DevTop 在 CentOS 7.9 宿主机上的部署实战", "priority": 8},
    {"chip": "体检报告", "name": "云端容器体检报告：能干什么、不能干什么",
     "url": "/web/08-云端容器体检报告.html",
     "desc": "AMD EPYC 32 vCPU / 123 GiB · 108 包已升级 · 无 GPU", "priority": 9},
    {"chip": "硬件评测", "name": "设备观察台 · 软硬件体检与估值",
     "url": "/web/mp-20260917-pc-healthcheck.html",
     "desc": "PC 硬件体检、行情估值与装机建议", "priority": 10},
    {"chip": "硬件评测", "name": "四机 CoreMark 基准 · 盒子 vs Turbo vs EPYC vs hw-pc",
     "url": "/web/server-diy/coremark-bench-report.html",
     "desc": "HG680 盒子 / omarchy turbo / EPYC 9K65 / hw-pc i5-1340P 四机实测：hw-pc 16T burst 288k 反超 EPYC 容器 198k、per-MHz 归一化、PL1/PL2 功耗墙剖析",
     "priority": 11},
    {"chip": "硬件评测", "name": "四机 CoreMark 基准 · 盒子 / Turbo / EPYC / hw-pc",
     "url": "/web/mp-20261012-coremark-bench.html",
     "desc": "Apple 风格深色版：盒子 / omarchy turbo / EPYC / hw-pc 四机 CoreMark 对照，Apple 深黑美学，本地笔电 burst 吊打共享云",
     "priority": 12},
    {"chip": "运维监控", "name": "Token 消耗看板",
     "url": "/web/token-dashboard.html",
     "desc": "WorkBuddy Token 消耗看板：KPI / 日历热力 / 模型分布 / 工作空间三级下钻", "priority": 13},
]


def render_diy_hero() -> str:
    """DIY 专栏主打横幅（核心文章，视觉权重最高）。"""
    items = sorted(DIY_ARTICLES, key=lambda x: x.get("priority", 99))
    if not items or not items[0].get("feature"):
        return ""
    feat = items[0]
    furl = feat["url"]
    # 主打横幅同样挂 .v2-card 契约（.v2-title > a 提供 href），使分享/收藏可用。
    # .v2-sum 用v2-diy-desc 兜底样式，视觉不变。
    return ('<section class="v2-block v2-diy-hero" id="server-diy">'
            '<div class="v2-diy-banner v2-card">'
            '<span class="v2-diy-tag">核心专栏 · 服务器DIY</span>'
            f'<h2 class="v2-h2 v2-diy-title v2-title">'
            f'<a href="{esc(furl)}" target="_blank" rel="noopener noreferrer">'
            f'{esc(feat["name"])}</a></h2>'
            f'<p class="v2-diy-desc v2-sum">{esc(feat.get("desc") or "")}</p>'
            f'<div class="v2-meta">'
            f'<a class="v2-diy-cta" href="{esc(furl)}" target="_blank"'
            f' rel="noopener noreferrer">阅读全文 →</a></div>'
            '</div></section>')


def render_diy_all() -> str:
    """DIY 专栏文章列表（主打篇已用横幅展示，此处列出其余文章）。"""
    items = sorted(DIY_ARTICLES, key=lambda x: x.get("priority", 99))
    # 2026-10-13：feature 已废除，所有文章统一进列表
    rest = items
    if not rest:
        return ""
    links = []
    for a in rest:
        chip = f'<span class="v2-chip">{esc(a.get("chip") or "")}</span>' if a.get("chip") else ""
        url = a.get("url") or ""
        # 卡片同时挂 .v2-link（沿用 DIY 专用视觉）与 .v2-card（share/bookmark 的挂载契约）：
        # 两个模块都只扫 .v2-card，并从 .v2-title > a 取 href、从 .v2-sum 取摘要。
        # 保留 .v2-link-name/.v2-link-desc 作为兼容别名，避免打断既有 CSS 选择器。
        links.append(
            f'<article class="v2-link v2-card">'
            f'{chip}'
            f'<h3 class="v2-title v2-link-name">'
            f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">'
            f'{esc(a["name"])}</a></h3>'
            f'<p class="v2-sum v2-link-desc">{esc(a.get("desc") or "")}</p>'
            f'<div class="v2-meta">'
            f'<span class="v2-src">DIY 专栏</span>'
            f'<a class="v2-read" href="{esc(url)}" target="_blank"'
            f' rel="noopener noreferrer">阅读全文 →</a></div>'
            f'</article>')
    return ('<section class="v2-block" id="server-diy-all">'
            + render_block_head("专栏文章", "手机 / 盒子 / 服务器 · 共 %d 篇" % len(items))
            + f'<div class="v2-links">{"".join(links)}</div></section>')


def log(msg: str) -> None:
    """日志一律写 stderr，保证 --dry-run 时 stdout 仅含 HTML。"""
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    sys.stderr.write(f"[{ts}] {msg}\n")
    sys.stderr.flush()


def clean(fragment: str) -> str:
    """去标签 + 归一空白 + HTML 反转义。"""
    if not fragment:
        return ""
    txt = re.sub(r"<[^>]+>", "", fragment)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def read_file(path: str) -> str:
    with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def find_section(doc: str, sid: str):
    """按 id 定位 <section> 并做花括号式配平扫描，返回完整 section HTML。"""
    m = re.search(r'id\s*=\s*"%s"' % re.escape(sid), doc)
    if not m:
        return None
    start = doc.rfind("<section", 0, m.start())
    if start < 0:
        return None
    depth, pos = 0, start
    tag_re = re.compile(r"<section\b|</section\s*>")
    while pos < len(doc):
        t = tag_re.search(doc, pos)
        if not t:
            return None
        if t.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                return doc[start:t.end()]
        else:
            depth += 1
        pos = t.end()
    return None


def section_inner(section_html: str) -> str:
    """去掉最外层 <section> 标签，返回内部 HTML。"""
    if not section_html:
        return ""
    i = section_html.find(">")
    j = section_html.rfind("</section>")
    return section_html[i + 1:j] if 0 < i < j else section_html


def section_intro(section_html: str) -> str:
    """提取区块说明段（.money-intro）的纯文本。

    「内容不删」要求：重渲染成时间线后，原区块的说明文字必须保留，否则属内容丢失。
    安全（S5）：剥离全部标签后返回纯文本，由调用方统一 esc() 转义——
    不做标签白名单透传，避免依赖正则黑名单的脆弱性。
    """
    if not section_html:
        return ""
    m = re.search(r'<div class="money-intro"[^>]*>(.*?)</div>', section_html, re.S)
    if not m:
        return ""
    return clean(m.group(1))


# --------------------------------------------------------------------------
# 卡片解析
# --------------------------------------------------------------------------

CARD_RE = re.compile(r'<article class="card(?P<cls>[^"]*)">(?P<body>.*?)</article>', re.S)


def parse_cards(section_html: str):
    """从 section 中解析卡片为结构化 dict 列表。"""
    out = []
    if not section_html:
        return out
    for m in CARD_RE.finditer(section_html):
        body = m.group("body")
        is_feature = "feature" in m.group("cls")

        chip_m = re.search(r'<span class="chip"[^>]*>(.*?)</span>', body, re.S)
        chip = clean(chip_m.group(1)) if chip_m else ""

        link_m = re.search(r'<h3[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
        if link_m:
            url, title = html.unescape(link_m.group(1)), clean(link_m.group(2))
        else:
            plain_m = re.search(r'<h3[^>]*>(.*?)</h3>', body, re.S)
            url, title = "", clean(plain_m.group(1)) if plain_m else ""
            read_m = re.search(r'<a class="read"[^>]*href="([^"]+)"', body)
            if read_m:
                url = html.unescape(read_m.group(1))

        sum_m = re.search(r'<p class="summary"[^>]*>(.*?)</p>', body, re.S)
        summary = clean(sum_m.group(1)) if sum_m else ""

        meta_m = re.search(r'<div class="m-meta"[^>]*>(.*?)</div>', body, re.S)
        meta = clean(meta_m.group(1)) if meta_m else ""

        src_m = re.search(r'<span class="src-mini"[^>]*>(.*?)</span>', body, re.S)
        source = clean(src_m.group(1)) if src_m else ""

        num_m = re.search(r'<div class="num">(.*?)</div>', body, re.S)
        num = clean(num_m.group(1)) if num_m else ""

        if title or url:
            out.append({
                "chip": chip, "url": url, "title": title, "summary": summary,
                "meta": meta, "source": source, "num": num, "feature": is_feature,
            })
    return out


# 临期语义关键词：命中则给 chip 打 data-sem="expiring"（CSS 着琥珀色）
# 克制用法——只在措辞明确表达时效紧迫时命中，避免批量染色造成视觉噪音
DAY_FROM_URL = re.compile(r'(\d{4})(\d{2})(\d{2})')


def derive_day(url: str) -> str:
    """从链接/文件名派生日期 YYYY-MM-DD；取不到返回空串。"""
    m = DAY_FROM_URL.search(url or "")
    if not m:
        return ""
    y, mo, d = m.group(1), m.group(2), m.group(3)
    try:
        return datetime.date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return ""


def classify_source_type(source_name: str) -> str:
    """source_name → source_type（P3 派生规则）。"""
    s = (source_name or "").lower()
    if s.startswith("公众号"):
        return "wechat"
    if s.startswith("x：") or s.startswith("x:") or "@" in s:
        return "x"
    if "rss" in s or "博客" in s or "newsroom" in s or "官网" in s:
        return "rss"
    if "hacker news" in s or "论坛" in s or "buzzing" in s:
        return "forum"
    return "other"


# --------------------------------------------------------------------------
# PG
# --------------------------------------------------------------------------

def load_pg_env(path: str = "/etc/aihot/pg.env") -> None:
    if not os.path.exists(path):
        return
    try:
        with io.open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


def pg_connect():
    """返回 connection 或 None（不可用时不抛异常，交由调用方降级）。"""
    try:
        import psycopg2  # type: ignore
    except ImportError:
        log("warn: psycopg2 未安装，跳过 PG")
        return None

    load_pg_env()

    dsn = os.environ.get("AIHOT_PG_DSN")
    try:
        if dsn:
            return psycopg2.connect(dsn, connect_timeout=5)
        host = os.environ.get("AIHOT_PG_HOST")
        user = os.environ.get("AIHOT_PG_USER")
        pwd = os.environ.get("AIHOT_PG_PASSWORD")
        if not (host and user and pwd):
            log("warn: PG 凭据环境变量缺失，跳过 PG")
            return None
        return psycopg2.connect(
            host=host, port=os.environ.get("AIHOT_PG_PORT", "5432"),
            dbname=os.environ.get("AIHOT_PG_DATABASE", "soulquad"),
            user=user, password=pwd, connect_timeout=5)
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: PG 连接失败（{type(exc).__name__}），降级到缓存/内置配置")
        return None


def pg_load_config(conn):
    """读取配置；任何异常返回 None 交由降级链处理。"""
    if conn is None:
        return None
    try:
        with conn.cursor() as cur:
            cur.execute(f"""SELECT id,name,initial,url,reward,daily,unit,deadline,auto,note
                            FROM {SCHEMA}.checkin_site
                            WHERE enabled ORDER BY sort_order, id""")
            sites = [{"id": r[0], "name": r[1], "initial": r[2], "url": r[3],
                      "reward": r[4], "daily": r[5], "unit": r[6],
                      "deadline": r[7], "auto": r[8], "note": r[9]} for r in cur.fetchall()]

            cur.execute(f"""SELECT id,name,description,url,icon,chip
                            FROM {SCHEMA}.friendlink
                            WHERE enabled ORDER BY sort_order, id""")
            links = [{"id": r[0], "name": r[1], "desc": r[2], "url": r[3],
                      "icon": r[4], "chip": r[5]} for r in cur.fetchall()]
        return {"sites": sites, "links": links}
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: 读取 PG 配置失败（{type(exc).__name__}），降级")
        try:
            conn.rollback()
        except Exception:                                       # noqa: BLE001
            pass
        return None


def pg_ingest(conn, items) -> None:
    """把新闻条目 upsert 入库；失败仅告警，不影响构建。"""
    if conn is None or not items:
        return
    import hashlib
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}

    def norm(u: str) -> str:
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:                                       # noqa: BLE001
            return u

    try:
        with conn.cursor() as cur:
            for it in items:
                ch = hashlib.sha256(norm(it["url"]).encode("utf-8")).hexdigest()
                cur.execute(
                    f"""INSERT INTO {SCHEMA}.news_item
                            (day,title,url,url_hash,summary,source_name,source_type,section_key)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (url_hash) DO UPDATE SET
                            title = EXCLUDED.title, summary = EXCLUDED.summary,
                            source_name = EXCLUDED.source_name,
                            source_type = EXCLUDED.source_type,
                            section_key = EXCLUDED.section_key""",
                    (it["day"], it["title"], it["url"], ch, it["summary"],
                     it["source"], it["source_type"], it["section_key"]))
        conn.commit()
        log(f"PG ingest: {len(items)} 条")
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: PG ingest 失败（{type(exc).__name__}），不影响构建")
        try:
            conn.rollback()
        except Exception:                                       # noqa: BLE001
            pass


# --------------------------------------------------------------------------
# 渲染
# --------------------------------------------------------------------------

def scan_special_reports(upstream_dir: str) -> list:
    """专题报告收录（优化项4）：扫描上游目录中已知前缀的专题页，
    每个前缀取最新一期，收进「更多」区的专题报告区块（解决孤儿页无入口）。"""
    SPECIAL_PREFIX = [
        ("el-nino-impact-", "厄尔尼诺影响"),
        ("guoqing-", "国庆专题"),
        ("national-day-analysis-", "国庆分析"),
        ("fed-hike-analysis-", "美联储加息"),
        ("fund-group-", "基金群策分析"),
        ("devtop-", "DevTop 部署"),        ("01-北京国庆7日", "北京国庆 7 日"),
        ("02-欧洲意瑞自由行与跟团", "欧洲意瑞自由行与跟团"),
        ("03-杭州3天", "杭州 3 天"),
        ("04-沪苏杭3+7深度游", "沪苏杭 3+7 深度游"),
        ("05-上海周末行动清单", "上海周末行动清单"),
        ("06-太白山7天单人行", "太白山 7 天单人行"),
        ("07-曹路配眼镜指南", "曹路配眼镜指南"),
        ("08-云端容器体检报告", "云端容器体检报告"),
        ("09-全栈资源盘点与手机改造", "全栈资源盘点与手机改造"),
        ("10-魔盒极客改造手册", "魔盒极客改造手册"),
        ("11-Hermes9router热切换部署", "Hermes+9router 热切换部署"),
        ("12-AI工作台部署运维复盘", "AI 工作台部署运维复盘"),
        ("13-ClaudeHermes排障手册", "Claude+Hermes 排障手册"),
        # ↓ 补齐：这些页上游+本站都存在但白名单漏掉 → 无入口的孤儿页
        # 顺序要求：更长的 -selected- 前缀必须排在裸前缀之前（配合最长匹配）
        ("ai-news-monthly-selected-", "AI 月报精选", "月报"),
        ("ai-news-monthly-", "AI 月报", "月报"),
        ("ai-news-quarterly-selected-", "AI 季报精选", "季报"),
        ("ai-news-quarterly-", "AI 季报", "季报"),
        ("integrated-diagnosis-", "综合诊断", "诊断"),
        ("deep-diagnosis-", "深度诊断", "诊断"),
        ("fund-report-", "基金报告", "基金"),
    ]
    items = []
    if not os.path.isdir(upstream_dir):
        return items
    files = {}
    for name in os.listdir(upstream_dir):
        if not name.endswith(".html"):
            continue
        # 最长前缀优先：避免 xxx-selected-yyy.html 同时被裸前缀 xxx- 收录（重复两条）
        best = None
        for entry in SPECIAL_PREFIX:
            prefix = entry[0]
            if name.startswith(prefix) and (best is None or len(prefix) > len(best)):
                best = prefix
        if best:
            files.setdefault(best, []).append(name)
    for entry in SPECIAL_PREFIX:
        prefix, label = entry[0], entry[1]
        chip = entry[2] if len(entry) > 2 else "专题"
        cands = sorted(files.get(prefix, []), reverse=True)
        if cands:
            f = cands[0]
            ver = f[len(prefix):].replace(".html", "")
            items.append({
                "chip": chip,
                "name": f"{label} {ver}".strip(),
                "url": f"/web/{f}",
                "desc": "深度分析报告" if ver else "公众号精编版 · 实操教程",
            })
    return items


def sync_subpages(upstream_dir: str, out_dir: str, dry_run: bool = False) -> int:
    import shutil

    if not os.path.isdir(upstream_dir):
        return 0
    os.makedirs(out_dir, exist_ok=True)
    copied = skipped = 0
    names = [n for n in os.listdir(upstream_dir)
             if (n.endswith(".html") and n not in ("index.html", "home.html")
                 and n not in DEBUG_EXCLUDE)
             or n == "favicon.ico"]
    for name in names:
        src = os.path.join(upstream_dir, name)
        dst = os.path.join(out_dir, name)
        if not os.path.isfile(src):
            continue
        try:
            ss = os.stat(src)
            if os.path.exists(dst):
                ds = os.stat(dst)
                # 增量：大小一致且不比上游旧则跳过
                if ds.st_size == ss.st_size and ds.st_mtime >= ss.st_mtime:
                    skipped += 1
                    continue
            if dry_run:
                copied += 1
                continue
            tmp = dst + ".tmp"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
            copied += 1
        except OSError as exc:                                   # noqa: BLE001
            log(f"warn: 同步子页失败 {name}（{type(exc).__name__}）")
    log(f"子页同步：新增/更新 {copied}，跳过未变 {skipped}（候选 {len(names)}）")
    return copied


# renderers.py 在 HTML 中引用的站点级静态资源（相对仓库根的 web/ 目录）。
def _ensure_subpage_theme(out_dir: str, dry_run: bool = False) -> None:
    """子页同步后立即重注入主题层（topbar / FAB / 主题切换）。

    必要性：sync_subpages() 用上游原始版覆盖本站产物，被覆盖的页
    data-v2-topbar 与 <!--v2themelayer--> 都会丢失。若只依赖
    aihot-theme-inject.timer（10 分钟一轮）补注入，则每次 build 后
    存在最长 10 分钟的窗口：子页无返回栏/FAB，QA 的 I1 判据会
    在这期间抽到 tb0/fab0 而误报。此处在同一构建内立即补齐。
    """
    if dry_run:
        return
    import subprocess
    patcher = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'patch_subpages_theme.py')
    if not os.path.isfile(patcher):
        log('warn: 找不到 patch_subpages_theme.py，跳过子页主题注入')
        return
    try:
        r = subprocess.run([sys.executable, patcher, out_dir],
                           capture_output=True, text=True, timeout=300)
        tail = (r.stdout or '').strip().splitlines()
        log('子页主题注入：' + (tail[-1] if tail else '无输出'))
        if r.returncode != 0:
            log('warn: 子页主题注入返回 %s：%s'
                % (r.returncode, (r.stderr or '').strip()[:200]))
    except Exception as exc:                                # noqa: BLE001
        # 注入失败不阻断构建：index.html 已产出，站点仍可用，
        # timer 会在下一轮补注入。
        log('warn: 子页主题注入异常（%s），不阻断构建' % type(exc).__name__)



def _attach_pv_to_cards(cards, conn, url_to_pv):
    """把 url_to_pv 里的 PV 值写入每张 card。card 里有 url 字段即可。"""
    if not url_to_pv:
        return
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}
    def norm(u):
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:
            return u
    norm_pv = {norm(u): n for u, n in url_to_pv.items()}
    for c in cards:
        u = c.get("url") or ""
        if u:
            c["pv"] = norm_pv.get(norm(u), 0)


def inject_pv_badges(out_dir: str, dry_run: bool = False) -> int:
    """在子页 <head> 尾插入 <div class="v2-pv-badge">👁 N</div>（幂等）。

    数据源：aihot.news_stat SUM(pv) JOIN news_item，按 url 建 dict。
    构建时一次性查完。未查到 PV 的文章不注入（保持原样）。
    失败不阻断构建：任何异常仅 log warn 并返回 0。
    """
    import hashlib
    import os as _os
    import re as _re
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

    # ---- 从 PG 查 PV ----
    pv_by_url = {}
    conn = None
    try:
        conn = pg_connect()
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT ni.url, SUM(ns.pv)
                    FROM {SCHEMA}.news_stat ns
                    JOIN {SCHEMA}.news_item ni ON ni.url_hash = ns.url_hash
                    GROUP BY ni.url
                    HAVING SUM(ns.pv) > 0
                """)
                for u, pv in cur.fetchall():
                    pv_by_url[u] = int(pv or 0)
    except Exception as exc:                                    # noqa: BLE001
        log("warn: PV 徽章查询失败 %s（跳过注入）" % type(exc).__name__)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:                                    # noqa: BLE001
                pass

    if not pv_by_url:
        log("PV 徽章：无 PV 数据，跳过注入")
        return 0

    # ---- 归一化 URL 查表 ----
    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}
    def norm(u: str) -> str:
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:                                        # noqa: BLE001
            return u
    norm_pv = {norm(u): n for u, n in pv_by_url.items()}

    BADGE_RE = _re.compile(r'<div class="v2-pv-badge">[^<]*</div>')
    injected = skipped = 0

    if not _os.path.isdir(out_dir):
        return 0

    for name in sorted(_os.listdir(out_dir)):
        if not name.endswith(".html") or name == "index.html":
            continue
        fpath = _os.path.join(out_dir, name)
        if not _os.path.isfile(fpath):
            continue
        # URL 是 /web/<filename>
        url = "/web/" + name
        pv = norm_pv.get(url)
        if not pv:
            continue
        try:
            with open(fpath, "r", encoding="utf-8") as fh:
                html = fh.read()
        except Exception:                                        # noqa: BLE001
            continue
        # 幂等：已有则跳过
        if BADGE_RE.search(html):
            skipped += 1
            continue
        # 徽章（右上角固定定位，深浅主题都可用）
        badge = (
            '<div class="v2-pv-badge" style="position:fixed;top:64px;right:12px;'
            'z-index:99;font-size:12px;padding:4px 10px;border-radius:12px;'
            'background:rgba(30,41,59,.72);color:#f1f5f9;'
            'border:1px solid rgba(99,102,241,.4);backdrop-filter:blur(6px);'
            'font-variant-numeric:tabular-nums;pointer-events:none;">'
            '&#x1f441; ' + str(pv) + '</div>'
        )
        # 在 </head> 之前插入
        if "</head>" not in html:
            continue
        new_html = html.replace("</head>", badge + "</head>", 1)
        if dry_run:
            injected += 1
            continue
        try:
            tmp = fpath + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(new_html)
            _os.replace(tmp, fpath)
            injected += 1
        except Exception as exc:                                 # noqa: BLE001
            log("warn: 注入 pv 徽章失败 %s（%s）" % (name, type(exc).__name__))

    log("PV 徽章：注入 %d，跳过已有 %d" % (injected, skipped))
    return injected


# 注意：sync_subpages() 只同步上游 *.html + favicon.ico，**不含 js/css**，
# 因此必须在此显式拷贝 —— 漏拷会导致 /web/share.js 404、分享功能静默失效。
# 推荐榜（2026-10-10）：rank.css 样式 + rank.js tab 切换 + rank_config.json 权重配置。
# ⚠️ 新增静态资源必须登记在此，漏登记 → 线上 404 → 功能静默失效（无报错）。
STATIC_ASSETS = ("aihot-v2.css", "aihot-v2.js", "share.js", "qrcode-lite.js",
                 "sw.js", "bookmark.js", "bookmarks.html", "style-switch.js",
                 "rank.css", "rank.js", "rank_config.json",
                 "stats.css", "stats.js",
                 "search.css", "search.js")


def sync_static_assets(out_dir: str, dry_run: bool = False) -> int:
    """把 web/ 下的站点静态资源同步到 OUT_DIR（幂等、原子替换）。"""
    import shutil

    web_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
    if not os.path.isdir(web_dir):
        log(f"WARN 静态资源目录缺失：{web_dir}")
        return 0
    os.makedirs(out_dir, exist_ok=True)
    copied = skipped = 0
    for name in STATIC_ASSETS:
        src = os.path.join(web_dir, name)
        dst = os.path.join(out_dir, name)
        if not os.path.isfile(src):
            log(f"WARN 静态资源缺失：{name}")
            continue
        try:
            ss = os.stat(src)
            if os.path.exists(dst):
                ds = os.stat(dst)
                if ds.st_size == ss.st_size and ds.st_mtime >= ss.st_mtime:
                    skipped += 1
                    continue
            if dry_run:
                copied += 1
                continue
            tmp = dst + ".tmp"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
            copied += 1
        except OSError as exc:                                   # noqa: BLE001
            log(f"WARN 静态资源同步失败 {name}（{type(exc).__name__}）")
    if copied or skipped:
        log(f"静态资源同步：新增/更新 {copied}，跳过未变 {skipped}（共 {len(STATIC_ASSETS)}）")
    return copied


def load_config(conn):
    """配置三级降级：PG → 本地缓存 → 内置默认。"""
    cfg = pg_load_config(conn)
    cache_path = os.path.join(OUT_DIR, "data", "config-cache.json")
    if cfg and (cfg["sites"] or cfg["links"]):
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            tmp = cache_path + ".tmp"
            with io.open(tmp, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, cache_path)
        except OSError:
            pass
        return cfg
    if os.path.exists(cache_path):
        try:
            with io.open(cache_path, encoding="utf-8") as fh:
                cfg = json.load(fh)
            log("配置来源：本地缓存")
            return cfg
        except Exception:                                       # noqa: BLE001
            pass
    log("配置来源：内置默认")
    return {
        "sites": DEFAULT_CHECKIN,
        "links": [{"id": i, "name": n, "desc": d, "url": u, "icon": c, "chip": ch}
                  for i, n, d, u, c, ch in DEFAULT_FRIENDLINKS],
    }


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

    def _put(cat, sub, card):
        cat_buckets[cat].setdefault(sub, []).append(card)

    # 归档卡片按 URL 前缀归类；derive_day 已在卡片上（render 前补齐）
    for c in arch_flat:
        cls = classify_content(c.get("url", ""), c.get("title", ""),
                               c.get("summary", "") or _file_summary(c.get("url", "")))
        c["day"] = derive_day(c.get("url", ""))
        if not cls["matched"]:
            cat_unmatched.append(c.get("url", ""))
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
                _su = c.get("summary", "") or _file_summary(c.get("url", ""))
                if 'bill-audit-master' in c.get('url',''):
                    print(f"  [TRACE-MP] url={c.get('url')!r} raw_su={c.get('summary','')!r} su={len(_su)}cls=tools_test", flush=True)
                cls = classify_content(c.get("url", ""), c.get("title", ""), _su)
                if 'bill-audit-master' in c.get('url',''):
                    print(f"  [TRACE-MP-RESULT] -> {cls['cat']}/{cls['sub']} matched={cls['matched']}", flush=True)
                if not cls["matched"]:
                    cat_unmatched.append(c.get("url", ""))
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
        cls = classify_content(_c["url"], _c.get("title", ""),
                               _c.get("summary", "") or _file_summary(_c["url"]))
        if cls["cat"] == "tools":       # 专题已在工具/行业分类下，不重复进 tools 指南
            continue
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

    # ---- 5.6 同步站点静态资源（自愈，防漏跑 deploy.sh 的 cp 步骤） ----
    sync_static_assets(OUT_DIR, dry_run=args.dry_run)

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
    return 0


if __name__ == "__main__":
    sys.exit(main())
