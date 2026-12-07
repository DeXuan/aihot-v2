# 运维 Runbook · aihot 项目集群

> 面向值班工程师（含未来的自己）。**按图索骥，不靠记忆**。
> 最近更新：2026-11-18 ｜ 对应 T4（配置入库 + runbook）

## 一、服务拓扑

```
Cloudflare（pose / dafeiyu 子域，DNS 指向各源站）
    │
    ├── <YOUR_TAILSCALE_IP_A>（腾讯云 <CLOUD_VM>，systemd）
    │   ├── nginx :9006  → /var/www/aihot-v2（AI 晨报，静态 + 反代）
    │   │                   ├── /web/data/{rank,search-index,stats}.json
    │   │                   └── :8100/8141 反代 → 102 机（pose）
    │   ├── postgresql :5432（soulquad 库，214MB）
    │   │                   ├── listen: 127.0.0.1 + <YOUR_TAILSCALE_IP_A>(Tailscale)
    │   │                   └── 依赖 network-online.target（systemd override）
    │   ├── cron（每5分钟 ops-probe + app-deep-check）
    │   │   ├── 探活：域名/PG/rank.json/search-index → /var/log/ops-alert.log
    │   │   └── 深度：pose/bigfish 关键页面元素 → /var/log/app-deep-check.log
    │   ├── cron 02:40 soulquad-db-backup → /var/backups/soulquad/db（保留7份）
    │   ├── cron 02:50 soulquad-offsite-sync → scp 到 102 机（异地7份）
    │   └── cron 每10分钟 pgwatch：PG Tailscale 端口未监听则自动重启
    │
    └── <YOUR_TAILSCALE_IP_B>（<NODE_B>，Docker 容器，s6-overlay，restart=unless-stopped）
        ├── nginx :8100 / :3067 / :9003/:9004/:9999 等
        │   └── pose 域名 → proxy_pass http://127.0.0.1:8141
        ├── s6 longrun /etc/services.d/lanpose/run → next-server :8141
        │   └── 崩溃自愈由 s6 负责；日志 /var/log/lanpose-svc.log（若启用）
        ├── /opt/dafeiyu-site/bigfish-3d/  静态站（index.html + js/vendor）
        ├── /opt/dafeiyu-site/bigfish-pet/ 静态站
        └── /root/backups/soulquad-db-offsite/ （84 机异地备份，保留7份）
```

## 二、监控与告警

| 项 | 位置 | 说明 |
|---|---|---|
| 探针 | `/usr/local/bin/ops-probe.py` | 8 项数据层探活；状态机告警（OK↔FAIL 变化时）|
| 深度校验 | `/usr/local/bin/app-deep-check.py` | 3 站关键 HTML 元素校验（可捕错误页/旧版部署）|
| 合并 cron | `/etc/cron.d/ops-probe`（每5分钟） | 调用 `ops-probe-all.sh` |
| 告警日志 | `/var/log/ops-alert.log`、`/var/log/app-deep-check.log` | 结构化，无 webhook 时仅落盘 |
| 主动通知 | 设置 `WECOM_WEBHOOK`/`DING_WEBHOOK`/`TELEGRAM_BOT+TELEGRAM_CHAT_ID` 环境变量 | 任一配置即生效（复用 `_qa/notify_qa_result.py` 约定）|

**验收演练**：`python3 /usr/local/bin/ops-probe.py --test-fail` → 应产生 `ALERT DOWN` 且不误报其他项。

## 三、数据保护

- **本地备份**：`/usr/local/bin/soulquad-db-backup.sh`（cron 02:40，`pg_dump -Fc`，保留7份）
- **异地副本**：`/usr/local/bin/soulquad-offsite-sync.sh`（cron 02:50，scp → 102 机，保留7份）
- **恢复演练**：2026-11-18 已完成——最新 dump 恢复到临时库，`aihot` schema 12 张表、`news_item` 3279 行可查
- **恢复命令**（在 84 机）：
  ```bash
  sudo -u postgres createdb soulquad_restore_tmp
  sudo -u postgres pg_restore -d soulquad_restore_tmp /var/backups/soulquad/db/<最新.dump>
  sudo -u postgres psql -d soulquad_restore_tmp -tAc "select count(*) from aihot.news_item"
  ```

## 四、常见故障排障路径

