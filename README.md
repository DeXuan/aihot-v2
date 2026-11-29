# aihot-v2 · AI 每日晨报 & 自建应用工作台

线上：`https://恭喜发财888.cn:9006/web/`
（Punycode：`https://xn--888-vw3e05fxyzc07e.cn:9006/web/`）

每日聚合中文 AI 圈新闻，并提供 **74 个可独立打开的自建应用**：资讯时间线、分类抽屉、公众号爆款、推荐榜、深度专题，以及一个统一的应用目录（分类 / 搜索 / 收藏 / 最近打开 / 状态）。

---

## 1. 特性

### 内容与阅读
- 每日 **0 / 9 / 18 点**定时构建；卡片式时间线 + 分类抽屉 + 归档折叠。
- 公众号爆款、日报/周报/月报/季报、研究专题、购物/旅游/观点/工具分类。
- 站内搜索索引按需加载；归档列表用 `<template>` 懒挂载，首屏不建 2000+ 节点。
- 推荐榜（今日热门 / 本周精选 / 编辑推荐 / 经典必读）由 `data/rank.json` 驱动。
- 深浅色 + 4 套主题风格；所有主脚本 `defer`，静态资源 gzip_static。

### 自建应用工作台
- **74/74 应用目录** `/web/apps-all.html`：
  - 分类筛选（可视化 / 决策与财务 / 创作与思维 / 游戏与互动 / 实验 / 精选）
  - 搜索（标题、描述、标签、目录名）
  - 收藏（localStorage）、只看收藏、最近打开
  - 状态点（本机探测，绿/红/未知）+ 最近检查时间
  - `/` 聚焦搜索、`Esc` 清空
- 统一 manifest：`data/apps.json`（id / title / desc / category / tags / featured / path）。
- 状态数据：`data/apps-status.json`，由 `aihot-apps-status.timer` 每 6 小时刷新。
- 一键生成：
  ```bash
  python3 tools/gen_apps_manifest.py   # 74 应用元数据
  python3 tools/gen_apps_status.py     # 应用状态 JSON
  python3 tools/gen_apps_all.py        # 目录页
  ```

### 安全与运维
- nginx 代理 token 外置到 600 权限 include，活动配置 0 处明文。
- 仓库不保存 token：`forge-service` 从 `FORGE_LLM_TOKEN` 读取；历史中的旧硬编码默认值已清理，仍需在上游恢复后轮换。
- 全局 CSP 移除 `unsafe-eval`（forge 单独保留）；Permissions-Policy；HSTS。
- fail2ban `nginx-probes` jail：根级 `.env/.git/credentials` 探针直接 444 + 封禁。
- Token 看板与数据文件 Basic Auth；数据 `private, max-age=300`。
- AI 主上游离线时自动回退到本机 9router（`FALLBACK_MODEL=nice`），响应带 `X-AI-Fallback: 1`；主上游恢复后自动走原模型。服务 `ai-fallback-proxy.service`，配置 `/etc/ai-fallback.env`（600）。
- 回退会调用 9router 的 provider，可能产生费用；不需要时执行 `systemctl stop ai-fallback-proxy` 并恢复 `/root/opt-backups/20261129/aihot-v2.conf.before-ai-fallback`。
- 构建/状态/QA 均有 systemd timer；生产目录 `.bak` 归零（滚动备份写到 `/root`）。

### 自动化质量门禁
- 40 个 Python 单测（render 纯函数、AI 应用数据）。
- 74 应用 live DOM E2E（标题 / h1 / 正文 / 未捕获异常 / CSP violation）。
- 38 项站点交互 QA（导航 / 搜索 / 主题 / 分页 / 工具栏 / 移动端 / 排行榜 / 404 / 构建守卫）。
- 应用目录 E2E（分类 / 搜索 / 收藏 / 最近 / 状态 / 键盘）。
- 看板健康（74 应用 / 76 目标）、站内链接、构建 dry-run。
- 一条命令：
  ```bash
  bash tools/run_checks.sh
  # -> ALL CHECKS PASSED
  ```

---

## 2. 架构

