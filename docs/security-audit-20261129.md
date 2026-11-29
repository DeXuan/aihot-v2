# 安全与运维审计报告（T5 · 2026-11-29）

> 审计人：安全与运维组 A5（只读审计，未改 nginx/服务/docroot）
> 范围：nginx :9006 及全机暴露面、vb-board API、系统面、运维健康、CSP 评估

## 一、结论总览

高风险 0 项 / 中风险 4 项 / 低风险 5 项。整体底盘良好（TLS、安全头、SSH 密钥-only、备份链路、探针体系都在位），中风险集中在「限速缺失 + 无防火墙 + 服务端缓存死配置」。

## 二、nginx 审计（只读）

| 项 | 现状 | 评级 | 建议 |
|---|---|---|---|
| TLS 协议 | TLSv1.2/1.3，HIGH:!aNULL:!MD5 | ✅ | 无需动 |
| 证书 | acme.sh cron 每天 4 次续期检查，有效期至 2027-01-28 | ✅ | 无需动 |
| 安全头 | HSTS/CSP/XFO/nosniff/referrer-policy 全部在位 | ✅ | 见 CSP 收紧评估 |
| 限速 | 仅 forge_ai zone（30r/m）用于个别 location；**主站 /web/ 与 vb-board API 无任何 limit_req** | ⚠️ 中 | 补丁 patches/nginx-vb-board-cache.md 一并加 |
| vb-board API | 固定上游 vb.csdn.net（非开放代理）；limit_except GET deny all（POST 实测 403）；超时齐备 | ✅ 基本安全 | 但 proxy_cache_valid 是**死配置**：全机无 proxy_cache_path/proxy_cache 指令 → 无服务端缓存，仅浏览器端 120s。补丁可修 |
| autoindex | 未配置 autoindex on（默认 off） | ✅ | 无需动 |
| 备份文件暴露 | conf 有 location ~ (\.(bak|prev|tmp|~|swp|orig)) 拦截规则 | ✅ | 无需动 |

## 三、系统暴露面

| 项 | 现状 | 评级 |
|---|---|---|
| 监听端口 | 11 个 nginx 端口全绑 0.0.0.0：80/443/9001(photovault)/9002(study)/9003+8686(jijin)/9004(aihot-daily)/9006(aihot-v2)/9007(kaoshibao→127.0.0.1:5678)/9999(JH)/20128(9router)；sshd 0.0.0.0:22 | ⚠️ 见决策项 |
| 防火墙 | **ufw inactive**，iptables 仅 ts-input（Tailscale 自带）；PG/socat/3080 均只绑 Tailscale IP（<YOUR_TAILSCALE_IP_A>）→ 不公网 | ⚠️ 中 |
| SSH | PasswordAuthentication no（密钥-only）✅；PermitRootLogin yes（密钥-only 下可接受，建议改 prohibit-password 收紧语义）；fail2ban inactive（密码已关，爆破无效，低危） | 低 |
| 登录记录 | last -8 全部来自 100.70.110.100（Tailscale 用户侧），无异常 IP | ✅ |
| 对外代理 | 9007 反代 127.0.0.1:5678（n8n 类），上游仅本机 | 低 |

## 四、运维健康

| 项 | 状态 |
|---|---|
| 磁盘 | 40G 用 31G（82%）。本轮已安全回收：apt clean ~522M、journal 已无归档可清。/root 14G 大头为 .hermes 5.4G、.nvm 4.0G（自装工具链，未动）；docroot 555M 且持续增长 |
| 内存 | 3.6Gi 总 / 1.9Gi 用 / 1.7Gi available —— 偏紧但健康 |
| 数据库备份 | soulquad 每日 dump 连续正常（11-26/27/28/29 四份，~21MB/份） |
| 监控 | ops-probe 7 项中 5 项 OK；pose/bigfish3d 持续 FAIL（<NODE_B> 节点离线，累计 85 条 ALERT）——已知外部问题，非本机故障 |
| Docker | 空载（0 镜像/容器/卷） |

## 五、CSP 收紧评估

抽样：index.html 内联 `<script>` 3 个、ai-apps.html 9 个、`onclick=` 0 个。
结论：**具备 nonce 收紧条件**——生成器（build_v2 render）为每个内联 script 注入随机 nonce，CSP 的 script-src 从 'unsafe-inline' 改为 'nonce-xxx'（style-src 的 unsafe-inline 保留，内联样式量大）。unsafe-eval 需先排查运行时是否使用 Function()/eval（另测）。
实施约束：**T1 性能组正在重构 index.html 生成逻辑，nonce 收紧必须等其完成后统一实施**，否则冲突。草案见 patches/csp-nonce-draft.md。

## 六、补丁与用户决策项

可直接应用的补丁（等 T1 的 nginx 变更窗口一起上，避免 reload 竞争）：
1. patches/nginx-vb-board-cache.md —— vb-board 服务端缓存修复 + 主站/API 限速
2. patches/csp-nonce-draft.md —— CSP nonce 收紧（依赖 T1 完成后）

需要用户决策的事项：
3. patches/ufw-firewall-plan.md —— 11 个公网端口逐个确认保留/关闭（都是活跃站点，不能擅关）
4. PermitRootLogin yes → prohibit-password（一行变更，重启 sshd）
5. /root 14G 工具链是否清理（.hermes 5.4G / .nvm 旧版本）
6. docroot 555MB 冷数据归档策略（3152 页持续增长）
