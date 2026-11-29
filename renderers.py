#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""renderers.py — aihot-v2 构建器渲染层（从 build_v2.py 拆出，T7）。

由 build_v2.py `from renderers import ...` 引入。零行为变化——
拆分前后构建输出经 md5 对比验证一致。
"""
import argparse  # noqa: F401
import datetime  # noqa: F401
import html  # noqa: F401
import io  # noqa: F401
import json  # noqa: F401
import os  # noqa: F401
import re  # noqa: F401
import sys  # noqa: F401

SITE_NAME = "AI 每日晨报"

SITE_SUB = "每日 AI 资讯简报"

NEW_SITE_URL = "https://恭喜发财888.cn:9006/web"

OLD_SITE_URL = "https://恭喜发财888.cn:9004/web"

RECENT_DAYS_IN_TIMELINE = 3                        # 兼容保留（不再用于折叠）

# ==========================================================================
# 信息架构（2026-10-09 重构）
# ==========================================================================
# 分类体系的单一数据源在 taxonomy.py：分类树、前缀匹配规则、排序规则。
# 职责分离：
#   taxonomy.py = 「内容属于哪类、怎么排」（纯逻辑，可独立单测）
#   renderers.py = 「分类长什么样」（只读 CATEGORIES，不做判断）

from taxonomy import (CATEGORIES, CAT_MAP, CAT_KEYS, CAT_COLOR_VAR,
                      sort_cards, period_label)
# 推荐榜渲染层（打分在 tools/rank_engine.py，取数在 tools/rank_builder.py）。
# 单向依赖：rank_render 不import 本模块，故无循环依赖。
# sys.path 必须先加 tools/ —— rank_render 放在 tools/ 下，不能靠项目根查找。
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
from rank_render import (render_rank_pane as _render_rank_pane,
                         RANK_JS as _RANK_JS)

# 文章列表分页：每页固定条数（默认 20）。排序在 taxonomy.sort_cards，
# 分页在 render_category 里按此步长切片，两者共用同一顺序保证翻页不错位。
PAGE_STEP = 20

MORE_BLOCKS = [
    # P0-2 去重（2026-10-18）：mp 935 卡与 cats 分类视图 #insight-wechat 完全重复
    # （href 交集 935），删 more pane 副份，保留分类视图（内容仍可达，DOM 减半）。
    # ("mp", "公众号爆款", "长文精选"),
    ("fund", "基金日报", "日报与群策分析"),
    ("money", "AI 赚钱", "真实案例 / 可实践路径"),
    ("games", "休闲游戏", "纯前端零依赖"),
    ("tools", "更多内容", "同机部署的兄弟站点与工具"),
]


# --------------------------------------------------------------------------
# 工具
# --------------------------------------------------------------------------

def esc(text: str) -> str:
    """渲染前的转义（S5）。"""
    return html.escape(text or "", quote=True)

def _link_attrs(url: str) -> str:
    """链接打开方式：内链同标签导航，外链才开新标签。

    2026-10-16 白闪修复（移动端暗色模式"闪光弹"）：
    原先卡片链接一律 target="_blank"，手机上点文章 = 开新标签，
    浏览器在新页首绘前铺白底，暗色模式下一闪刺眼。
    同源链接改同标签导航后，当前深色页面保留到新页面首绘，不再白闪；
    文章页自带 #v2-home-fab（history.back()）作为返回入口。
    """
    u = (url or "").strip()
    if not u:
        return ""
    same = u.startswith("#") or (u.startswith("/") and not u.startswith("//"))
    if not same and u.lower().startswith("http"):
        parts = u.split("/", 3)
        same = len(parts) > 2 and ("恭喜发财888.cn" in parts[2])
    # 2026-10-21 新标签增强：站内内容页链接补 data-v2-newtab 标记，
    # 由注入层/首页 JS 按视口宽度决定最终打开方式（宽屏新标签 / 窄屏同标签，
    # 保留 10/16 暗色白闪修复）。纯标记零运行时差异，无 JS 时同标签回退。
    if same:
        # 纯锚点（#xxx）不加标记；站内绝对路径（/web/...）才需要可新标签
        if u.startswith("#"):
            return ""
        return ' data-v2-newtab="1"'
    return ' target="_blank" rel="noopener noreferrer"'


EXPIRING_RE = re.compile(
    r"最后一天|即将过期|即将截止|限时|仅此一天|到期提醒|今天截止|明日截止|有效至|截止日期")

CSS_HREF = "/web/aihot-v2.css"

JS_SRC = "/web/aihot-v2.js"
# 分享模块独立成文件：aihot-v2.js 有 20KB 硬预算，分享功能（canvas 卡片图 + 二维码）
# 体量过大，拆出后主脚本仍 15.8KB；qrcode-lite.js 再由 share.js 按需动态加载。
SHARE_JS = "/web/share.js"
# bookmark.js 收藏模块：localStorage 本地书签，列表页 /web/bookmarks.html
BOOKMARK_JS = "/web/bookmark.js"
# 主题风格切换器（4 套模板择一）：独立文件，首页与书架页共用一份实现，
# 避免两处逻辑漂移（历史上书架页主题键与主站不一致 → 用户设置静默丢失）
STYLE_JS = "/web/style-switch.js"
# #465（2026-10-18）：功能 CSS 合并进 v2-extras.css（stats+rank+search），
# 页面不再逐文件引用；SEARCH_CSS 保留常量声明供工具引用，不参与页面链接。
SEARCH_CSS = "/web/search.css"
SEARCH_JS = "/web/search.js"
# #478 P1-1（2026-11-12）：按主题筛选（多值 topics 维度的前端消费方）。
# 独立成文件而非并入 search.js —— 两者的筛选语义正交（见 topic-filter.js 头注释）。
TOPIC_JS = "/web/topic-filter.js"

# 防闪烁主题引导：必须在样式表之前同步执行，首屏即按用户已存偏好渲染（否则浅色用户会先闪一下深色）
# 读取链与 aihot-v2.js 完全一致：aihot_theme_v3 → v2 → v1 → ai-daily-theme → 'auto'
# 第二个维度 data-style（主题风格）同样在此定好，否则刷新时会先闪一下默认风格

# 风格白名单：与 tools/gen_theme_layer.py 的 STYLE_ORDER 必须一致，非法值一律回落 tech
STYLE_BOOT_KEYS = "['tech','minimal','warm','pro']"

THEME_BOOT = (
    "<script>(function(){try{"
    "var KS=['aihot_theme_v3','aihot_theme_v2','aihot_theme_v1','ai-daily-theme'],m='auto';"
    "for(var i=0;i<KS.length;i++){var v=localStorage.getItem(KS[i]);if(v==='auto'||v==='light'||v==='dark'){m=v;break;}}"
    "var t=(m==='light'||m==='dark')?m:"
    "((window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark');"
    "var d=document.documentElement;"
    "d.setAttribute('data-theme-mode',m);d.setAttribute('data-theme',t);"
    # 风格维度：tech 与 :root 基础令牌完全一致 → 即使属性缺失也不会闪，属安全默认值
    "var SS=" + STYLE_BOOT_KEYS + ",sv=localStorage.getItem('aihot_style_v1');"
    "if(SS.indexOf(sv)<0)sv='tech';d.setAttribute('data-style',sv);"
    # 排版模式同样在首屏前定好，避免刷新时先闪一下卡片再变列表
    "var v=(localStorage.getItem('aihot_v2_view')==='list')?'list':'grid';"
    "d.setAttribute('data-view',v);"
    "}catch(e){}})();</script>"
)

# #478-chip 2026-11-12 卡片主题标签（多值 topics 的展示消费方）
# 单一数据源：TOPIC_SHORT 在 topics.py。导入失败降级为空 → 卡片退化为现状，不报错。
try:
    from topics import TOPIC_SHORT as _TOPIC_SHORT
    from topics import TOPIC_ORDER as _TOPIC_ORDER
    from topics import topics_of as _topics_fn
except Exception:                                          # noqa: BLE001
    _TOPIC_SHORT = {}
    _TOPIC_ORDER = []
    _topics_fn = None
# title -> topics 缓存：同一标题在首页会出现多次（timeline/archive/cats 各一份）
_TOPICS_CACHE = {}

# 卡片上最多显示几个主题标签（见模块 docstring ④：实测成本与视觉上限）
_TOPIC_CHIP_MAX = 2


def _topics_for_card(c: dict):
    """取卡片的多值主题；卡片上没带 topics 时按标题补算并缓存。

    渲染层兜底而非在 build_v2 的 _put 里统一写入：build_v2 有 4 处 _put
    调用点，还有 rank/timeline 等不经 _put 的渲染路径 —— 只改一处即可全覆
    盖，将来新增渲染路径也自动生效，不会漏标。
    """
    tp = c.get("topics")
    if tp:
        return tp
    if not _topics_fn:
        return []
    title = c.get("title") or ""
    if not title:
        return []
    hit = _TOPICS_CACHE.get(title)
    if hit is None:
        try:
            hit = _topics_fn(title) or []
        except Exception:                                      # noqa: BLE001
            hit = []
        _TOPICS_CACHE[title] = hit
    return hit


def render_topic_chips(c) -> str:
    """把卡片的多值主题渲染为可点击的主题筛选 chip（c 可以是 dict，也可直接传 key 列表）。

    ⚠️ 刻意用 <button> 而非 <a>：它是「筛选控件」不是导航目标。
       用 <a href="/web/section-x.html"> 会把「命中率仅 15.8%~74.8%」的不同源
       页面当成该文章所在的归档页 → 用户点进去找不到这篇（实测数据见模块
       docstring ①）。多值主题是**维度**，section 页是**单值归档**，两者不等价。
    """
    topics = _topics_for_card(c) if isinstance(c, dict) else (c or [])
    if not topics or not _TOPIC_SHORT:
        return ""
    out = []
    for key in topics[:_TOPIC_CHIP_MAX]:
        label = _TOPIC_SHORT.get(key)
        if not label:
            continue          # 未登记的 key 静默跳过，绝不显示原始英文 key
        out.append('<button class="v2-ttag" type="button" data-topic="%s" '
                   'aria-label="按主题筛选：%s">%s</button>'
                   % (esc(key), esc(label), esc(label)))
    if not out:
        return ""
    return '<div class="v2-ttags">%s</div>' % "".join(out)

def render_card(c: dict) -> str:
    """单条新闻卡（v2-card）。"""
    # 语义色（克制）：编辑精选→important(玫红)；临期措辞→expiring(琥珀)；其余保持中性
    _sem = ""
    if c.get("feature"):
        _sem = ' data-sem="important"'
    elif EXPIRING_RE.search(c.get("title", "") + " " + c.get("summary", "")):
        _sem = ' data-sem="expiring"'
    chip = (f'<span class="v2-chip"{_sem}>{esc(c["chip"])}</span>') if c.get("chip") else ""
    if c.get("url"):
        title = (f'<h3 class="v2-title"><a href="{esc(c["url"])}"{_link_attrs(c["url"])}>'
                 f'{esc(c["title"])}</a></h3>')
    else:
        title = f'<h3 class="v2-title">{esc(c["title"])}</h3>'
    summary = f'<p class="v2-sum">{esc(c["summary"])}</p>' if c.get("summary") else ""
    src = esc(c.get("source") or c.get("meta") or "")
    read = (f'<a class="v2-read" href="{esc(c["url"])}"{_link_attrs(c["url"])}>阅读原文 →</a>'
            ) if c.get("url") else ""
    pv = c.get("pv") or 0
    pv_mini = (f'<span class="v2-pv-mini" title="累计阅读量">{pv}</span>') if pv and pv > 0 else ""
    # #478-chip：主题标签放在 meta 行内、来源左侧（来源=出处，主题=维度，两者不混）
    ttags = render_topic_chips(c)
    meta = (f'<div class="v2-meta">{ttags}<span class="v2-src">{src}</span>'
            f'{pv_mini}{read}</div>')
    # 日期徽标：仅列表模式显示（卡片模式由 CSS 隐藏）。
    # 列表模式按时间倒序浏览，没有日期很难定位内容，故此处输出而非由 JS 补。
    _day = c.get("day") or ""
    _date = ""
    if _day:
        try:
            _d = datetime.date.fromisoformat(_day)
            _date = f'<span class="v2-c-date">{_d.month:02d}-{_d.day:02d}</span>'
        except ValueError:
            _date = ""
    return (f'<article class="v2-card{" is-feature" if c.get("feature") else ""}">'
            f'{_date}{chip}{title}{summary}{meta}</article>')

def render_card_lite(c: dict) -> str:
    """轻量新闻卡（#455 2026-10-17）：分页第 2+ 页使用。

    保留 日期/chip/标题/pv（定位与点击所需），去掉 summary/meta/阅读原文，
    约 150B/张 vs 完整卡 411B（省 63%）。翻页零请求架构不变，
    只是 template 里的卡更紧凑，砍首访传输体积。
    """
    _sem = ""
    if c.get("feature"):
        _sem = ' data-sem="important"'
    elif EXPIRING_RE.search(c.get("title", "") + " " + c.get("summary", "")):
        _sem = ' data-sem="expiring"'
    chip = (f'<span class="v2-chip"{_sem}>{esc(c["chip"])}</span>') if c.get("chip") else ""
    if c.get("url"):
        title = (f'<h3 class="v2-title"><a href="{esc(c["url"])}"{_link_attrs(c["url"])}>'
                 f'{esc(c["title"])}</a></h3>')
    else:
        title = f'<h3 class="v2-title">{esc(c["title"])}</h3>'
    pv = c.get("pv") or 0
    pv_mini = (f'<span class="v2-pv-mini" title="累计阅读量">{pv}</span>') if pv and pv > 0 else ""
    _day = c.get("day") or ""
    _date = ""
    if _day:
        try:
            _d = datetime.date.fromisoformat(_day)
            _date = f'<span class="v2-c-date">{_d.month:02d}-{_d.day:02d}</span>'
        except ValueError:
            _date = ""
    return (f'<article class="v2-card v2-card-lite{" is-feature" if c.get("feature") else ""}">'
            f'{_date}{chip}{title}{pv_mini}</article>')

def render_day_group(day: str, cards, lazy: bool = False, today_label: bool = False) -> str:
    """一个按天分组。"""
    if not cards:
        return ""
    if day:
        d = datetime.date.fromisoformat(day)
        label = f"{d.month}月{d.day}日"
        if today_label:
            label = f"今天 · {label}"
    else:
        label = "未标注日期"
    gid = f"day-{day}" if day else "day-na"
    lazy_attr = ' data-lazy="1"' if lazy else ""
    inner = "".join(render_card(c) for c in cards)
    return (f'<div class="v2-day" id="{esc(gid)}"{lazy_attr}>'
            f'<div class="v2-day-head"><span class="v2-day-date">{esc(label)}</span>'
            f'<span class="v2-day-cnt">{len(cards)} 条</span></div>'
            f'<div class="v2-cards">{inner}</div></div>')

def render_flat_grid(cards) -> str:
    """平铺密集网格（无日期头）——用于「最近归档」，避免 1 条/组的稀疏观感。"""
    if not cards:
        return ""
    return f'<div class="v2-grid">{"".join(render_card(c) for c in cards)}</div>'

def render_block_head(title: str, subtitle: str = "") -> str:
    cnt = f'<span class="v2-cnt">{esc(subtitle)}</span>' if subtitle else ""
    return f'<div class="v2-block-head"><h2 class="v2-h2">{esc(title)}</h2>{cnt}</div>'

def render_block(key: str, title: str, subtitle: str, body: str, idpfx: str = "") -> str:
    """区块容器。同一个 key 可能在一页内出现多次（分类页 + 更多分区），
    调用方必须传 idpfx 保证 id 唯一，否则产生重复 id 属非法 HTML，
    且锚点与 JS 选取只会命中 DOM 中第一次出现的那份。"""
    cnt = f'<span class="v2-cnt">{esc(subtitle)}</span>' if subtitle else ""
    _id = esc((idpfx or "") + key)
    return (f'<section class="v2-block" id="{_id}" data-block-key="{esc(key)}">'
            f'<div class="v2-block-head"><h2 class="v2-h2">{esc(title)}</h2>{cnt}</div>'
            f'{body}</section>')

def render_links(links) -> str:
    out = []
    for lk in links:
        chip = f'<span class="v2-chip">{esc(lk.get("chip") or "")}</span>' if lk.get("chip") else ""
        url = rewrite_anchor(lk.get("url") or "")
        if url.startswith("#"):
            # 站内锚点：不开新标签（原上游磁贴误用 target=_blank 打开页内锚点）
            a = f'<a href="{esc(url)}">{esc(lk["name"])}</a>'
        else:
            a = (f'<a href="{esc(url)}"{_link_attrs(url)}>'
                 f'{esc(lk["name"])}</a>')
        out.append(
            f'<article class="v2-link">{chip}'
            f'<h3 class="v2-link-name">{a}</h3>'
            f'<p class="v2-link-desc">{esc(lk.get("desc") or "")}</p></article>')
    return f'<div class="v2-links">{"".join(out)}</div>'


# 上游 hub 磁贴指向 `index.html#ainews` 这类「老站 SPA 内部锚点」；
# 新站区块 id 已重命名，且锚点目标位于非激活分区内，故需改写到新站锚点。

HREF_REWRITE = {
    # 归档区在新站拆为「最近归档/更早归档」，而 #older 仅在归档超出
    # LATEST_FLAT_IN_TIMELINE(=24) 时渲染——上游 ainews 恰好 24 条时该 id
    # 不存在，锚点即死链（2026-11-17 实测：href="#older" 1 处 / id 定义 0 个）。
    # 改指 #pane=archive：归档 pane 恒存在，且与旧站 #ainews 的语义一致。
    "index.html#ainews": "#pane=archive",
    "index.html#fund": "#fund",
    "index.html#mp": "#insight-wechat",  # P0-2：more pane 的 mp 区块已去重删除，锚点改指 cats 分类视图
    "index.html#money": "#money",
    "index.html#checkin": "#checkin",
    "index.html#games": "#games",
}

def rewrite_anchor(href: str) -> str:
    """把老站 SPA 风格的 index.html#x 改写成新站可直接跳转的锚点。"""
    h = (href or "").strip()
    if h in HREF_REWRITE:
        return HREF_REWRITE[h]
    if h.startswith("index.html#"):
        return "#" + h.split("#", 1)[1]
    return h


