# -*- coding: utf-8 -*-
"""生成归档文章标题 JSON（供 build_v2.py 渲染「历史文章归档」专区）"""
import json, os, sys, importlib.util

sys.path.insert(0, "/opt/aihot-v2")
spec = importlib.util.spec_from_file_location("bv", "/opt/aihot-v2/build_v2.py")
bv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bv)

audit = "/tmp/mp_audit3.json"
by = {}
if os.path.isfile(audit):
    for x in json.load(open(audit, encoding="utf-8")):
        by[x["file"]] = x

out = {}
for url in bv.ARCHIVED_MP_URLS:
    name = url.rsplit("/", 1)[-1]
    info = by.get(name, {})
    t = (info.get("title") or name[3:-5]).strip()
    out[url] = t

with open("/tmp/arch_titles.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
print("titles:", len(out))
