import os, re
os.environ.setdefault('AIHOT_UPSTREAM_DIR','/var/www/aihot-daily')
g={'__file__':'/opt/aihot-v2/build_v2.py','__name__':'build_v2_test'}
src=open('build_v2.py',encoding='utf-8').read()
# 插桩：在 block_cards mp 循环里打印新文
old = '''        if bkey == "mp":
            for c in cards:
                if id(c) in _seen_card:
                    continue
                cls = classify_content(c.get("url", ""), c.get("title", ""),
                                       c.get("summary", "") or _file_summary(c.get("url", "")))'''
new = '''        if bkey == "mp":
            for c in cards:
                if id(c) in _seen_card:
                    continue
                _su = c.get("summary", "") or _file_summary(c.get("url", ""))
                if 'bill-audit-master' in c.get('url',''):
                    print(f"  [TRACE-MP] url={c.get('url')!r} raw_su={c.get('summary','')!r} su={len(_su)}cls=tools_test", flush=True)
                cls = classify_content(c.get("url", ""), c.get("title", ""), _su)
                if 'bill-audit-master' in c.get('url',''):
                    print(f"  [TRACE-MP-RESULT] -> {cls['cat']}/{cls['sub']} matched={cls['matched']}", flush=True)'''
assert old in src, 'anchor1 not found'
src = src.replace(old, new, 1)
open('build_v2_trace2.py','w',encoding='utf-8').write(src)
print('trace2 生成 OK')
