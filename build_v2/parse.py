# -*- coding: utf-8 -*-
"""parse layer (P3-2 step2): upstream constants + HTML section/card parsing."""
from __future__ import annotations

import html
import io
import os
import re

from build_v2.config import UPSTREAM_DIR

CARD_RE = re.compile(r'<article class="card(?P<cls>[^"]*)">(?P<body>.*?)</article>', re.S)


_SUMMARY_CACHE = {}


def read_file(path: str) -> str:
    with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def clean(fragment: str) -> str:
    """去标签 + 归一空白 + HTML 反转义。"""
    if not fragment:
        return ""
    txt = re.sub(r"<[^>]+>", "", fragment)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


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


UPSTREAM_ROOT_PREFIX = "https://恭喜发财888.cn:9004"


FRIENDLINK_IP_REWRITE = [
    ("http://111.229.32.106:9005/web", "https://恭喜发财888.cn:9006/soulquad/web"),
    ("http://111.229.32.106:9007/web", "https://恭喜发财888.cn:9006/exam/web"),
    ("http://111.229.32.106:9008/web", "https://恭喜发财888.cn:9006/wiznote/web"),
]