# --------------------------------------------------------------------------
# 子页同步：卡片链接多为 /web/xxx.html，这些子页只存在于上游目录。
# 子页为自包含单文件（样式内联、无外链资源），故只需复制 HTML + favicon。
# --------------------------------------------------------------------------

def render_checkin(sites, stats, idpfx: str = "") -> str:
    """每日签到模块。

    ⚠️ 本模块会在同一页面内被渲染多次（工具分类「效率工具与签到」+ 顶部
    「工具与签到」分区）。因此有两条硬约束，违反任一即导致第二份变「死」：
      ① 所有内部 id 必须加 idpfx 前缀，否则页面出现重复 id（非法 HTML）；
      ② JS 端必须按 data-* 属性用 $all 选取，不能用 getElementById /
         querySelector —— 那只返回 DOM 中第一次出现的元素，第二次渲染出来的
         按钮永远绑不到事件。（2026-10-10 修复：此前用户在「工具与签到」
         分区点击签到完全无反应，根因即此。）
    """
    _p = esc(idpfx or "")
    stats_html = (
        '<div class="v2-stats v2-stats--inline">'
        f'<div class="v2-stat"><b id="{_p}g-points" data-stat="points">0</b>'
        '<span>累计积分 / 魔粒</span></div>'
        f'<div class="v2-stat"><b id="{_p}g-tokens" data-stat="tokens">0</b>'
        '<span>累计万 Token</span></div>'
        f'<div class="v2-stat"><b id="{_p}g-days" data-stat="days">0</b>'
        '<span>累计签到天数</span></div>'
        '</div>'
        '<p class="v2-tip">点击「签到」即累计；数据仅保存在本浏览器（localStorage），'
        '换设备不共享。额度以各官网为准。</p>')
    cards = []
    for s in sites:
        sid = esc(s["id"])
        auto_cls = " is-auto" if s.get("auto") else ""
        tag = "自动到账" if s.get("auto") else "手动签到"
        # 语义色：自动到账 = 正常态（绿）；手动签到保持中性
        tag_sem = ' data-sem="normal"' if s.get("auto") else ""
        cards.append(
            f'<div class="v2-site" id="{_p}card-{sid}" data-site-id="{sid}">'
            f'<div class="v2-site-head"><span class="v2-favicon">{esc(s.get("initial") or "")}</span>'
            f'<a class="v2-site-name" href="{esc(s["url"])}" target="_blank"'
            f' rel="noopener noreferrer">{esc(s["name"])}</a>'
            f'<span class="v2-tag"{tag_sem}>{esc(tag)}</span></div>'
            f'<div class="v2-reward">{esc(s.get("reward") or "")}</div>'
            f'<div class="v2-deadline">活动截止：{esc(s.get("deadline") or "")}</div>'
            f'<div class="v2-note">{esc(s.get("note") or "")}</div>'
            f'<div class="v2-site-row">'
            f'<span class="v2-cum">累计获得 <b id="{_p}cum-{sid}" data-cum="{sid}">0</b>'
            f' {esc(s.get("unit") or "")}</span>'
            f'<span class="v2-cum">连续 <b id="{_p}streak-{sid}" data-streak="{sid}">0</b> 天</span></div>'
            f'<button class="v2-btn{auto_cls}" id="{_p}btn-{sid}" type="button"'
            f' data-site-id="{sid}" data-url="{esc(s["url"])}">'
            f'{"记录今日领取" if s.get("auto") else "签到"}</button></div>')
    return (stats_html + f'<div class="v2-sites">{"".join(cards)}</div>'
            + '<p class="v2-tip"><button class="v2-export" type="button" '
            + 'title="导出本浏览器保存的签到数据为 JSON">导出签到数据</button>'
            + '<span class="v2-tip-sep">·</span>'
            + '<button class="v2-reset" type="button" '
            + 'title="清空本浏览器保存的签到数据">清空本地签到数据</button></p>')

