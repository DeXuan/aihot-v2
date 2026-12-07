#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rank_render.py — 推荐榜 HTML 渲染层

职责边界
--------
* **打分**在 tools/rank_engine.py；**取数 + 降级**在 tools/rank_builder.py；
  本模块**只负责把已算好的payload 转成 HTML**。
  三层各自可单测：引擎测数值、编排测降级、渲染测标记。

DOM 契约（spec/dom-contract.md §7）
------------------------------------
    <section class="v2-block v2-rank-block" id="rank-{key}" data-rank-board="{key}">
      <div class="v2-block-head">
        <h2 class="v2-h2">标题</h2><span class="v2-cnt">副标题</span>
        <div class="v2-rank-tabs" role="tablist">…</div>
      </div>
      <p class="v2-rank-note">降级提示（无则不输出）</p>
      <ol class="v2-rank-list">
        <li class="v2-rank-item" data-rank="1">
          <span class="v2-rank-no">1</span>
          <div class="v2-rank-body">
            <h3 class="v2-title"><a href="…">…</a></h3>
            <p class="v2-sum">…</p>
            <div class="v2-rank-meta">
              <span class="v2-chip" data-sem="time">分类</span>
              <span class="v2-src">来源</span><span class="v2-c-date">10-08</span>
            </div>
          </div>
          <div class="v2-rank-score"><b>87.4</b><span>分</span></div>
        </li>
      </ol>
    </section>

⚠️ 复用而非新增类名：.v2-title / .v2-sum / .v2-chip / .v2-src / .v2-c-date /
   .v2-read 全部沿用现有卡片样式，榜单条目与普通卡片视觉一致（风格统一铁律）。
   只有名次徽章与分数是新类（.v2-rank-no / .v2-rank-score）。

⚠️ 不用红涨绿跌（那是 A 股行情榜的约定），名次徽章用站点既有的
   --v2-amber / --v2-ink2 / --v2-cat-amber / --v2-ink3 语义色。
