#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync_subpages.py — 把上游内容子页同步到 aihot-v2 站根目录

背景：新站卡片的链接指向 /web/xxx.html，这些子页只存在于上游目录
（/var/www/aihot-daily/）。不同步则新站所有内容链接 404（遗留缺陷）。
子页为自包含单文件（样式内联、无外链资源），故只需复制 HTML 与 favicon。
由 aihot-v2-build.service 的 ExecStartPost 在每次构建后调用。

QA1 孤儿页审计（2026-09-22）：DEBUG_EXCLUDE 排除调试/开发产物，不得上公网。
"""
import os
import shutil
import sys

SRC = os.environ.get("AIHOT_UPSTREAM_DIR", "/var/www/aihot-daily")
DST = os.environ.get("AIHOT_V2_OUT_DIR", "/var/www/aihot-v2")
SKIP = {"index.html", "home.html"}
# 调试/开发产物，绝不复制到公网目录
DEBUG_EXCLUDE = {"audio-debug.html", "article-template.html"}  # 模板占位符页，非文章，不上线（2026-10-26）


def main():
    if not os.path.isdir(SRC):
        return 0
    os.makedirs(DST, exist_ok=True)
    copied = skipped = 0
    for name in os.listdir(SRC):
        if name in SKIP or name in DEBUG_EXCLUDE:
            continue
        if not (name.endswith(".html") or name == "favicon.ico"):
            continue
        a, b = os.path.join(SRC, name), os.path.join(DST, name)
        if not os.path.isfile(a):
            continue
        try:
            sa = os.stat(a)
            if os.path.exists(b):
                sb = os.stat(b)
                if sb.st_size == sa.st_size and sb.st_mtime >= sa.st_mtime:
                    skipped += 1
                    continue
            t = b + ".tmp"
            shutil.copy2(a, t)
            os.replace(t, b)
            copied += 1
        except OSError as e:
            print("warn: %s (%s)" % (name, type(e).__name__))
    print("subpage sync: copied=%d skipped=%d" % (copied, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
