#!/usr/bin/env python3
"""提交前校验：语法 + 构建断言预演 + 文件完整性。"""
import os
import py_compile
import re
import subprocess
import sys

os.chdir("/opt/aihot-v2")
fail = []


def chk(cond, label, extra=""):
    print(("  OK   " if cond else "  FAIL ") + label + (("  " + extra) if extra else ""))
    if not cond:
        fail.append(label)


print("=== 1. py_compile ===")
for p in ("build_v2/render.py",):
    try:
        py_compile.compile(p, doraise=True)
        chk(True, p)
    except Exception as e:
        chk(False, p, str(e)[:200])

print("\n=== 2. 壳文件完整性 ===")
for d in ("inquiry", "audit", "chronicle"):
    p = "_metro3d/_shells/%s/index.html" % d
    ok = os.path.isfile(p)
    size = os.path.getsize(p) if ok else 0
    chk(ok and size > 10000, p, "%d B" % size)

print("\n=== 3. 线上产物与仓库副本一致 ===")
for d in ("inquiry", "audit", "chronicle"):
    a = subprocess.check_output(
        ["md5sum", "/var/www/aihot-v2/%s/index.html" % d]).decode().split()[0]
    b = subprocess.check_output(
        ["md5sum", "diy_apps/%s.index.html" % d]).decode().split()[0]
    chk(a == b, "%s prod==repo" % d, a[:12])

print("\n=== 4. render.py 结构断言预演 ===")
sys.path.insert(0, "/opt/aihot-v2")
try:
    from build_v2 import render as R
    arts = R.DIY_ARTICLES
    cats = R.DIY_APP_CATS
    merges = R.DIY_APP_MERGES
    primary = [a for a in arts
               if a.get("chip") == "AI 应用" and a["url"] not in merges]
    cat_urls = set()
    for c in cats:
        cat_urls |= set(c["apps"])
    prim_urls = {a["url"] for a in primary}
    print("  DIY_ARTICLES=%d  chipAI=%d  merged=%d  primary=%d"
          % (len(arts), sum(1 for a in arts if a.get("chip") == "AI 应用"),
             len(merges), len(primary)))
    print("  DIY_APP_CATS=%d 类  %d urls" % (len(cats), len(cat_urls)))
    chk(cat_urls == prim_urls, "cat_urls == primary (构建硬断言)",
        "cat=%d prim=%d" % (len(cat_urls), len(prim_urls)))
    if cat_urls != prim_urls:
        print("    仅 cat 有:", sorted(cat_urls - prim_urls)[:5])
        print("    仅 prim 有:", sorted(prim_urls - cat_urls)[:5])
    for s in ("inquiry", "audit", "chronicle"):
        u = "/web/%s/" % s
        chk(u in prim_urls, "%s 在 primary 中" % u)
        chk(u in cat_urls, "%s 在 DIY_APP_CATS 中" % u)
        chk(u in R.APP_ICONS, "%s 有图标" % u)
        chk(u not in merges, "%s 不在 MERGES 中" % u)
except Exception as e:
    chk(False, "import build_v2.render", repr(e)[:300])

print("\n=== 结果 ===")
if fail:
    print("❌ %d 项失败" % len(fail))
    for f in fail:
        print("   -", f)
    sys.exit(1)
print("✅ 全部通过，可以提交")