# --------------------------------------------------------------------------
# 信息架构组件（2026-10-09 重构）
# --------------------------------------------------------------------------
# 排版层级：分类 pane → 子类筛选 tab → 卡片网格 → 加载更多
# 分类色克制使用：仅 3px 左边框 + chip 底色，正文一律中性灰阶（避免彩色卡片造成视觉噪音）

def render_cat_nav(cats_html_meta, cat_subs=None) -> str:
    """侧边栏分类导航（桌面固定 / 移动横向滚动 chips 由 CSS 控制同一份 DOM）。

    cats_html_meta: [(cat_key, count), ...] —— count 用于在分类名后显示条目数。
    cat_subs: {cat_key: set(sub_key)} —— 该分类下真实存在的子类集合。

    ⚠️ 只渲染**真实有内容的子类**。否则会出现死链：
    侧栏写死 12 个子类，但页面只有 6 个分组有内容，
    另外 6 个（如 news-monthly）点击后找不到对应 id → 点了没反应。
    """
    counts = dict(cats_html_meta or [])
    subs_map = cat_subs or {}
    items = []
    for c in CATEGORIES:
        key = c["key"]
        # B2 修复（2026-10-18）：只渲染**有内容面板**的分类。
        # cat_counts 由调用方构造，仅含 n>0 或有 cat_extra 附件的分类；
        # CATEGORIES 里定义但当前窗口无文章的分类（如 shopping/travel）
        # 若也渲染入口，点进去 #cat-<key> 锚点不存在 = 死链（QA B2 实测定性）。
        # 有内容时入口自动恢复（自愈），无需人工干预。
        if key not in counts:
            continue
        n = counts.get(key)
        cnt = f'<span class="v2-nav-cnt">{n}</span>' if n else ""
        kids = ""
        _have = subs_map.get(c["key"]) if c["children"] else None
        if c["children"]:
            # 二级子类链接必须指向该分类下真实存在的分组 id（cat_key-sub_key），
            # 不能沿用大类的 #cat-<key>，否则 12 个子类链接会全部落到同一个位置。
            kid_items = "".join(
                f'<li><a class="v2-nav-sub" href="#{esc(c["key"] + "-" + sub["key"])}"'
                f' data-cat="{esc(c["key"])}" data-sub="{esc(sub["key"])}"'
                f' data-has-sub="1">{esc(sub["title"])}</a></li>'
                for sub in c["children"]
                # 该分类完全没有子类数据时（_have 为空集合）不渲染二级，
                # 有数据时只渲染真实存在的子类
                if _have and sub["key"] in _have)
            kids = f'<ul class="v2-nav-kids">{kid_items}</ul>'
        # 兜底桶入口（sub=None，如 tools 的「其他」）：它不在 CATEGORIES 的
        # children 里，上面那圈 for sub in c["children"] 永远遍历不到 →
        # 页面上有区块却没有侧栏入口，读者点不进这批文章。
        # 用 None 作为哨兵传进来，锚点与区块 id 统一为 `<cat>-none`。
        if _have and None in _have:
            kid_other = (f'<li><a class="v2-nav-sub" href="#{esc(key + "-none")}"'
                         f' data-cat="{esc(key)}" data-sub=""'
                         f' data-has-sub="1">其他</a></li>')
            kids = kids.replace("</ul>", kid_other + "</ul>") if kids \
                else f'<ul class="v2-nav-kids">{kid_other}</ul>'
        items.append(
            f'<li class="v2-nav-item" data-cat="{esc(key)}"'
            f' style="--cat-color:{CAT_COLOR_VAR.get(c["color"], "var(--v2-accent)")}">'
            f'<a class="v2-nav-link" href="#cat-{esc(key)}" data-cat="{esc(key)}"'
            f' data-has-sub="0">'
            f'<span class="v2-nav-txt">{esc(c["title"])}</span>{cnt}</a>{kids}</li>')
    return f'<ul class="v2-nav-list">{"".join(items)}</ul>'


