#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add <priority> to sitemap.xml (优化项 C)."""
import io

path = "/opt/aihot-v2/seo_fixup.py"
with io.open(path, "r", encoding="utf-8") as f:
    src = f.read()

# 1) Add _priority helper right after _changefreq
anchor = '''    except OSError:
        return "weekly"


'''

helper = '''    except OSError:
        return "weekly"


def _priority(rel):
    """URL 模式派生 priority（0.0-1.0）。首页 1.0 / 归档与专题 0.8 /
    DIY 子目录 0.6 / 普通文章 0.5 —— 不追求精确，只给出相对层级信号。"""
    if rel == "index.html":
        return "1.0"
    if rel.startswith(("section-", "topic-")):
        return "0.8"
    if "server-diy/" in rel:
        return "0.6"
    return "0.5"


'''

if "_priority" not in src and anchor in src:
    src = src.replace(anchor, helper, 1)
    print("OK: inserted _priority helper")
else:
    print("SKIP: helper exists or anchor missing")

# 2) Include priority in the url tuple
old_append = "        urls.append((rel, mt, _changefreq(rel, path)))"
new_append = "        urls.append((rel, mt, _changefreq(rel, path), _priority(rel)))"
if old_append in src:
    src = src.replace(old_append, new_append)
    print("OK: urls.append now includes priority")
else:
    print("WARN: urls.append not matched")

# 3) Emit priority in the XML
old_loop = '''    for rel, mt, freq in urls:
        lines.append("  <url><loc>%s</loc><lastmod>%s</lastmod>"
                     "<changefreq>%s</changefreq></url>" % (_page_url(rel), mt, freq))'''
new_loop = '''    for rel, mt, freq, prio in urls:
        lines.append("  <url><loc>%s</loc><lastmod>%s</lastmod>"
                     "<changefreq>%s</changefreq><priority>%s</priority></url>"
                     % (_page_url(rel), mt, freq, prio))'''
if old_loop in src:
    src = src.replace(old_loop, new_loop)
    print("OK: XML now emits <priority>")
else:
    print("WARN: XML loop not matched")

with io.open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("PATCH C COMPLETE")
