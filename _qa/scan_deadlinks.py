#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全站内链死链扫描（#475 衍生）
- 遍历 /var/www/aihot-v2 下所有 .html
- 提取 href="/web/xxx.html" 与相对 href="xxx.html"
- 与磁盘上实际存在的文件比对
- 输出：死链总数 / 被引用的死链目标 / 引用来源 TOP
只读，不修改任何文件。
"""
import os
import re
import sys
from collections import Counter, defaultdict

WEB_ROOT = "/var/www/aihot-v2"

# href="/web/foo.html" 或 href="foo.html" 或 href="./foo.html"
RE_ABS = re.compile(r'href="/web/([^"#?]+\.html?)(?:[#?][^"]*)?"')
RE_REL = re.compile(r'href="(?!https?:|//|mailto:|tel:|javascript:|/web/|#)([^"#?]+\.html?)(?:[#?][^"]*)?"')

# 已知的外部/动态路由，不参与死链判定
SKIP_PREFIX = ("http://", "https://")


def existing(path):
    return os.path.exists(os.path.join(WEB_ROOT, path))


def main():
    html_files = []
    for root, dirs, files in os.walk(WEB_ROOT):
        # 跳过子应用目录里的第三方 vendor，避免噪声
        rel_root = os.path.relpath(root, WEB_ROOT)
        if rel_root.startswith("node_modules"):
            continue
        for f in files:
            if f.endswith((".html", ".htm")):
                html_files.append(os.path.join(root, f))

    print("扫描 HTML 文件数：%d" % len(html_files))

    missing = Counter()          # 缺失目标 -> 被引用次数
    sources = defaultdict(set)   # 缺失目标 -> 引用来源集合
    total_links = 0
    files_with_dead = 0

    for path in html_files:
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        rel = os.path.relpath(path, WEB_ROOT)
        dirname = os.path.dirname(rel)
        found_here = 0

        targets = set()
        for m in RE_ABS.finditer(text):
            targets.add(m.group(1))
        for m in RE_REL.finditer(text):
            t = m.group(1)
            # 相对链接：基于当前文件目录解析
            t = os.path.normpath(os.path.join(dirname, t)).replace("\\", "/")
            targets.add(t)

        for t in targets:
            total_links += 1
            if not existing(t):
                missing[t] += 1
                sources[t].add(rel)
                found_here += 1

        if found_here:
            files_with_dead += 1

    print("参与判定的内链目标数：%d" % total_links)
    print("存在死链的源文件数：%d" % files_with_dead)
    print("不同死链目标数：%d" % len(missing))
    print()

    if not missing:
        print("== 无死链 ==")
        return 0

    print("== 死链目标 TOP 30（目标 -> 被引用次数 / 来源数）==")
    for target, cnt in missing.most_common(30):
        srcs = sources[target]
        print("%-56s %4d 次  来源 %d 个" % (target, cnt, len(srcs)))
        for s in sorted(srcs)[:3]:
            print("       ≤ %s" % s)
    return 0


if __name__ == "__main__":
    sys.exit(main())