```
上游 /var/www/aihot-daily + PostgreSQL
        │
        ├── build_v2.py / build_v2/render.py / renderers.py
        │        └── 静态产物 → /var/www/aihot-v2
        │
        ├── 74 个独立应用（单文件 HTML / 少量多文件）
        │        ├── tools/gen_apps_manifest.py → data/apps.json
        │        ├── tools/gen_apps_status.py   → data/apps-status.json
        │        └── tools/gen_apps_all.py      → apps-all.html
        │
        └── nginx :9006 → /web/
                 ├── /web/          首页 / 归档 / 搜索 / 榜单
                 ├── /web/<app>/    自建应用
                 ├── /web/forge/    → 127.0.0.1:8099
                 ├── /ai/v1/        → Agent2API（Tailscale，限流）
                 └── /web/family-tree/ → 127.0.0.1:9015
```

- 静态站：Python 构建 → 原子写 → gzip 预压缩 → nginx。
- 应用层：每个应用独立，统一由 manifest/status 目录页聚合。
- 代理层：模型代理、forge、家族树等按 location 独立策略；超时/限流/错误页分离。
- 定时：`aihot-v2-build.timer`（0/9/18 点）、`aihot-apps-status.timer`（每 6 小时）。

---

## 3. 仓库结构（核心）

```
/opt/aihot-v2/
├── build_v2.py                 # 主构建：上游 → PG → 渲染 → 产物
├── build_v2/                   # 构建包（render/assets/ai_apps/db/config）
├── renderers.py                # 首页模板 / 页脚
├── build_search_index.py       # 搜索索引
├── patch_subpages_theme.py     # 子页主题注入
├── tools/
│   ├── gen_apps_manifest.py    # 应用 manifest
│   ├── gen_apps_status.py      # 应用状态 JSON
│   ├── gen_apps_all.py         # 应用目录页
│   ├── portfolio_health.py     # 在线/离线健康检查
│   ├── e2e_portfolio.js        # 74 应用 DOM E2E
│   ├── e2e_apps_all.js         # 目录交互 E2E
│   ├── ai_smoke.py             # AI 端点冒烟（可选）
│   ├── ai-fallback-proxy.mjs   # 主上游失败 → 9router 回退
│   ├── linkcheck.py            # 站内链接检查
│   ├── run_checks.sh           # 一键 10 步验收
│   └── rotate_forge_token.sh   # token 轮换（需新 token）
├── tests/                      # 单测 + README
├── _qa/                        # 38 项 QA / CDP 工具 / 视觉基线
├── docs/                       # 审计、路线图、可复现文档
├── deploy/                     # 部署脚本 + 基线
└── migrations/                 # PG 迁移
```

---

## 4. 快速开始

### 构建
```bash
# 只打印不写盘
python3 build_v2.py --dry-run

# 正式构建（读上游 + PG + 渲染 + gzip）
python3 build_v2.py
```

### 应用目录
```bash
python3 tools/gen_apps_manifest.py
python3 tools/gen_apps_status.py
python3 tools/gen_apps_all.py
```

### 测试
```bash
bash tools/run_checks.sh
# 含 AI 端点冒烟（会发 2 个最小请求）
AI_SMOKE=1 bash tools/run_checks.sh
```

测试矩阵：

| 检查 | 规模 | 说明 |
|---|---|---|
| 单测 | 40 | render 纯函数 / AI 应用数据 |
| 看板健康 | 74 应用 + 2 入口 | 200/401、content-type、title/lang/viewport/h1 |
| 应用 E2E | 74 | live DOM、h1、正文、异常、CSP |
| 站点 QA | 38 | 导航、搜索、主题、分页、移动端、榜单、构建守卫 |
| 目录 E2E | 74 卡片 | 分类、搜索、收藏、最近、状态、键盘 |
| 链接 | 3038 | 3036 OK + 2 AUTH + 0 BAD |
| AI 冒烟（可选） | 2 | `AI_SMOKE=1` 时调用 `/ai/v1/` 与 `/forge-ai/v1/` |
| 构建 | dry-run | 不写盘，验证渲染链 |

