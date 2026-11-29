#!/bin/sh
# 异地副本同步：84 每日备份后，把最新 dump 推到 <NODE_B>（异地）
set -u
SRC_DIR=/var/backups/soulquad/db
DST_DIR=/root/backups/soulquad-db-offsite
LOG=/var/log/soulquad-offsite-sync.log
LATEST=$(ls -t "$SRC_DIR"/soulquad_*.dump 2>/dev/null | head -1)
[ -z "$LATEST" ] && { echo "[$(date '+%F %T')] no dump" >> "$LOG"; exit 1; }
ssh -o BatchMode=yes -o ConnectTimeout=10 root@<YOUR_TAILSCALE_IP_B> "mkdir -p $DST_DIR" 2>>"$LOG"
if scp -o BatchMode=yes -o ConnectTimeout=10 "$LATEST" root@<YOUR_TAILSCALE_IP_B>:$DST_DIR/ 2>>"$LOG"; then
  echo "[$(date '+%F %T')] OK $(basename $LATEST)" >> "$LOG"
  ssh -o BatchMode=yes -o ConnectTimeout=10 root@<YOUR_TAILSCALE_IP_B> "ls -t $DST_DIR/soulquad_*.dump 2>/dev/null | tail -n +8 | xargs -r rm -f" 2>>"$LOG"
else
  echo "[$(date '+%F %T')] FAILED" >> "$LOG"
  exit 1
fi