### 4.1 pose/bigfish 全站 530
1. `tailscale status | grep <NODE_B>` → 判断节点是否 offline（**15h 离线事故即此**）
2. SSH：`ssh root@<YOUR_TAILSCALE_IP_B> hostname` → 不通即节点级故障（需物理开机）
3. 节点在线但站 530：`ssh root@<YOUR_TAILSCALE_IP_B> "ss -tlnp | grep 8141"` → 无监听则 `s6-svc -u /run/service/svc-pose`
4. 有监听但反代错：`grep proxy_pass /etc/nginx/conf.d/dafeiyu-apps.conf` → 应为 8141（**历史双实例事故：曾错配 43123**）

### 4.2 pose 数据配置异常（生图设置）
- 配置方案存在浏览器 localStorage：`lanpose-settings-v1` / `lanpose-model-presets-v1`
- 索引字段压缩键：`v/n/i`，item `u/t/s/b/g/src/tp/d/c/cs/rc`；消费端 fetch 后映射回全名
- 站点 QA：`app-deep-check.py` 校验生图设置/图库等关键元素

### 4.3 rank.json 四榜为空
1. `ss -tlnp | grep 5432` → 只监听 127.0.0.1 即 PG 绑定事故
2. `python3 /usr/local/bin/pgwatch.py` → 自动重启并复核
3. `python3 /opt/aihot-v2/build_v2.py` → 全量重建（rank 43 条是健康基线）
4. 根因防护：`/etc/systemd/system/postgresql.service.d/await-network.conf`（After=network-online.target）

### 4.4 搜索命中异常
- 索引 660KB gzip，`j.i` 压缩键；QA 脚本 6 个已适配（2026-11-17 commit 3c348a3）
- `app-deep-check.py` 校验结构；搜索面板实测关键词命中正常

## 五、发布与变更流程

| 变更类型 | 操作 | 门禁 |
|---|---|---|
| aihot-v2 源码 | push → `git pull` 于 84 机 → `python3 build_v2.py` → 自动 QA（systemd ExecStartPost） | QA 34/34 + 视觉 5/5 |
| 运维脚本 | 编辑本仓 `ops/` → scp 到目标路径 → 实跑验证 | 探针三阶段演练 |
| 102 机 nginx | 改 `ops/remote-102/dafeiyu-apps.conf` → scp → `nginx -t && nginx -s reload` | curl 域名 200 |

**当前 Git 基线**：aihot-v2 main@`58537c6`（工作区干净时）。

## 六、配置索引（全部在本仓 `ops/` 目录）

```
ops/bin/ops-probe.py                 # 数据层探活（84）
ops/bin/app-deep-check.py            # 页面深度校验（84）
ops/bin/pgwatch.py                   # PG 自愈（84）
ops/bin/soulquad-db-backup.sh        # 本地备份（84）
ops/bin/soulquad-offsite-sync.sh     # 异地同步（84→102）
ops/cron/*                           # 4 个 cron 定义
ops/systemd/await-network.conf       # PG 启动顺序 override
ops/remote-102/lanpose-s6-run        # pose 服务定义（102）
ops/remote-102/dafeiyu-apps.conf     # 102 机 nginx 全量配置（含 pose/bigfish 反代）
```

> **铁律**：任何线上配置变更后，必须同步更新本仓 `ops/` 对应文件并提交，否则 runbook 与现场漂移。

## 七、2026-11-29 增补（全站治理轮）

### 7.1 vb-board API（/web/vb-board/api/）
- 性质：固定上游代理（proxy_pass https://vb.csdn.net/api/，Host 重写），**非开放代理**
- 安全：limit_except GET deny all（POST 实测 403）；无应用层注入面
- 已知缺陷：proxy_cache_valid 为死配置（全机无 proxy_cache_path）→ 仅浏览器端 120s 缓存生效
- 修复补丁：`docs/patches/nginx-vb-board-cache.md`（含站点限速 limit_req，等 nginx 维护窗口应用）

### 7.2 异地备份依赖 102 节点
- soulquad-offsite-sync（cron 02:50）目标为 <NODE_B>(<YOUR_TAILSCALE_IP_B>)；节点离线期间 offsite 副本停止更新
- 应对：节点恢复后手动补同步一次：`/usr/local/bin/soulquad-offsite-sync.sh`
- 本地滚动 dump 7 份不受影响；2026-11-29 02:51 为最后一次成功同步

### 7.3 构建调度维护窗口
- 深度改 build_v2 期间：`systemctl stop aihot-v2-build.timer` 防止半成品构建被定时触发并部署
- 完成后**必须** `systemctl start aihot-v2-build.timer` 恢复（enabled 状态不变，仅本次窗口不触发）
- 当前窗口：2026-11-29 22:22 起（日志见 ops-alert.log maint 记录）