def render_period_tabs(cat_key: str, subs_meta) -> str:
    """子类筛选 tab（资讯中心的 日报/周报/月报/季报 即此）。

    subs_meta: [(sub_key, title, count), ...]
    第一个为「全部」；count 为 0 的子类仍显示但标记为空，避免"内容不见了"的困惑。
    """
    cat = CAT_MAP.get(cat_key)
    if not cat or not cat["children"]:
        return ""
    btns = [f'<button class="v2-tab is-on" type="button" role="tab"'
            f' aria-selected="true" data-sub="">'
            f'<span>全部</span><b>{sum(n for _k, _t, n in subs_meta)}</b></button>']
    # 只渲染有内容的子类 tab：空 tab 点了不会切换任何分组 → 等于"点了没反应"
    for sk, st, n in subs_meta:
        if not n:
            continue
        btns.append(
            f'<button class="v2-tab" type="button" role="tab" aria-selected="false"'
            f' data-sub="{esc(sk)}">'
            f'<span>{esc(st)}</span><b>{n}</b></button>')
    return ('<div class="v2-tabs" role="tablist"'
            f' aria-label="{esc(cat["title"])}分类筛选">{"".join(btns)}</div>')


def render_mode_switch() -> str:
    """卡片/列表 排版模式切换器（SVG 图标内联，避免外部依赖）。

    切换状态由 JS 写到 <html data-view>，CSS 纯选择器切换 —— 不重排 DOM。
    因此本切换器只需渲染一次，多个位置复用同一份DOM 即可。
    """
    return ('<div class="v2-mode" role="group" aria-label="排版模式切换">'
            '<button class="v2-mode-btn is-on" type="button" data-mode="grid"'
            ' aria-pressed="true" aria-label="卡片模式" title="卡片模式">'
            '<svg viewBox="0 0 24 24" width="15" height="15" fill="none"'
            ' stroke="currentColor" stroke-width="2" stroke-linecap="round"'
            ' stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/>'
            '<rect x="14" y="3" width="7" height="7"/><rect x="3" y="14"'
            ' width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>'
            '</button>'
            '<button class="v2-mode-btn" type="button" data-mode="list"'
            ' aria-pressed="false" aria-label="列表模式" title="列表模式">'
            '<svg viewBox="0 0 24 24" width="15" height="15" fill="none"'
            ' stroke="currentColor" stroke-width="2" stroke-linecap="round"'
            ' stroke-linejoin="round"><path d="M8 6h13M8 12h13M8 18h13"/>'
            '<circle cx="4" cy="6" r="1" fill="currentColor" stroke="none"/>'
            '<circle cx="4" cy="12" r="1" fill="currentColor" stroke="none"/>'
            '<circle cx="4" cy="18" r="1" fill="currentColor" stroke="none"/>'
            '</svg></button></div>')


