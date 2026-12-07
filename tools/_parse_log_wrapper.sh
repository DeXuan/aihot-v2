#!/bin/bash
# systemd 不接受 $() 命令替换，用 wrapper 处理默认日期
# 逻辑：20:00 后跑 → today；否则 → yesterday
HOUR=$(date +%H)
if [ "$HOUR" -ge 20 ]; then
    DAY=$(date +%F)
else
    DAY=$(date -d yesterday +%F)
fi
/usr/bin/python3 /opt/aihot-v2/tools/parse_access_log.py --day="$DAY"
