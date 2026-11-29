#!/bin/sh
# soulquad（上海东区华为政企项目组管理平台）PostgreSQL 每日备份
# pg_dump -Fc 自带压缩，保留 7 份，日志 /var/log/soulquad-db-backup.log
set -u
BACKUP_DIR=/var/backups/soulquad/db
LOG=/var/log/soulquad-db-backup.log
mkdir -p "$BACKUP_DIR"
TS=$(date +%Y%m%d_%H%M%S)
OUT="$BACKUP_DIR/soulquad_$TS.dump"
echo "[$(date "+%F %T")] backup start" >> "$LOG"
if sudo -u postgres pg_dump -Fc soulquad > "$OUT" 2>>"$LOG"; then
  echo "[$(date "+%F %T")] OK $OUT size=$(du -h "$OUT" | cut -f1)" >> "$LOG"
else
  echo "[$(date "+%F %T")] FAILED" >> "$LOG"
  rm -f "$OUT"
fi
find "$BACKUP_DIR" -name "soulquad_*.dump" -mtime +7 -delete
echo "[$(date "+%F %T")] done" >> "$LOG"