# 专题入口（IA 轴 1 落地）。6 个专题由 topics_pages.py 生成聚合页，
# 此处硬编码入口清单而不 import topics_pages：渲染层不该依赖生成脚本，
# 且清单变更频率低（新增专题时同步改这里 + topics_pages.PAGES 即可）。
TOPIC_ENTRIES = [
    ("d11", "双11 决策", "从领国补到开价保"),
    ("ai-office", "AI 办公提效", "哪些工具真省时间"),
    ("family-care", "家庭照护", "老人、家务、健康"),
    ("digital-buy", "数码选购", "先定用途再定预算"),
    ("phone-cluster", "手机集群 DIY", "旧手机的二次利用"),
    ("fund-asset", "基金与资产", "定投与再平衡"),
]


def _render_topics_nav() -> str:
    items = "".join(
        '<a class="v2-topic-card" href="/web/topic-%s.html">'
        '<span class="v2-topic-t">%s</span>'
        '<span class="v2-topic-d">%s</span></a>' % (k, t, d)
        for k, t, d in TOPIC_ENTRIES
    )
    return ('<nav class="v2-topics" aria-label="专题">'
            '<p class="v2-topics-hd">专题<span>按议题组织，不是按时间</span></p>'
            '<div class="v2-topics-grid">' + items + '</div></nav>')


# 主题归档入口（12 个，与「议题专题」6 个是两个正交维度）：
#   topic-*.html   = 按议题组织，人工定义 + 主线阅读顺序
#   section-*.html = 按主题归档，全量文章单值归类，无遗漏
# 这里刻意用紧凑 chips 而非卡片，与上方专题卡片形成视觉层级差异。
SECTION_ENTRIES = [
    ("ai-tools", "AI 工具与办公"), ("tech", "科技产业"), ("digital", "数码选购"),
    ("health", "健康照护"), ("gov", "政务权益"), ("finance", "家庭财务"),
    ("home", "居家生活"), ("career", "职场副业"), ("life", "生活实用"),
    ("education", "教育学习"), ("travel", "出行游玩"), ("misc", "综合观点"),
]


# #478-tfnav 2026-11-12 按主题筛选入口（多值维度，与归档页入口分离）
def _render_topic_filter_nav() -> str:
    """12 个主题筛选 chips（多选叠加，AND 语义）。

    与 _render_section_nav 的区别见 _section_nav 下方注释：
      section = 「这个主题下有哪些文章」→ 跳归档页（单值、全量）
      filter  = 「我要看同时属于这几类的文章」→ 就地筛选（多值、可叠加）
    两者共用 data-topic / 同一套 TOPIC_SHORT，视觉上刻意保持轻量（单行，
    溢出横向滑动）以与上方专题卡片、归档 chips 形成层级差。
    """
    if not _TOPIC_SHORT:
        return ""
    chips = "".join(
        '<button class="v2-tf-chip" type="button" data-topic="%s" '
        'aria-label="按主题筛选：%s">%s</button>' % (esc(k), esc(v), esc(v))
        for k, v in ((_k, _TOPIC_SHORT.get(_k)) for _k in _TOPIC_ORDER if _TOPIC_SHORT.get(_k))
    )
    return ('<nav class="v2-tfnav" aria-label="按主题筛选">'
            '<p class="v2-tfnav-hd">按主题筛选<span>可多选叠加（例：AI 且 健康）</span></p>'
            '<div class="v2-tfnav-row">' + chips + '</div></nav>')

def _render_section_nav() -> str:
    chips = "".join(
        '<a class="v2-sect-chip" href="/web/section-%s.html">%s</a>' % (k, t)
        for k, t in SECTION_ENTRIES
    )
    return ('<nav class="v2-sects" aria-label="主题归档">'
            '<p class="v2-sects-hd">按主题浏览<span>全量归类，每篇只属一个主题</span></p>'
            '<div class="v2-sects-row">' + chips + '</div></nav>')


