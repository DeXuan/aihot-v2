#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""normalize_font_size.py — 全站字号下限规范化（构建末段调用）

背景：各页（尤其上游同步来的 mp/老报告页）自带 font-size:10~11.5px 与
.75~.86em/.rem 相对单位，在 12.5-16px 父级下算出 10.3-13.8px 不等。
每次构建 sync_subpages() 用上游版本覆盖产物，页级 patch 必被冲掉，
故收口到构建流程：注入层之后统一规范化一次（幂等）。

用法：
    python3 tools/normalize_font_size.py [out_dir]
    默认 out_dir = /var/www/aihot-v2
"""
import glob
import io
import os
import re
import sys

# 2026-11-01：原正则只认 10/11px，7/8/9px 永远逃过规范化 → 线上/本地永久分叉。
# 现在匹配任何 <12px 的绝对字号（12px 及以上保持不变）。
FS_RE = re.compile(r"font-size:[ \t]*(?:[0-9](?:\.[0-9]+)?|1[01](?:\.[0-9]+)?)px")
REL_RE = re.compile(r"(font-size:[ \t]*\.(?:[0-9]|[0-7][0-9])(?:em|rem))\b")
VAR_RE = re.compile(r"(--[a-z0-9-]*(?:fs|size)[a-z0-9-]*:[ \t]*)(1[01](?:\.\d+)?px)")

# 2026-11-11：DIY 专栏的自研单页应用必须排除。
# 这些页不走站点子页模板，字号是产品自己的视觉设计（信息密集的工程图／仪表盘，
# 10.5~11.5px 是有意选择）。本规范化会把它们抬到 12px，导致产物与
# diy_apps/*.index.html 源码副本永久分叉，且每次构建都静默改写产物。
# 新增自研页请同步此处（与 patch_subpages_theme.py 的 SKIP 同一原则：
# 「不按模板生成的自研页面，不该被模板规范覆盖」）。
EXCLUDE_DIRS = {
    'metro3d',   # 上海轨道交通隧道纵断面工程图
    'weave',     # WEAVE 线索聚合器
    'prism',     # PRISM 洞察
    'forge',     # FORGE 铸（代码生成服务兜底页）
}


def _rel_sub(m):
    val = float(m.group(0).split(":")[1].strip().rstrip("emr"))
    return "font-size:12px" if val < 0.8 else m.group(0)


def normalize(out_dir):
    """返回 (修复页数, 命中处数)。"""
    pages = hits = 0
    for f in sorted(glob.glob(os.path.join(out_dir, "**", "*.html"), recursive=True)):
        # 跳过备份产物：改它们既无意义，也会让「回滚」变成回滚到一个被改过的版本
        rel = os.path.relpath(f, out_dir)
        if ".bak" in rel or ".prev" in rel or "_archive" in rel:
            continue
        # 自研 DIY 页（详见 EXCLUDE_DIRS 注释）
        if rel.split(os.sep)[0] in EXCLUDE_DIRS:
            continue
        try:
            src = io.open(f, encoding="utf-8", newline="").read()
        except Exception:
            continue
        n1 = len(FS_RE.findall(src))
        new = FS_RE.sub("font-size:12px", src)
        n2 = len(REL_RE.findall(new))
        new = REL_RE.sub(_rel_sub, new)
        n3 = len(VAR_RE.findall(new))
        new = VAR_RE.sub(lambda m: m.group(1) + "12px", new)
        if n1 or n2 or n3:
            io.open(f, "w", encoding="utf-8", newline="").write(new)
            pages += 1
            hits += n1 + n2 + n3
    return pages, hits


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "/var/www/aihot-v2"
    p, h = normalize(target)
    print("字号规范化：修复 %d 页，命中 %d 处" % (p, h))
