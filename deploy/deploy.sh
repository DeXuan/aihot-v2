#!/usr/bin/env bash
# =====================================================================
# aihot-v2 部署脚本（在服务器 111.229.32.106 上以 root 执行）
# 依据：重构方案-v3.md §6（P0–P6）
# 前置：已将 aihot-v2 项目目录上传到 /opt/aihot-v2/
# 特性：每步可独立回滚；不触碰老站（9004）任何文件
# =====================================================================
set -euo pipefail

PROJ=/opt/aihot-v2
WEBROOT=/var/www/aihot-v2
CONFDIR=/etc/nginx/conf.d
STATEDIR=/var/lib/aihot-v2
ENVFILE=/etc/aihot/pg.env

step() { printf '\n\033[1m== %s ==\033[0m\n' "$*"; }

step "P1-0 目录与权限"
mkdir -p "$WEBROOT" "$STATEDIR" /etc/aihot
chmod 755 "$WEBROOT"

step "P1-1 凭据文件（600，不入库）"
if [ ! -f "$ENVFILE" ]; then
  cat > "$ENVFILE" <<'EOF'
# aihot-v2 数据库凭据（仅本机可读；禁止提交到任何仓库/产物）
# 优先走 Tailscale 内网，避免公网 5432 暴露面（S2）
AIHOT_PG_HOST=<YOUR_TAILSCALE_IP_A>
AIHOT_PG_PORT=5432
AIHOT_PG_DATABASE=soulquad
AIHOT_PG_USER=soulquad_user
AIHOT_PG_PASSWORD=CHANGE_ME_ROTATE_FIRST
EOF
  echo "已创建 $ENVFILE —— 请填入（建议轮换后的）口令后重跑"
  chmod 600 "$ENVFILE"
  exit 0
fi
chmod 600 "$ENVFILE"
echo "$ENVFILE 存在，权限 $(stat -c '%a' "$ENVFILE")"

step "P1-2 建表（幂等）"
sudo -u postgres psql -d soulquad -f "$PROJ/migrations/001_init.sql" 2>/dev/null \
  || psql -h 127.0.0.1 -U soulquad_user -d soulquad -f "$PROJ/migrations/001_init.sql"

step "P1-3 灌入配置种子（幂等）"
set -a; . "$ENVFILE"; set +a
python3 "$PROJ/migrations/seed_config.py"

step "P2 首次构建（写 $WEBROOT/index.html）"
python3 "$PROJ/build_v2.py"

step "P3/P4 静态资源"
# 注意：build_v2.py 的 sync_subpages() 只同步上游 *.html + favicon.ico，
#       share.js / qrcode-lite.js 必须在此显式拷贝，否则 /web/share.js 404 → 分享功能静默失效
cp -f "$PROJ/web/aihot-v2.css" "$PROJ/web/aihot-v2.js" \
      "$PROJ/web/share.js" "$PROJ/web/qrcode-lite.js" "$WEBROOT/"
ls -l "$WEBROOT"

step "P5-1 安装 systemd 单元"
cp -f "$PROJ/deploy/aihot-v2-build.service" /etc/systemd/system/
cp -f "$PROJ/deploy/aihot-v2-build.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now aihot-v2-build.timer
systemctl list-timers aihot-v2-build.timer --no-pager | head -3

step "P5-2 安装 nginx 站点（9006）"
cp -f "$PROJ/deploy/aihot-v2.conf" "$CONFDIR/aihot-v2.conf"
nginx -t
systemctl reload nginx
echo "已 reload；访问 https://恭喜发财888.cn:9006/web"

step "P5-3 老站加「新版预览」入口（仅更新友链注入器，不动老站其它文件）"
cp -f /usr/local/bin/aihot-friendlinks-inject.py \
      /usr/local/bin/aihot-friendlinks-inject.py.bak-pre-v2 2>/dev/null || true
cp -f "$PROJ/deploy/aihot-friendlinks-inject.py" /usr/local/bin/aihot-friendlinks-inject.py
chmod +x /usr/local/bin/aihot-friendlinks-inject.py
python3 /usr/local/bin/aihot-friendlinks-inject.py

step "P6 验收"
python3 "$PROJ/validate_v2.py" --baseline "$STATEDIR/baseline.json" || true

step "完成"
echo "新站：https://恭喜发财888.cn:9006/web"
echo "老站：https://恭喜发财888.cn:9004/web（未改动，仅友链新增一条预览入口）"
echo "回滚：rm $CONFDIR/aihot-v2.conf && nginx -t && systemctl reload nginx"
echo "      systemctl disable --now aihot-v2-build.timer"
echo "      cp /usr/local/bin/aihot-friendlinks-inject.py.bak-pre-v2 /usr/local/bin/aihot-friendlinks-inject.py"