---

## 5. 数据契约

`data/apps.json`：
```json
{
  "generated_at": "2026-11-30 00:35",
  "total": 74,
  "categories": ["可视化", "决策与财务", "创作与思维", "游戏与互动", "实验"],
  "apps": [
    {
      "id": "metro3d",
      "title": "中国城市地铁与超级桥梁 · 三维立体视图",
      "desc": "…",
      "category": "可视化",
      "tags": ["可视化", "本地优先", "3D"],
      "featured": true,
      "path": "/web/metro3d/"
    }
  ]
}
```

`data/apps-status.json`：
```json
{
  "generated_at": "2026-11-30 00:37:00",
  "total": 74,
  "ok": 74,
  "apps": {"metro3d": {"status": 200, "ok": true, "ms": 12, "failures": []}}
}
```

---

## 6. 安全与运维

- token：`/etc/nginx/snippets/forge-ai-auth.conf`（600）；轮换用
  `bash tools/rotate_forge_token.sh 'NEW_TOKEN'`，脚本会备份、`nginx -t`、失败自动回滚。
  完整步骤（含上游 profiles.env / s6 重启 / forge-service）：`docs/TOKEN-ROTATION.md`。
- CSP：全局无 `unsafe-eval`；forge 的 location 单独保留（契约校验需要）。
- fail2ban：仅 `nginx-probes` jail；SSH jail 关闭，避免误封。
- 根级 `.env/.git/credentials` → 444；token 看板 Basic Auth。
- 备份：滚动备份写 `/root/opt-backups/`；服务目录不产生 `.bak`。
- AI 上游：`/ai/v1/` 与 `/forge-ai/v1/` 优先走 Tailscale Agent2API；主上游离线时 `ai-fallback-proxy` 自动回退 9router `nice`，响应带 `X-AI-Fallback: 1`。

---

## 7. 参考的开源项目与借鉴点

| 项目 | 借鉴 |
|---|---|
| [gethomepage/homepage](https://github.com/gethomepage/homepage) | 服务分组、状态徽标、快速搜索、书签式入口 → 应用分类 + 状态点 + 搜索 |
| [sissbruecker/linkding](https://github.com/sissbruecker/linkding) | 标签、收藏、最近使用 → 收藏星标 + 最近打开 + tags |
| [newsnext/newsnow](https://github.com/newsnext/newsnow) | 缓存时效、来源状态 → `apps-status.json` + 检查时间 |
| [Pagefind/pagefind](https://github.com/Pagefind/pagefind) | 静态零后端搜索 → 保持静态目录前端检索 |
| [karakeep-app/karakeep](https://github.com/karakeep-app/karakeep) | AI 自动标签 / 全文检索 → 列入后续方向 |

未直接复制代码；借鉴的是交互模式与数据组织方式。

---

## 8. 已知限制与后续方向

1. **AI 主上游离线**：`<NODE_B>`（<YOUR_TAILSCALE_IP_B>）离线，已启用 9router `nice` 回退；恢复后自动走原模型，仍需轮换 token。
2. **ufw / 云安全组**：fail2ban 与 nginx 444 已完成；端口收敛需确认业务白名单。
3. **nginx 拆分**：已完成（主配置 2.8KB + 6 个有序 snippet，`nginx -t` 无冲突）；后续应用可按 snippet 维护。
4. **mp 页模板化**：2,944 个内容页可抽共享 CSS/增量构建。
5. **应用标签人工校准**：当前分类为启发式，后续可按使用数据调整。
6. **多 h1**：`humanport`/`rift` 为原生多 h1，HTML5 合法，后续做语义梳理。

---

## 9. 部署与回滚

- 部署：`deploy/deploy.sh`（服务器 `/opt/aihot-v2`）。
- 构建：`systemctl start aihot-v2-build.service`。
- 状态：`systemctl start aihot-apps-status.service`。
- 回滚：`/root/opt-backups/<date>/`（nginx、CSP、metro3d、应用 h1、备份清单）。
- 未声明 License；如需开源复用，请先补充 License 文件。