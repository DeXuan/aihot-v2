import sys
p = '/opt/aihot-v2/build_v2/render.py'
entry = open('/opt/aihot-v2/_strata/strata_entry.txt', encoding='utf-8').read()
if not entry.endswith('\n'):
    entry += '\n'
s = open(p, encoding='utf-8').read()
marker = 'DIY_ARTICLES = [\n'
if '"url": "/web/strata/"' in s:
    print('ALREADY_PRESENT'); sys.exit(0)
if s.count(marker) != 1:
    print('MARKER_COUNT', s.count(marker)); sys.exit(1)
s = s.replace(marker, marker + entry, 1)
open(p, 'w', encoding='utf-8').write(s)
print('INSERTED_OK')