### 7.4 治理产物索引
- `docs/build-pipeline-map.md`（patch 判定）· `docs/qa-inventory.md`（134 脚本索引）
- `docs/security-audit-20261129.md` + `docs/patches/`（P1 nginx 补丁 / P2 CSP nonce 草案 / P3 ufw 决策项）
- `_archive_20261129/`（49 项可逆归档，MANIFEST.md 为准）
- **活脚本勿归档**：patch_subpages_theme.py（theme-inject timer 在跑）与 patch_related.py（构建链内）

### 7.5 vb-board 缓存与限速（P1 补丁已应用 2026-11-30 00:11）
- 服务端缓存：proxy_cache vb_cache 120s（proxy_ignore_headers 应对上游 max-age=0），X-Cache-Status 响应头可观测（HIT/MISS/EXPIRED）
- API 限速：vbapi zone 60r/m burst=30，仅限 /web/vb-board/api/（主站不限速，防误伤浏览）
- 配置文件：/etc/nginx/conf.d/proxy-cache.conf（仓库副本 ops/nginx/proxy-cache.conf）
- 上游行为：vb.csdn.net products 无 Cache-Control、summary max-age=0 → 必须依赖本地缓存

### 7.6 构建互斥锁：双流水线并发防护（R1，2026-11-30 上线）

背景：2026-11-30 00:05 调度构建与另一条并行流水线在 9 分钟内互相覆盖 docroot
产物（00:05 产出 cats 空壳 1.26MB，00:14 被对方覆盖为 1.57MB）。本机制保证
**任意时刻至多一个构建进程写 docroot**。

**两层机制**（互补）：
1. 权威锁 · `build_v2.py` 内 `fcntl.flock`（排他锁，`/var/lock/aihot-build.lock`）：
   正式构建开始抢锁，持锁贯穿全程，`try/finally` 在所有退出路径（含异常）
   释放；进程被 SIGKILL 也由内核自动释放，无死锁残留。锁被占用时每 5s 重试、
   最长排队 480s（选等待而非立即放弃：调度构建代表上游/PG 有新数据，快速放弃
   会整轮丢更新；480s 覆盖一次正常构建 ~40s 的时长，且 < TimeoutStartSec=900）。
   排队超时 exit 3（非零 → ExecStartPost 的 QA/guard 全不跑，上一版产物不动）。
2. systemd 兜底 · drop-in `aihot-v2-build.service.d/zz-r1-build-lock.conf` 的
   ExecStartPre：用 `flock -n /var/lock/aihot-build.lock -c true` 拿-立放探测锁，
   被占用则打印提示并 exit 1 → 本次构建拒绝启动，ExecStart 与全部 ExecStartPost
   不执行；同时把 TimeoutStartSec 300→900（480 排队 + 300 构建 + smoke 余量）。
   不用 flock 包裹 ExecStart 的原因：包裹会让 systemd 层持锁全程，python 内层
   再 flock 同一文件会因「同一文件不同 open file description 互斥」自死锁。

**各入口行为**：
- `systemctl start aihot-v2-build.service`（定时器/手动）：ExecStartPre 探测，
  锁忙 → 快速失败（journal 见 [build-lock] 提示）；锁闲 → 进入 python 拿锁。
- 裸 `python3 build_v2.py`：直接在 python 层抢锁，锁忙打印
  "[build-lock] …被其他构建占用，最长等待 480s" 并排队，超时 exit 3。
- `--dry-run` / `--check`：不写 docroot，不经过锁（免锁直行）。
- ExecStartPre 链次序（字典序）：hwtm 补条目（-）→ R1 锁探测（阻断）→
  R3 deploy_guard 快照（-）。ensure_diy_entry.py 只写源码 build_v2/render.py
  （幂等+原子，不写 docroot），不纳入 docroot 互斥锁。
- 与 R3 deploy_guard（§7.8）的防并发双回滚 flock 互补不冲突（不同锁文件）。

**排障路径**：
- 锁忙被拒 → 先看谁持有：`fuser -v /var/lock/aihot-build.lock`（活进程）
  或 `cat /var/lock/aihot-build.lock`（持锁者 pid/时间/命令行痕迹，释放后残留，
  判活以 fuser / journal 为准）。
