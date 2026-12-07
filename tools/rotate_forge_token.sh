#!/usr/bin/env bash
# 轮换 forge / ai/v1 的 Bearer token。用法：bash tools/rotate_forge_token.sh 'NEW_TOKEN'
# 只改 /etc/nginx/snippets/forge-ai-auth.conf；先备份，nginx -t 通过才 reload。
set -euo pipefail
NEW="${1:-}"
if [ -z "$NEW" ]; then echo "用法: $0 'NEW_TOKEN'"; exit 1; fi
SNIP=/etc/nginx/snippets/forge-ai-auth.conf
TS=$(date +%Y%m%d-%H%M%S)
cp -a "$SNIP" "/root/opt-backups/20261129/forge-ai-auth.conf.before-rotate-$TS"
umask 077
printf 'proxy_set_header Authorization "Bearer %s";\n' "$NEW" > "$SNIP.tmp"
mv "$SNIP.tmp" "$SNIP"
chmod 600 "$SNIP"
if ! nginx -t; then
  cp -a "/root/opt-backups/20261129/forge-ai-auth.conf.before-rotate-$TS" "$SNIP"
  echo "nginx -t 失败，已回滚"; exit 1
fi
systemctl reload nginx
echo "token 已轮换；请用一次最小 POST 验证上游，并销毁旧 token。"
