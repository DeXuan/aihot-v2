# /ai/v1/ 来源防护补丁(origin guard)— 2026-11-30

- 实施:安全组 R2(会话);关联:`AUDIT-20261129.md` §3 P0(限流+token 外置已完成)§11(上游离线)
- 范围:仅 `aihot-v2.conf`(:9006)的 `location /ai/v1/` 及其专属兜底;**`/forge-ai/v1/` 未接入未改动**
- 前置事实:上游 Agent2API(<NODE_B> <YOUR_TAILSCALE_IP_B>:3067)2026-11-30 00:53 起间歇恢复,真实调用已可 200

## 1. 调用面测绘(改动前 grep 实测)

- **20 个前端调用文件,全部位于站点 docroot `/var/www/aihot-v2/`**(即 :9006 同源):
  `echo.html`、`destiny.html`、`fengshui.html`、`sonic.html`、`ziling.html`、`ziling_v2.html`、
  `xinliu.html`、`yilu.html`、`ink.html`、`genesis.html`、`emergentia.html`、`quantumself.html`、
  `wanxiang.html`、`wanxiang-2.html`、`wanxiang/wanxiang.html`、`wanxiang/echo.html`、
  `wanxiang/muse.html`、`wanxiang/memory.html`、`muse/index.html`、`forge-debate/index.html`
- 调用模式统一:`fetch(location.origin + '/ai/v1/chat/completions', POST, Content-Type: application/json)`;无 `X-Requested-With` 等自定义头;destiny/fengshui 前端带的 `Authorization` 会被 nginx 注入覆盖(snippet 的 `proxy_set_header` 后写生效),前端不持有真 token
- 浏览器特征:同源 POST 必带 `Origin: https://xn--888-vw3e05fxyzc07e.cn:9006`(IDN 域名浏览器必发 punycode;9006 非默认端口必带);`Referer` 为全 URL(Referrer-Policy: strict-origin-when-cross-origin)
- **服务端/定时/跨域调用方:0 个**。cron、systemd timers、/opt 下脚本、全盘 `9006/ai/v1` 与 `ai/v1` grep 均无(diy_stats/build 链不调 AI);FORGE(8099,/web/forge/)不经 /ai/v1/;forge-debate 前端走 `/forge-ai/v1/`

## 2. 方案设计

### 三分类(map)+ 分档处置

| 分类 | 判定 | 处置 |
|---|---|---|
| `ok` 站内 | Origin 非空且匹配白名单;或 Origin 空、Referer 匹配 | 放行,宽档 = 原有 `forge_ai` 30r/m per IP(不动) |
| `blank` 空来源 | Origin 与 Referer 均为空(curl/服务端同源调用) | 放行,但**严档单独记账**:`forge_ai_blank` 12r/m per IP + burst 6 |
| `bad` 非法 | 带 Origin/Referer 但不匹配白名单 | **403**,在 rewrite 阶段(`if return`),先于 limit_req,不消耗任何限额 |

白名单正则(两种域名形式 + 端口变体,https only):
`^https://(xn--888-vw3e05fxyzc07e\.cn|恭喜发财888\.cn)(:443|:9006)?$`(Referer 版多一个 `(/|$)` 锚)

### 放行策略理由