def render_cat_pane(cat_key: str, groups, extra_tail: str = "", lazy: bool = False) -> str:
    """一个分类 pane。

    groups: [(sub_key|None, cards), ...] —— 已由 build_v2 排好序（时间倒序）。
    渲染为：分类头（标题+描述）→ 周期筛选 tab → 按子类分组的卡片网格 → 加载更多。
    """
    cat = CAT_MAP.get(cat_key)
    if not cat:
        return ""
    color = CAT_COLOR_VAR.get(cat["color"], "var(--v2-accent)")
    total = sum(len(cards) for _sk, cards in groups)

    subs_meta = []
    if cat["children"]:
        for sub in cat["children"]:
            n = 0
            for sk, cards in groups:
                if sk == sub["key"]:
                    n = len(cards)
            subs_meta.append((sub["key"], sub["title"], n))

    # 分类头：左侧标题区+ 右侧模式切换器（固定在分类头，滚动时位置固定易发现）
    head = (f'<div class="v2-cat-head">'
            f'<div class="v2-cat-headmain">'
            f'<h2 class="v2-cat-title">{esc(cat["title"])}</h2>'
            f'<p class="v2-cat-desc">{esc(cat["desc"])}</p>'
            f'<span class="v2-cat-cnt">{total} 篇 · 最新发布在前</span>'
            f'</div>{render_mode_switch()}</div>')
    tabs = render_period_tabs(cat_key, subs_meta)

    # 按子类分组渲染；每组带 data-sub 供筛选
    secs = []
    for sk, cards in groups:
        if not cards:
            continue
        label = period_label(sk) if sk else ""
        sub_head = (f'<div class="v2-sub-head"><h3 class="v2-sub-title">{esc(label)}</h3>'
                    f'<span class="v2-sub-cnt">{len(cards)} 篇</span></div>'
                    if label and cat["children"] else "")
        # 分页与排序同源：cards 已由 sort_cards 排成「发布时间倒序 → 文件名倒序」，
        # 这里只做纯切片，每页 PAGE_STEP(20) 张，因此翻页顺序与排序严格一致。
        # 全部页一次性渲染进 DOM（每页包一层 data-page），JS 只显示当前页——
        # 沿用本站「单文件、零请求」的架构，翻页不产生网络往返。
        total_pages = (len(cards) + PAGE_STEP - 1) // PAGE_STEP
        # P1-1 (2026-10-16): page 1 static in .v2-grid-stage; pages 2..N wrapped
        # in <template data-page> - never enter the DOM until their page is
        # shown (first-paint DOM nodes -98%: 1977 cards -> 20). Page turn clones
        # template content in JS (zero network, HTML stays server-rendered).
        stage, tpls = [], []
        for pi in range(total_pages):
            page_cards = cards[pi * PAGE_STEP:(pi + 1) * PAGE_STEP]
            # #455 (2026-10-17): page 1 完整卡（首屏体验），2+ 页用轻量卡砍传输
            # 2026-10-20 (A): lazy 分类把全部页（含 page 1）放进 <template>，
            # 减少 index.html 内联 HTML ~300KB。showCat 当选中该类时才克隆 page 1。
            if pi == 0 and not lazy:
                body = "".join(render_card(c) for c in page_cards)
                stage.append('<div class="v2-grid" data-page="1">%s</div>' % body)
            else:
                render_fn = render_card if pi == 0 else render_card_lite
                body = "".join(render_fn(c) for c in page_cards)
                tpls.append('<template data-page="%d"><div class="v2-grid" data-page="%d">%s</div></template>'
                            % (pi + 1, pi + 1, body))
        grid = '<div class="v2-grid-stage">%s</div>%s' % ("".join(stage), "".join(tpls))
        if total_pages > 1:
            grid += render_pagination(cat_key, total_pages, len(cards))
        # id 供 subnav锚点使用（buildSubnav 按 .v2-cat-sec[id] 生成）
        # 有子类 → 给 id 供 subnav 锚点；无子类（兜底分组）→ 不给 id，
        # 否则 subnav 会把 data-sub 的英文 key（tools-all）暴露给用户
        if sk:
            secs.append(f'<section class="v2-cat-sec" id="{esc(cat_key + "-" + sk)}"'
                        f' data-sub="{esc(sk)}">{sub_head}{grid}</section>')
        else:
            secs.append(f'<section class="v2-cat-sec" data-sub="">'
                        f'{sub_head}{grid}</section>')

    if not total:
        secs.append('<p class="v2-empty">该分类暂无内容</p>')

    # ⚠️ id 必须与侧边栏 href="#cat-<key>" 严格对应。
    # 之前漏了id，导致 5 个分类链接全是死链、点击毫无响应。
    lazy_attr = ' data-lazy="1"' if lazy else ''
    return (f'<div class="v2-pane" id="cat-{esc(cat_key)}" data-cat="{esc(cat_key)}"{lazy_attr}'
            f' style="--cat-color:{color}">{head}{tabs}'
            f'{"".join(secs)}{extra_tail}</div>')


def render_pagination(cat_key: str, total_pages: int, total_cards: int) -> str:
    """文章列表页码导航（2026-10-13 起，替代原「加载更多」无限滚动）。

    页码采用省略号折叠：首尾页 + 当前页 ±1 恒显，中间超出部分收成「…」。
    每个按钮带 data-page，由 aihot-v2.js 的 .v2-pager 点击分支切换显示页。
    翻页纯前端切换（所有页已渲染在 DOM 中），与站点单文件零请求架构一致。
    """
    cur = int(((render_pagination._cur or {}).get(cat_key)) or 1)
    cur = max(1, min(cur, total_pages))

    shown = []
    if total_pages <= 9:
        shown = list(range(1, total_pages + 1))
    else:
        for p in (1, cur - 1, cur, cur + 1, total_pages):
            if 1 <= p <= total_pages and p not in shown:
                shown.append(p)
        shown.sort()

    def _btn(p):
        cls = "v2-page" + (" is-cur" if p == cur else "")
        return ('<a class="%s" href="#cat-%s" data-page="%d" %s>%d</a>'
                % (cls, esc(cat_key), p, 'aria-current="page"' if p == cur else "", p))

    pages_html = []
    prev_shown = 0
    for p in shown:
        if prev_shown and p - prev_shown > 1:
            pages_html.append('<span class="v2-page-gap">…</span>')
        pages_html.append(_btn(p))
        prev_shown = p

    prev_btn = ('<a class="v2-page v2-page-edge" href="#cat-%s" data-page="prev"'
                ' aria-label="上一页">%s</a>'
                % (esc(cat_key), '&lsaquo;' if cur > 1 else '&lsaquo;'))
    next_btn = ('<a class="v2-page v2-page-edge" href="#cat-%s" data-page="next"'
                ' aria-label="下一页">%s</a>'
                % (esc(cat_key), '&rsaquo;'))
    if cur <= 1:
        prev_btn = '<span class="v2-page v2-page-edge is-disabled" aria-disabled="true">&lsaquo;</span>'
    if cur >= total_pages:
        next_btn = '<span class="v2-page v2-page-edge is-disabled" aria-disabled="true">&rsaquo;</span>'

    return ('<nav class="v2-pager" data-cat="%s" data-total="%d" aria-label="文章分页">'
            '<span class="v2-pager-info">%d 篇 · 第 %d/%d 页</span>'
            '<div class="v2-pager-pages">%s%s%s</div>'
            '</nav>'
            % (esc(cat_key), total_pages, total_cards, cur, total_pages,
               prev_btn, "".join(pages_html), next_btn))


