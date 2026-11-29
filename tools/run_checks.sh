#!/usr/bin/env bash
# run_checks.sh — aihot-v2 一键自动化验收（服务器本机执行）
# 覆盖：nginx、40 单测、健康、74 应用 E2E、38 项交互 QA、链接、
#      应用 manifest/status/目录、目录 E2E、构建 dry-run
set -euo pipefail
cd /opt/aihot-v2

export CHROME_BIN="${CHROME_BIN:-/usr/bin/google-chrome}"
export AIHOT_BASE="${AIHOT_BASE:-https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html}"

echo "== 1/10 nginx =="
nginx -t

echo "== 2/10 unit tests =="
python3 -m unittest discover -s tests -v

echo "== 3/10 portfolio health (online) =="
python3 tools/portfolio_health.py

echo "== 4/10 portfolio health (offline) =="
python3 tools/portfolio_health.py --offline

echo "== 5/10 live DOM E2E (74 apps) =="
node tools/e2e_portfolio.js

echo "== 6/10 full QA audit (38 checks) =="
node _qa/qa_full_audit.js

echo "== 7/10 internal link check =="
python3 tools/linkcheck.py

echo "== 8/10 app manifest + status + directory =="
python3 tools/gen_apps_manifest.py
python3 tools/gen_apps_status.py
python3 tools/gen_apps_all.py

echo "== 9/10 apps directory E2E =="
node tools/e2e_apps_all.js

if [ "${AI_SMOKE:-0}" = "1" ]; then
  echo "== AI smoke (optional, 2 minimal requests) =="
  python3 tools/ai_smoke.py
fi

echo "== 10/10 build dry-run =="
python3 build_v2.py --dry-run > /tmp/aihot-build-dryrun.html
echo "build dry-run OK: $(wc -c < /tmp/aihot-build-dryrun.html) bytes"

echo "ALL CHECKS PASSED"