- systemd 路径：`journalctl -u aihot-v2-build.service | grep build-lock`。
  ExecStartPre 失败即锁忙，属正常防护，稍后重跑 `systemctl start` 即可。
- python 路径排队超时（exit 3）：构建 ~40s，480s 仍抢不到说明有异常持锁者，
  按 fuser 定位；必要时 `kill <持锁pid>`（flock 随进程消失，锁自动释放）。
- 锁文件在 tmpfs（/run/lock），重启自动清空，无需人工清理。

**改动清单**（备份均在原文件旁 `.bak-r1-20261130-*`）：
- `/opt/aihot-v2/build_v2.py`（+import fcntl、`_acquire_build_lock/_release_build_lock`、
  `__main__` 分派 try/finally；构建主逻辑未动）
- `/etc/systemd/system/aihot-v2-build.service.d/zz-r1-build-lock.conf`（新 drop-in）
- `/opt/aihot-v2/ops/RUNBOOK.md`（本小节）

**验证记录**（2026-11-30 00:54-01:02）：a 正常构建 exit 0 + QA 38/38（含 K1-K3）；
b 双裸 python 并发完全串行（B 排队 45s 后接力成功）+ 裸 python 持锁时 systemctl
被 ExecStartPre 拒绝（RC=1，QA/guard 未触发）；c 并发后产物 index.html 1.57MB
完整、K1 catSecs=21 / K2 inlineRank=0 / K3 rankBoards=20 全过。

### 7.8 部署保险：部署后 smoke + 自动回滚（R3，2026-11-30 上线）

背景：00:05 调度构建曾产出 cats 空壳版并上线且旧门禁未拦（教训见 K1-K3 守卫）。
本机制让守卫失败时**自动止损**，秒级恢复上一版产物。

