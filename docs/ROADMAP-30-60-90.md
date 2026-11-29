# aihot-v2 30/60/90 天路线图

- 基线：2026-11-29 审计；74 应用、3,152 个根级 HTML、站点 446MB、每日 7,183 请求/47 IP
- 原则：先封 P0 风险，再做可维护性与产品收敛；每项都有验收与回滚
- 角色：SRE=运维/安全，FE=前端性能，BE=构建/后端，Content=内容/数据，PM=产品/设计

## 已完成基线（2026-11-29）

- nginx token 外置/限流/forge 头去重；CSP 全局去 `unsafe-eval`（forge 保留）
- metro3d 双 module 外置 + 长缓存；metro-3d 自托管 Three r160（修掉 unpkg/CSP 冲突）
- 40 单测、74 应用 E2E、38 项 QA、健康检查、一键 `tools/run_checks.sh`
- 173 个 `.bak`/115.3MB 移出；定时构建恢复

## 0–30 天（P0/P1：把风险关掉）

| ID | 优先级 | 任务 | 负责 | 人日 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| 1 | P0 | 轮换 forge Agent2API token，更新 snippet，purge 旧归档 | SRE | 0.5 | 上游配合 | 工具已就绪 `tools/rotate_forge_token.sh`；**当前 <NODE_B> 离线，待恢复+新 token** |
| 2 | P0 | 启用 fail2ban（nginx .env/.git/400 探针 jail）；云安全组只放 80/443/9006 | SRE | 1 | 端口清单 | **fail2ban 已完成**；云安全组/端口收敛待执行 |
| 3 | P0 | `/ai/v1/` 加来源校验/每日额度（nginx map 或边缘 WAF） | SRE | 1.5 | 1 | 异常来源 429；正常应用不受影响 |
| 4 | P1 | `token-data.js` 登录保护或工作区名脱敏；数据文件 no-store | BE/SRE | 1 | 无 | **已完成 2026-11-30**：Basic Auth，匿名 401、凭据 200 |
| 5 | P1 | nginx 拆分为站点主配置 + 每应用 snippet；安全头单源 include | SRE | 2–3 | 4 | **已完成 2026-11-30**：主配置 2.8KB + 6 snippet；`nginx -t` 无 conflict |
| 6 | P1 | CSP 去 `unsafe-eval`（forge 保留覆盖） | SRE | 1 | 5 | **已完成 2026-11-29**；E2E 74 应用 0 violation |
| 7 | P1 | 部署后 smoke：首页/forge/ai 403/3 应用 + 自动备份 | SRE | 1 | 无 | 每次发布自动跑，失败自动回滚 |
| 8 | P1 | 备份保留策略：每月 tar.gz，保留最近 2 份 | SRE | 0.5 | 无 | 服务目录 0 `.bak`；归档可恢复 |

## 30–60 天（P1/P2：性能与可维护性）

| ID | 优先级 | 任务 | 负责 | 人日 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| 9 | P1 | metro3d 二次优化：vendor/app 压缩、按需加载、首屏 skeleton | FE | 3–5 | 8 | 已完成外置/缓存（LCP -10.6%，二次 1KB）；剩余压缩+skeleton，目标 LCP ≤1.2s |
| 10 | P1 | 观测：uptime/证书/磁盘/构建失败告警；每周 portfolio_health + E2E | SRE | 2 | 7 | 故障 5 分钟内告警；周报自动生成 |
| 11 | P2 | 应用目录补齐 74/74；4 个零入链应用上线或归档 | PM/Content | 2 | 无 | **已完成机器生成 apps-all（74/74）**；策展目录仍 47，可后续补文案 |
| 12 | P2 | 2,944 个 mp 页抽共享 CSS，改模板化增量构建 | Content/BE | 5–8 | 5 | 站点 -30MB、构建 <25s、视觉 diff 0 |
| 13 | P2 | 多 h1 梳理（humanport 6 / rift 2），统一标题层级 | FE | 1 | 无 | 每页 1 个主 h1 + 语义 h2/h3 |
| 14 | P2 | `render.py` 拆模块（解析/渲染/SEO/资源），补快照测试 | BE | 3 | 12 | 构建时间不升；回归可拦截 |

## 60–90 天（P2/P3：产品与容量）

| ID | 优先级 | 任务 | 负责 | 人日 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| 15 | P2 | 产品 IA：资讯 / 实验室分入口；应用落地页、精选集、首访引导 | PM/设计/FE | 5–8 | 11 | 应用点击率、首页跳出率可量化 |
| 16 | P2 | 隐私友好埋点：应用打开、搜索词、pane 切换 | FE | 2 | 15 | 可回答“哪些应用真被用” |
| 17 | P2 | 容量：8K 海报/视频迁对象存储或 CDN；图片 WebP/AVIF | SRE | 3 | 预算 | metro3d 仓库 <50MB，首屏不变 |
| 18 | P3 | 内容生命周期：归档/下线规则、死链周检、sitemap 自动对齐 | Content/BE | 2 | 11 | 每周 0 死链；sitemap 与页面一致 |

## 执行与验收节奏

- **每周一**：`python3 tools/portfolio_health.py` + `node tools/e2e_portfolio.js`；0 失败为绿色。
- **每周五**：`node _qa/qa_full_audit.js`（38 项）+ `python3 /tmp/linkcheck.py`；0 失败为绿色。
- **每月**：备份归档、证书到期检查、磁盘/端口复核；更新本路线图。
- **发布门禁**：`nginx -t`、40 单测、健康检查、首页/forge/ai 403 三条 smoke 全绿才发布。

## 已知未完成（不在本轮擅自执行）

1. token 轮换（需上游配合）
2. fail2ban/ufw 与端口收敛（需云安全组确认）
3. `token-data.js` 访问控制
4. CSP `unsafe-eval` 收紧
5. nginx 拆分与 443/8686 冲突修复
6. 应用目录补齐/零入链应用处置
7. mp 页模板化与对象存储