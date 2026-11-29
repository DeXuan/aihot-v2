#!/bin/bash
# STRATA 卡片看门狗：DIY 卡片被其他自动化任务覆盖时，幂等重插并重建。
# 只动自己的条目（/web/strata/），不碰其他任务的条目。幂等：存在即退出。
set -u
LOG(){ echo "[$(date '+%F %T')] $*"; }
RP=/opt/aihot-v2/build_v2/render.py

if grep -q "/web/strata/" "$RP"; then
  exit 0
fi

LOG "STRATA 卡片缺失（被并发任务覆盖），开始恢复…"
BAK="/opt/aihot-v2/build_v2/render.py.bak-strata-wd-$(date +%Y%m%d-%H%M%S)"
cp -a "$RP" "$BAK" || { LOG "备份失败"; exit 1; }

python3 /opt/aihot-v2/_strata/insert_entry.py || { LOG "插入失败"; exit 1; }

if ! python3 -c "import ast;ast.parse(open('$RP',encoding='utf-8').read())"; then
  LOG "插入后语法异常，回滚到 $BAK"
  cp -a "$BAK" "$RP"
  exit 1
fi

if systemctl start aihot-v2-build.service; then
  LOG "已重插并重建完成（备份：$BAK）"
else
  LOG "重建失败（卡片已插入，等待下一次构建）"
fi