**流程**（挂接在 aihot-v2-build.service 上）：
1. 构建前：build ExecStartPre（drop-in `build.service.d/zz-r3-deploy-guard.conf`）→
   `deploy_guard.py snapshot`：快照 docroot 关键产物（index.html / index.html.gz / sitemap.xml /
   404.html + data/*.json 与 .gz 配对，共 17 文件约 6MB）到 `/var/backups/aihot-deploy/snap-<ts>/`，
   含 MANIFEST md5 清单；**滚动保留 5 份**（仅清理本目录 snap-*，不触碰 docroot）。
2. 构建后：build ExecStartPost 先 `systemctl start aihot-v2-deploy-guard.service`（阻塞，约 1s）→
   `deploy_guard.py guard` 跑 smoke（`_qa/deploy_smoke.js`，无 Chrome，实测 0.1-0.2s）：
   S0 首页 200 + S1-K1 catSecs≥15 + S2-K2 AIHOT_RANK=0 + S3-K3 rankBoards≥20 +
   S4 三个数据端点（rank/stats/search-index）200 且 JSON 可解析。
   **先于全量 QA 执行，止损不等 QA**。
3. smoke 失败 → 自动回滚：从最近快照还原（逐文件 md5 复核）→ 复跑 smoke 确认 → 写告警日志。
   回滚后仍失败 → [ROLLBACK-CRITICAL]，需人工介入。

**改动清单**：
- `_qa/deploy_smoke.js`（新）：轻量 smoke；`--file <path>` 文件模式用于演练（K 断言不动 docroot）
- `ops/bin/deploy_guard.py`（新）：snapshot / smoke / guard / rollback 四个子命令
- `/etc/systemd/system/aihot-v2-deploy-guard.service`（新单元）
- `/etc/systemd/system/aihot-v2-build.service`（加 1 行 ExecStartPost，备份 .bak-r3-20261130-003948）
- `/etc/systemd/system/aihot-v2-build.service.d/zz-r3-deploy-guard.conf`（新 drop-in，ExecStartPre）
- 与 aihot-v2-qa-audit.service 并存不冲突：guard 只做快照+轻量 smoke+回滚；38 项全量 QA（含 Chrome）
  照旧在其后运行，互不读写对方状态。

**日志与排障路径**：
- 部署守卫日志：`/var/log/aihot-v2-deploy-guard.log`（[SNAPSHOT] / [SMOKE] / [GUARD-PASS] /
  [GUARD-FAIL] / [ROLLBACK] / [RESTORE] / [SMOKE-AFTER] / [ROLLBACK-OK] / [ROLLBACK-CRITICAL]）
- 最近一次回滚详情：`/var/backups/aihot-deploy/LAST_ROLLBACK.json`；最近 smoke 明细：同目录 `last_smoke.json`
- 排障：smoke 单跑 `node /opt/aihot-v2/_qa/deploy_smoke.js`；手动回滚
  `python3 /opt/aihot-v2/ops/bin/deploy_guard.py rollback [--from snap-目录]`；演练用 `--file` 模式
- 演练记录（2026-11-30 00:39-00:46）：a 正常构建快照+smoke 全过；b 注入缺 cats 版 → K1 拦截 →
  自动回滚 17/17 文件 md5 复核一致 → 复检 PASS；c 空壳版 file 模式被 K1/K2/K3 三重拦截
- 已知边界：K3 阈值 data-rank-board≥20 与当前产物计数（20）贴边，若榜单结构再增删需同步调
  qa_full_audit.js 与 deploy_smoke.js 两处阈值

### 7.7 /ai/v1/ 来源防护(R2 补丁已应用 2026-11-30 00:43–00:50)
- 三分类:本站 Origin/Referer(punycode/中文域名,:443/:9006)→ 宽档(原 forge_ai 30r/m 不变);空 Origin+Referer(同源 curl/服务端)→ 放行但严档 forge_ai_blank 12r/m burst6 单独记账;带非法 Origin/Referer → 403(rewrite 阶段拒绝,不耗限额,伪造/兄弟端口/null 全 403)
- 另加 limit_conn 10/IP;专门日志 `/var/log/nginx/forge-ai-guard.log`(origin/referer/ua/state 全量,含 403 与上游兜底响应;无 token;logrotate 按天)
- 配置:`/etc/nginx/conf.d/00-forge-ai-guard.conf`(00- 前缀必须:conf.d 字母序加载,log_format 为解析期检查)+ aihot-v2.conf 的 /ai/v1/ 防护块与专用 @ai_v1_upstream_unavailable 兜底(error_page 重定向会切 location 日志配置,共享兜底块不记账)
- 每日额度:nginx 原生无此原语,替代 = limit_conn + blank 严档 + guard 日志按天聚合(docs/patches/ai-v1-origin-guard.md §2)
- 回滚:`aihot-v2.conf.bak-r2-20261130-004238` / `-005025` + 删 00-forge-ai-guard.conf + reload;/forge-ai/v1/ 未接入,下轮可复用同一 map
- token 轮换等上游稳定后按 `docs/patches/rotate-forge-token-runbook.md` 执行(00:54 另一会话已将上游改为 127.0.0.1:3068 本地中继,与本防护正交,复验 200/403 不变)

### 7.9 构建调度表（勘误 2026-11-30）
- 实际 OnCalendar：**每日 00:05 / 09:05 / 18:05**（`systemctl cat aihot-v2-build.timer` 为准）
- 勘误：nginx conf 内曾有「每 3 小时重建」注释，系误写（已修正）；T1 性能组的调度前提曾受其误导
- 构建（flock+guard）与 QA 全量在每次触发自动执行；发布快照用 tools/publish-export.sh

### 7.10 SRE 观测告警（路线图 #10/#3 落地 2026-11-30）
- `/usr/local/bin/sre_alerts.py`（cron */15，边缘触发写 ops-alert.log）
- 四项：证书 <30 天 / 磁盘 ≥90% / 构建·QA 退出码非 0 / /ai/v1/ 每日额度软记账（>1000 或单 IP>300）
- 状态文件 /var/run/sre-alerts.state；首跑基线：证书 59 天、磁盘 83%、当日 /ai/v1/ 146 次（bad=57——来源防护实测生效）

### 7.11 fail2ban 来源防护 jail（R2 残余闭环 2026-11-30）
- jail `aihot-originguard`：forge-ai-guard.log 的 state=bad（伪造 Origin）×5 次/10min → 封 1h
- 实测：111.229.32.106 的 57 次伪造全命中干跑；127.0.0.1（本机中继）零误伤
- 关键坑：fail2ban 匹配剥离日期后的行——filter 中**不要锚定 [date] 段**
- 排障：`fail2ban-client status aihot-originguard`

### 7.12 内容生命周期周检（路线图 #18 部分落地 2026-11-30）
- 每周日 05:00：linkcheck 全量死链 + sitemap 一致性（/opt/aihot-v2/ops/bin/weekly_content_check.sh）
- 验收基线：3038 链接 0 BAD / sitemap 3196 条 0 缺失；异常写 ops-alert.log [SRE/CONTENT]
- 归档/下线规则（产品决策部分）待立项
