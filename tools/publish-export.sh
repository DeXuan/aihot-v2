#!/bin/bash
# publish-export.sh — aihot-v2 公开发布导出（脱敏快照，方案A）
# 用法:
#   bash publish-export.sh            # 仅生成脱敏快照到 /root/aihot-public-export（不推送）
#   bash publish-export.sh --push     # 生成后初始化干净 git 并推送到 origin（force，替换远端历史）
# 设计：
#   - git archive HEAD 导出当前提交的已跟踪文件（不含未提交改动——发布前先 commit）
#   - 敏感替换：Tailscale IP → 占位符；腾讯云标识泛化
#   - 单提交快照发布：内部仓库保持真实值（运维铁律），公开侧零泄漏
set -euo pipefail

SRC=/opt/aihot-v2
OUT=/root/aihot-public-export
REMOTE="${1:-}"

echo "[1/5] 导出 HEAD 已跟踪文件..."
rm -rf "$OUT"; mkdir -p "$OUT"
cd "$SRC"
git archive HEAD | tar -x -C "$OUT"

echo "[2/5] 敏感信息替换..."
cd "$OUT"
# Tailscale IP → 占位符（全仓替换，含 RUNBOOK/ops/docs）
grep -rl '100\.91\.60\.84' . 2>/dev/null | xargs -r sed -i 's/100\.91\.60\.84/<YOUR_TAILSCALE_IP_A>/g' || true || true
grep -rl '100\.93\.164\.102' . 2>/dev/null | xargs -r sed -i 's/100\.93\.164\.102/<YOUR_TAILSCALE_IP_B>/g' || true
# 云厂商标识泛化（保留结构，去具体主机名）
grep -rl '<CLOUD_VM>' . 2>/dev/null | xargs -r sed -i 's/<CLOUD_VM>/<CLOUD_VM>/g' || true
# 内网真实主机名泛化
grep -rl '<NODE_B>' . 2>/dev/null | xargs -r sed -i 's/<NODE_B>/<NODE_B>/g' || true

echo "[3/5] 残留敏感扫描（必须为 0）..."
LEFT1=$(grep -rEc '100\.(91|93)\.16?[0-9]*\.[0-9]+' . 2>/dev/null | grep -v ':0$' | wc -l || true) || true
LEFT2=$(grep -rEl 'sk-[A-Za-z0-9]{16}|Bearer [A-Za-z0-9_-]{20}' . 2>/dev/null | wc -l || true) || true
if [ "$LEFT1" != "0" ] || [ "$LEFT2" != "0" ]; then
  echo "  !! 残留敏感内容: ip_files=$LEFT1 token_files=$LEFT2 —— 中止，请人工检查"
  exit 1
fi
echo "  扫描通过（0 残留）"

echo "[4/5] 初始化干净仓库（单提交快照）..."
git init -q -b main . && git add -A
git -c user.name='DeXuan' -c user.email='dexuan@users.noreply.github.com' \
  commit -q -m "aihot-v2 · AI 每日晨报 + 74 应用门户（公开发布快照）

- 每日聚合中文 AI 圈新闻：卡片时间线 / 7 面板 / 四榜推荐 / 搜索 / 书签
- 74 个独立单文件应用 + apps-admin 管理看板
- 构建链：build_v2（flock 互斥）→ 部署保险（快照+smoke+自动回滚）→ 38 项 QA 门禁
- 数据契约：docs/schemas/data-contracts.md
- 测试：40 单测 / 74 应用 E2E / 38 项站点 QA / 一键 tools/run_checks.sh"

echo "[5/5] 完成：$OUT"
if [ "${2:-}" = "--push" ] || [ "$REMOTE" = "--push" ]; then
  read -rp "将 force-push 替换远端 main 历史（公开快照发布），输入 yes 确认: " ok
  if [ "$ok" = "yes" ]; then
    git remote add origin git@github.com:DeXuan/aihot-v2.git 2>/dev/null || true
    git push -f origin main
    echo "已推送 GitHub"
  else
    echo "已取消推送"
  fi
fi
