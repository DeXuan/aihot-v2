#!/bin/bash
# weekly_content_check.sh — #18 内容生命周期自动化（每周）
# 1) 站内死链全量检查（tools/linkcheck.py）
# 2) sitemap.xml 与 docroot 文件一致性校验
# 输出统一写 /var/log/ops-alert.log（[SRE/CONTENT] 前缀）
set -u
LOG=/var/log/ops-alert.log
TS=$(date '+%F %T')
alert() { echo "[$TS] SRE/CONTENT: $1" >> "$LOG"; echo "$1"; }

cd /opt/aihot-v2 || exit 1

# ---------- 1. 死链 ----------
LC_OUT=$(timeout 300 python3 tools/linkcheck.py 2>&1 | grep -E 'OK=|BAD=|AUTH' | head -3)
BAD=$(echo "$LC_OUT" | grep -oE 'BAD=[0-9]+' | grep -oE '[0-9]+' || echo '?')
if [ "$BAD" != "0" ]; then
  alert "周检死链异常: BAD=$BAD"
  echo "$LC_OUT" >> "$LOG"
else
  echo "[$(date '+%F %T')] SRE/CONTENT: 周检 linkcheck 0 死链 ✓ ($LC_OUT)" >> "$LOG"
fi

# ---------- 2. sitemap 一致性 ----------
PY_OUT=$(python3 - <<'PY'
import re, os, urllib.parse, datetime
sm = open('/var/www/aihot-v2/sitemap.xml', encoding='utf-8').read()
locs = re.findall(r'<loc>(.*?)</loc>', sm)
missing = []
for loc in locs:
    path = urllib.parse.urlparse(loc).path
    if not path.startswith('/web/'):
        continue
    rel = path[len('/web/'):]
    fs = os.path.join('/var/www/aihot-v2', rel)
    if rel.endswith('/') or rel == '':
        fs = os.path.join(fs, 'index.html')
    if not os.path.isfile(fs):
        missing.append(loc)
print('sitemap %d 条 / 缺文件 %d 条' % (len(locs), len(missing)))
for m in missing[:5]:
    print('MISSING:', m)
raise SystemExit(1 if missing else 0)
PY
)
RC=$?
echo "[$(date '+%F %T')] SRE/CONTENT: $PY_OUT" >> "$LOG"
if [ "$RC" != "0" ]; then
  alert "sitemap 与文件不一致（MISSING 明细见上）"
fi

echo "[$(date '+%F %T')] SRE/CONTENT: 周检完成" >> "$LOG"