"""

import datetime
import html

__all__ = ["render_rank_pane", "render_rank_board", "render_rank_item",
           "RANK_JS", "RANK_CSS", "esc"]

RANK_CSS = "/web/rank.css"
RANK_JS = "/web/rank.js"

# Top 3 用语义色，4~10 中性灰。不用红绿（行情约定，榜单不适用）
_MEDAL_SEM = {1: "time", 2: "data", 3: "time"}


def esc(text):
    """转义。与 renderers.esc 逐字等价（html.escape + quote=True）。

    这里独立定义而非 `from renderers import esc`：
    renderers 要 import 本模块，若反向再import 就成循环依赖。
    两处实现必须保持同步（已由 tests/test_rank_render.py 的
    test_esc_matches_renderers 用真实 renderers.esc 交叉断言）。
    """
    return html.escape(text or "", quote=True)


def _fmt_day(day):
    """'2026-10-08' → '10-08'；非法值返回空串。"""
    if not day or len(day) < 10:
        return ""
    try:
        d = datetime.date.fromisoformat(day[:10])
    except ValueError:
        return ""
    return "%02d-%02d" % (d.month, d.day)


def _link_attrs(url: str) -> str:
    """内链同标签导航，外链才开新标签（白闪修复 2026-10-16）。

    与 renderers._link_attrs 同逻辑；此处不 import renderers 以保持
    单向依赖（renderers → rank_render），避免循环 import。"""
    u = (url or "").strip()
    if not u:
        return ""
    same = u.startswith("#") or (u.startswith("/") and not u.startswith("//"))
    if not same and u.lower().startswith("http"):
        parts = u.split("/", 3)
        same = len(parts) > 2 and ("恭喜发财888.cn" in parts[2])
    return "" if same else ' target="_blank" rel="noopener noreferrer"'


def render_rank_item(item, rank):
    """单条榜单条目。

    分数语义化展示：整数分去掉小数（87→"87"），非整数保留 1 位（87.4）。
    这样「今日热门」的整数分看起来更干净，同时不丢精度信息。
    """
    url = item.get("url") or ""
    title = item.get("title") or "（无标题）"
    summary = item.get("summary") or ""
    source = item.get("source") or ""
    day = _fmt_day(item.get("day"))
    cat = item.get("cat") or ""

    no = f'<span class="v2-rank-no" aria-label="第 {rank} 名">{rank}</span>'

    if url:
        title_html = (f'<h3 class="v2-title">'
                      f'<a href="{esc(url)}"{_link_attrs(url)}>'
                      f'{esc(title)}</a></h3>')
    else:
        title_html = f'<h3 class="v2-title">{esc(title)}</h3>'

    sum_html = f'<p class="v2-sum">{esc(summary)}</p>' if summary else ""

    bits = []
    if cat:
        sem = _MEDAL_SEM.get(rank, "")
        sattr = f' data-sem="{sem}"' if sem else ""
        bits.append(f'<span class="v2-chip"{sattr}>{esc(cat)}</span>')
    if source:
        bits.append(f'<span class="v2-src">{esc(source)}</span>')
    if day:
        bits.append(f'<span class="v2-c-date">{esc(day)}</span>')
    meta_html = ('<div class="v2-rank-meta">' + "".join(bits) + "</div>") if bits else ""

    try:
        score = float(item.get("score") or 0)
    except (TypeError, ValueError):
        score = 0.0
    score_txt = ("%d" % round(score)) if abs(score - round(score)) < 0.05 \
        else ("%.1f" % score)
    score_html = (f'<div class="v2-rank-score" title="推荐分数 {score_txt}">'
                  f'<b>{esc(score_txt)}</b><span>分</span></div>')

    return (f'<li class="v2-rank-item" data-rank="{rank}">'
            f'{no}<div class="v2-rank-body">{title_html}{sum_html}{meta_html}</div>'
            f'{score_html}</li>')


def render_rank_board(board_key, payload, all_boards=None):
    """单个榜单区块。all_boards 用于渲染 tab 条（[(key, title), ...]）。"""
    payload = payload or {}
    title = payload.get("title") or board_key
    subtitle = payload.get("subtitle") or ""
    items = payload.get("items") or []
    note = payload.get("note") or ""

    # ---- tab 条 ----
    tabs = []
    for b in (all_boards or []):
        k = b.get("key") or ""
        t = b.get("title") or k
        on = " is-on" if k == board_key else ""
        aria = "true" if k == board_key else "false"
        tabs.append(f'<button class="v2-rank-tab{on}" type="button" role="tab" '
                    f'aria-selected="{aria}" data-rank-board="{esc(k)}">{esc(t)}</button>')
    tabs_html = ('<div class="v2-rank-tabs" role="tablist" aria-label="榜单切换">'
                 + "".join(tabs) + "</div>") if len(tabs) > 1 else ""

    # ---- 提示 ----
    note_html = f'<p class="v2-rank-note">{esc(note)}</p>' if note else ""

    # ---- 列表 ----
    if items:
        lis = "".join(render_rank_item(it, i) for i, it in enumerate(items, 1))
        body = f'<ol class="v2-rank-list">{lis}</ol>'
    else:
        body = '<p class="v2-empty">该榜单暂无数据</p>'

    return (f'<section class="v2-block v2-rank-block" id="rank-{esc(board_key)}" '
            f'data-rank-board="{esc(board_key)}" '
            f'data-endpoint="/web/data/rank.json#{esc(board_key)}">'
            f'<div class="v2-block-head"><h2 class="v2-h2">{esc(title)}</h2>'
            f'<span class="v2-cnt">{esc(subtitle)}</span>{tabs_html}</div>'
            f'{note_html}{body}</section>')


def render_rank_pane(payloads, boards_meta=None):
    """整个推荐榜分区。

    payloads : {board_key: board_payload}
    boards_meta: [(key, title)]  tab 顺序；默认用 payloads 的 key 顺序
    """
    if not payloads:
        return ('<div class="v2-rank-wrap" data-endpoint="/web/data/rank.json">'
                '<p class="v2-empty">推荐榜数据尚未生成</p></div>')

    if boards_meta:
        order = [b.get("key") for b in boards_meta if b.get("key") in payloads]
        order += [k for k in payloads if k not in order]      # 配置外的兜底
    else:
        order = list(payloads.keys())

    all_boards = [{"key": k, "title": (payloads[k] or {}).get("title") or k}
                  for k in order]
    blocks = "".join(render_rank_board(k, payloads[k], all_boards) for k in order)

    head = ('<div class="v2-rank-intro">'
            '<div class="v2-rank-intromain">'
            '<h2 class="v2-cat-title">推荐榜</h2>'
            '<p class="v2-cat-desc">按热度 / 质量 / 时效 / 互动 / 编辑推荐综合评分排序，'
            '每日 0 / 9 / 18 点随站点重建更新</p>'
            '</div></div>')

    return f'<div class="v2-rank-wrap" data-endpoint="/web/data/rank.json">{head}{blocks}</div>'