render_pagination._cur = {}


def render_page(ctx: dict) -> str:
    ver = ctx.get("build_ver") or "0"

    timeline_days = ctx.get("timeline_html") or '<p class="v2-empty">暂无内容</p>'
    archive_days = ctx.get("archive_html") or '<p class="v2-empty">暂无归档</p>'

    # ---- 推荐榜（2026-10-10 新增）----
    # ctx["rank_payloads"]: {board_key: board_payload}，由 build_v2 调
    # tools/rank_builder.build_all() 产出。本层只渲染，不做打分。
    _rank_payloads = ctx.get("rank_payloads") or {}
    rank_html = _render_rank_pane(_rank_payloads, ctx.get("rank_boards_meta"))
    # 性能优化（2026-11-29 A1）：取消内联 AIHOT_RANK 全局数据（raw 25.6KB / gz 6.3KB）。
    # 榜单面板仍由 _render_rank_pane 服务端渲染为静态 DOM，首屏体验不变；tab 切换只切
    # hidden；仅当某榜未服务端渲染时 rank.js ensureBoard() 才 fetch /web/data/rank.json。

    # ---- 信息架构（2026-10-09 重构）----
    # ctx["cat_groups"]: {cat_key: [(sub_key|None, [cards已排序]), ...]}
    # ctx["cat_extra"] : {cat_key: 追加 HTML（如工具站的友情链接、签到）}
    cat_groups = ctx.get("cat_groups") or {}
    cat_extra = ctx.get("cat_extra") or {}
    cat_counts = []
    cat_panes = []
    first_cat_ck = None
    for ck in CAT_KEYS:
        groups = cat_groups.get(ck) or []
        n = sum(len(cards) for _sk, cards in groups)
        # 分类被显式禁用（无内容且无附加模块）则不渲染空壳
        if not n and not cat_extra.get(ck):
            continue
        cat_counts.append((ck, n))
        if first_cat_ck is None:
            first_cat_ck = ck
    for ck in CAT_KEYS:
        groups = cat_groups.get(ck) or []
        if not groups and not cat_extra.get(ck):
            continue
        is_lazy = (ck != first_cat_ck)
        cat_panes.append(render_cat_pane(ck, groups, cat_extra.get(ck, ""), lazy=is_lazy))
    # 收集每个分类下真实存在的子类（用于侧栏只渲染有效链接）
    _subs_real = {}
    for _ck, _groups in cat_groups.items():
        _subs_real[_ck] = {_sk for _sk, _cards in _groups if _sk}
    cat_nav_html = render_cat_nav(cat_counts, _subs_real)
    # 首个有内容的分类默认激活
    first_cat = cat_counts[0][0] if cat_counts else CAT_KEYS[0]

    # 统计改为「分类维度」——与新信息架构一致，不再是「今日/归档/公众号/基金」
    _all_n = sum(n for _ck, n in cat_counts)
    _stat_pairs = [(str(_all_n), "内容总数")] + [
        (str(n), CAT_MAP[ck]["title"]) for ck, n in cat_counts]
    stats_html = "".join(
        f'<div class="v2-stat"><b>{esc(n)}</b><span>{esc(lbl)}</span></div>'
        for n, lbl in _stat_pairs)

    more_parts = []
    for key, title, sub in MORE_BLOCKS:
        body = ctx["blocks"].get(key)
        if body:
            more_parts.append(render_block(key, title, sub, body))
    more_parts.append(render_block("checkin", "每日签到", "免费积分 / Token 收割",
                                   render_checkin(ctx["sites"], None)))
    more_parts.append(render_block("friendlinks", "友情链接",
                                   f"我的个人项目 · 共 {len(ctx['links'])} 个",
                                   render_links(ctx["links"])))
    if ctx["blocks"].get("special"):
        more_parts.append(render_block("special", "专题报告",
                                       "深度分析 · 持续更新",
                                       ctx["blocks"]["special"]))
    more_html = "".join(more_parts)

    checkin_json = json.dumps(ctx["sites"], ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark" data-theme-mode="auto" data-style="tech" style="background-color:light-dark(#f7f8fa,#101418)">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#101418" id="v2theme-color">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="晨报">
<!--v2mobile-path-->
<meta name="description" content="{esc(SITE_NAME)} · {esc(SITE_SUB)}（重构版）">
<title>{esc(SITE_NAME)} · {esc(ctx['date_cn'])}</title>
{THEME_BOOT}
<link rel="stylesheet" href="{CSS_HREF}?v={ver}">
<link rel="stylesheet" href="/web/v2-extras.css?v={ver}">
<script>window.AIHOT_V2_CHECKIN={checkin_json};</script>
<script src="/web/stats.js?v={ver}" defer></script>
</head>
<body>
<header class="v2-head" id="v2head">
  <div class="v2-head-inner">
    <a class="v2-brand" href="/web/">{esc(SITE_NAME)}</a>
    <nav class="v2-seg" id="v2seg" role="tablist" aria-label="内容分区">
      <button class="v2-seg-btn" role="tab" aria-selected="false" data-pane="server-diy">DIY 专栏</button>
      <button class="v2-seg-btn" role="tab" aria-selected="false" data-pane="timeline">今日速览</button>
      <button class="v2-seg-btn" role="tab" aria-selected="false" data-pane="rank">推荐榜</button>
      <button class="v2-seg-btn is-on" role="tab" aria-selected="true" data-pane="cats">分类浏览</button>
      <button class="v2-seg-btn" role="tab" aria-selected="false" data-pane="archive">全量归档</button>
      <button class="v2-seg-btn" role="tab" aria-selected="false" data-pane="more">更多</button>
      <!-- P2-1a 2026-10-18：当时 stats/more 是空壳 pane（7→5）。
           2026-10-20：more pane 已充实为 6 个区块（专题报告 23 / AI 赚钱 18 /
           休闲游戏 8 / 更多内容 7 / 每日签到 / 友情链接 12），
           已回到主导航（5→6）；stats 仍仅保留深链与页脚入口。 -->
    </nav>
    <button class="v2-navtoggle" id="v2navtoggle" type="button"
      aria-label="展开分类导航" aria-expanded="false">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
        stroke-width="2" stroke-linecap="round"><path d="M3 6h18M3 12h18M3 18h18"/></svg>
    </button>
    <div class="v2-head-tools">
      <span class="v2-upd" id="v2upd">{esc(ctx['built_at'])}</span>
      <button class="v2-qr-link" type="button" data-scan-share="/web/" data-title="{esc(SITE_NAME)}"
        aria-label="扫码分享本站" title="扫码分享（微信扫一扫直达）">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round"><path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3z"/><path d="M14 14h3v3h-3zM20 14h1v1h-1zM14 20h1v1h-1zM18 18h3v3h-3z"/></svg>
      </button>
      <a class="v2-bm-link" href="/web/bookmarks.html" aria-label="我的收藏" title="我的收藏"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg></a>
      <!-- #476 2026-11-12：原 🌗 深浅色 + 🎨 主题风格两个按钮合并为单一「外观」入口。
           点开二选（深浅色 / 主题风格），两套设置互不影响：深浅色写
           aihot_theme_v3 + data-theme，风格写 aihot_style_v1 + data-style
           （style-switch.js 契约明写与 data-theme 正交）。
           面板由 aihot-v2.js 的 buildAppearancePanel() 运行时创建，面板内两行
           仍是 [data-v2-theme-btn] / [data-v2-style-btn] → 交互完全复用既有
           document 级事件委托，与抽屉那份实现同构、天然一致。 -->
      <button class="v2-appearance" id="v2appearance" type="button" data-v2-appearance-btn
        aria-label="外观设置" aria-haspopup="true" aria-expanded="false"
        title="外观（深浅色 / 主题风格）"><svg viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="2" stroke-linecap="round"
        aria-hidden="true"><path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.2"/><circle cx="8" cy="17" r="2.2"/></svg></button>
    </div>
  </div>
  <div class="v2-navdrawer" id="v2navdrawer" hidden>
    <nav class="v2-navdrawer-inner" id="v2navdrawer-inner" aria-label="分类导航"></nav>
  </div>
</header>

<section class="v2-hero">
  <div class="v2-hero-inner">
    <h1 class="v2-h1">{esc(SITE_NAME)}</h1>
    <p class="v2-hero-sub">{esc(ctx['date_cn'])} · {esc(SITE_SUB)}</p>
    <div class="v2-stats">{stats_html}</div>
  </div>
</section>

<main class="v2-main">
  <div class="v2-pane" data-pane="server-diy">
    {ctx.get('diy_html', '')}
  </div>
  <div class="v2-pane" data-pane="timeline">
    {timeline_days}
  </div>
  <div class="v2-pane" data-pane="rank">
    {rank_html}
  </div>
  <div class="v2-pane" data-pane="archive">
    <template id="v2-archive-tpl">
    <div class="v2-cat-head">
      <div class="v2-cat-headmain">
        <h2 class="v2-cat-title">全量归档</h2>
        <p class="v2-cat-desc">全部内容按时间倒序平铺，不分类</p>
        <span class="v2-cat-cnt">{len(ctx.get("archive_items") or [])} 篇 · 按时间倒序</span>
      </div>
      {render_mode_switch()}
    </div>
    {ctx.get('archive_intro_html', '')}
    {archive_days}
    </template>
  </div>
  <div class="v2-pane is-on" data-pane="cats">
    {_render_topics_nav()}
    {_render_topic_filter_nav()}
    {_render_section_nav()}
    <div class="v2-shell">
      <aside class="v2-side" aria-label="分类导航">
        <div class="v2-side-sticky">
          <p class="v2-side-title">内容分类</p>
          {cat_nav_html}
        </div>
      </aside>
      <div class="v2-content" id="v2content">
        {"".join(cat_panes)}
      </div>
    </div>
  </div>
  <div class="v2-pane" data-pane="stats" id="stats-pane">
    <div class="stats-wrap" id="statsWrap">
      <div class="stats-head">
        <h2 class="stats-title">站点统计</h2>
        <span class="stats-updated" id="statsUpdated">加载中…</span>
      </div>
      <div class="stats-kpi" id="statsKpi"></div>
      <div class="stats-section">
        <h3>近 30 天 PV 趋势</h3>
        <div class="stats-chart" id="statsDailyChart"></div>
      </div>
      <div class="stats-section">
        <h3>按分类分布</h3>
        <div class="stats-chart" id="statsCatChart"></div>
      </div>
      <div class="stats-section">
        <h3>累计阅读 TOP 50</h3>
        <div id="statsTopList"></div>
      </div>
    </div>
  </div>
  <div class="v2-pane" data-pane="more">
    <template id="v2-more-tpl">{more_html}</template>
  </div>
</main>

<footer class="v2-foot">
  <div class="v2-foot-inner">
    <p class="v2-foot-nav"><a href="#pane=more" data-jump="special">专题报告</a><span aria-hidden="true">·</span><a href="#pane=more" data-jump="money">AI 赚钱</a><span aria-hidden="true">·</span><a href="#pane=more" data-jump="games">休闲游戏</a><span aria-hidden="true">·</span><a href="#pane=more" data-jump="tools">更多内容</a><span aria-hidden="true">·</span><a href="#pane=more" data-jump="checkin">每日签到</a><span aria-hidden="true">·</span><a href="#pane=more" data-jump="friendlinks">友情链接</a><span aria-hidden="true">·</span><a href="#pane=stats">站点统计</a><span aria-hidden="true">·</span><a href="/web/ai-apps.html">AI 应用目录</a><span aria-hidden="true">·</span><a href="/web/apps-all.html">全部应用</a><span aria-hidden="true">·</span><a href="/web/bookmarks.html">我的书签</a></p>
    <p>数据来源 AI HOT · 每日 0 / 9 / 18 点构建 · 构建于 {esc(ctx['built_at'])}</p>
  </div>
</footer>

<a class="v2-top" id="v2top" href="#" aria-label="返回顶部">↑</a>
<script src="{JS_SRC}?v={ver}" defer></script>
<script src="{STYLE_JS}?v={ver}" defer></script>
<script src="{SHARE_JS}?v={ver}" defer></script>
<script src="{BOOKMARK_JS}?v={ver}" defer></script>
<script src="{_RANK_JS}?v={ver}" defer></script>
<script src="{SEARCH_JS}?v={ver}" defer></script>
<script src="{TOPIC_JS}?v={ver}" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
