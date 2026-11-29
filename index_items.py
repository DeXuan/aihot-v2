#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""index_items.py — search-index.json 的 Python 消费端

build_search_index.py【v23-index】把索引键压缩成 u/t/s/b/g/src/tp/d/c/cs/rc，
顶层 items -> i（gzip 传输 -33%）。JS 消费端（search.js / topic-filter.js）在
fetch 后一次性映射回全名，下游零改动。本模块给 Python 消费端（topics_pages /
section_pages / patch_related / topic_classify）提供同样的展开逻辑——否则它们
退化成直接读已不存在的 items 键，每天构建必 KeyError（e6c0084 引入的遗漏）。

用法：
    from index_items import load_items
    items = load_items()          # 返回全名字段的 list[dict]，下游照旧 .get("url")
"""
import json, os

WEB_ROOT = "/var/www/aihot-v2"
INDEX = os.path.join(WEB_ROOT, "data", "search-index.json")

# 压缩键 -> 全名（与 build_search_index.py 输出、search.js 的映射保持一致）
_FIELDS = (
    ("u", "url"), ("t", "title"), ("s", "summary"), ("b", "body"),
    ("g", "tags"), ("src", "source"), ("tp", "topics"), ("d", "day"),
    ("c", "primary_cat"), ("cs", "primary_sub"), ("rc", "related_cats"),
)


def _expand(rec):
    out = {}
    for short, full in _FIELDS:
        if short in rec:
            out[full] = rec[short]
    # name = url 去 .html，与 build_search_index / search.js 的派生规则一致
    if "u" in rec:
        out["name"] = (rec["u"] or "").replace(".html", "")
    return out


def load_items(path=INDEX):
    """读压缩索引，返回展开成全名字段的条目列表。"""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    recs = data["i"] if isinstance(data, dict) else data
    return [_expand(r) for r in recs]