1. **空 Origin 放行但单独记账**:合法服务端/命令行调用天然无 Origin,一刀切 403 会误伤;但该档无法自证同源,故收紧到 12r/m 并独立 zone,滥用可见可限。浏览器正常用户(20 个调用面)不会落入此档。
2. **带非法 Origin/Referer 一律 403**:浏览器由同源策略保证不可能为本站页面发出他站 Origin,凡伪造即非浏览器正常路径;`Origin` 优先于 `Referer`(两者同时存在且冲突时拒)。
3. **端口只留 :443/:9006**:测绘显示兄弟端口(9001/9004/9999 同域其他 vhost)零调用方;拒绝它们可防站内跨应用无 CORS 读、纯烧额度的 no-cors POST。
4. `Origin: null`(沙箱 iframe/file:// 场景)也按非法处理——本站 20 个调用面均非该场景。

### 每日额度:结论与最简替代

- **结论:nginx 原生无"按日重置额度"原语**(limit_req 是漏桶速率,limit_conn 是并发数),不引 lua/njs 无法实现真每日额度。
- **最简替代(本轮已实施)**:`limit_conn forge_ai_conn 10`(每 IP 并发上限)+ blank 严档 12r/m + 专门日志全量记账。
- 软额度(后续可选,零新依赖):cron 每日聚合 guard 日志,超阈值 IP 进 deny map:
  `awk '{d=substr($4,2,11); k=d" "$1; c[k]++} END{for(x in c) print x, c[x]}' /var/log/nginx/forge-ai-guard.log`

### 结构要点(两个易踩的坑,均已处理)

1. **conf.d 字母序加载**:`log_format` 是解析期检查,定义文件必须先于引用文件 → 新文件命名 `00-forge-ai-guard.conf`。
2. **error_page 内部重定向会切换 location 配置**:命中 `error_page 502 504 = @ai_upstream_unavailable` 的请求按命名 location 的日志配置落盘(原共享块无 guard 日志),上游离线期 ok/blank 记账会漏 → 新增 `/ai/v1/` 专用 `@ai_v1_upstream_unavailable`(响应内容与共享块**逐字相同**,仅多双 `access_log`);共享块本身未动,`/forge-ai/v1/` 行为不变。

## 3. 变更文件清单与备份

| 文件 | 变更 | 备份/快照 |
|---|---|---|
| `/etc/nginx/conf.d/00-forge-ai-guard.conf` | 新增:2 组 map(三分类)、`$forge_ai_origin_bad`、blank zone 12r/m、conn zone、`log_format forge_ai_guard` | 快照 `ops/nginx/00-forge-ai-guard.conf` |
| `/etc/nginx/conf.d/aihot-v2.conf` | ① `/ai/v1/` location 顶部插入 9 行防护块(`if` 403、`limit_req zone=forge_ai_blank`、`limit_conn`、双 `access_log`);② `error_page` 改指 `@ai_v1_upstream_unavailable` + 新增该命名 location(位于 /ai/v1/ 块之后) | 备份 `.bak-r2-20261130-004238`(①前)、`.bak-r2-20261130-005025`(②前);快照 `ops/nginx/aihot-v2-84.snapshot-20261130-004338.conf`、`-20261130-005025.conf` |

未动:`forge-ai-zone.conf`(30r/m 定义)、`snippets/forge-ai-auth.conf`(600,token 外置产物)、`/forge-ai/v1/`、`@ai_upstream_unavailable`、其他全部 location。仓库副本 = `ops/nginx/` 快照。

## 4. 验证记录(2026-11-30 00:46 初测 / 00:53–00:54 终测,脚本 /tmp/verify_r2.sh)

| 项 | 结果 |
|---|---|
| a) 合法 Origin(punycode:9006 / UTF-8:9006 / :443)| **HTTP 200**(真实补全,3 个模型名均 200;上游恢复后) |
| a) 空 Origin(curl 同源) | 通过防护到上游(上游离线期 503 JSON + Retry-After:30;恢复后 200,见 guard 日志 `state=blank` 200 条目) |
| b) 伪造 Origin evil / 仅 evil Referer / `Origin: null` / evil+好Referer / 兄弟端口:9999 / http 方案 | 全部 **403** |
| c) 突发限流:空 Origin 25 连发 | 7 发到达上游(=blank 档 burst6+1),**18 发 LIMIT-503**(nginx 默认页,原 30r/m + 新 12r/m 双档生效) |
| c) 伪造 Origin 15 连发 | **15×403**(rewrite 阶段拒绝,零限流消耗) |
| c) GET /ai/v1/ | 403(`limit_except POST` 原有行为不变) |
| d) 3 代表应用(echo/destiny/wanxiang)页面 | 页面 200;模拟其真实请求头 POST → 通过防护到上游,最终 200 |
| e) `nginx -t` | 语法通过;全站抽查:`/`301、`/web/`200、`/web/forge/`200、`/web/forge-debate/`200、`/web/apps-all.html`200、`/web/metro3d/`200、`/web/token-dashboard.html`401(预期登录门) |
| 日志 | guard 日志三态齐全(ok/blank/bad);`grep -ci bearer` = **0**(无 token 泄漏);logrotate 按 `/var/log/nginx/*.log` 每天轮转保留 14 天 |

注:真实 200 验证消耗 3 次最小补全(max_tokens=8)。

## 5. 回滚

```bash
# 完整回滚(回到 2026-11-30 改前状态)
cp -a /etc/nginx/conf.d/aihot-v2.conf.bak-r2-20261130-004238 /etc/nginx/conf.d/aihot-v2.conf
rm /etc/nginx/conf.d/00-forge-ai-guard.conf
nginx -t && systemctl reload nginx

# 只回滚第②步(保留 origin guard,恢复共享兜底)
cp -a /etc/nginx/conf.d/aihot-v2.conf.bak-r2-20261130-005025 /etc/nginx/conf.d/aihot-v2.conf
nginx -t && systemctl reload nginx
```

## 6. 风险与备注

- 伪造来源 403 不耗限额但会进 guard 日志,便于后续接 fail2ban(现网 fail2ban 只监听 aihot-*.log 探针 jail,未接入本日志)。
- 若未来出现合法的兄弟端口/其他域调用需求:改 `00-forge-ai-guard.conf` 两个正则的端口/域段即可,无需动 aihot-v2.conf。
- `state=blank` 档 12r/m 若影响未来新增的服务端脚本:提 rate,或在 map 中为该来源加白。
- **`/forge-ai/v1/` 建议下轮接入同一 map**(复制 if/limit_req/limit_conn 三行 + error_page 指向,一次窗口完成),本轮按任务边界未动。
- token 不在任何日志中(guard 日志只有 origin/referer/ua/state);轮换 token 见 `docs/patches/rotate-forge-token-runbook.md`。

## 7. 并行变更记录(2026-11-30 00:54)

- 同窗口另一会话将 `/ai/v1/` 与 `/forge-ai/v1/` 的 proxy_pass 由 `<YOUR_TAILSCALE_IP_B>:3067`(<NODE_B>)改为 `127.0.0.1:3068` 本地中继,并加 `proxy_buffering off;`(响应流式)。
- 该变更与本防护正交(来源校验在上游之前);变更后复验:合法 Origin 真实调用 200、伪造 Origin 403,均不变。
- 本文档 §1/§4 中"上游 3067/<NODE_B>"的表述指当时实测环境,现网上游以 conf 为准(127.0.0.1:3068)。
