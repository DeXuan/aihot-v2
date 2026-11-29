# forge/AI token 轮换操作手册(待 <NODE_B> 稳定在线后执行)

- 适用:`/ai/v1/` 与 `/forge-ai/v1/` 共用同一 Bearer token(nginx 注入,前端不持有)
- 工具已就绪:`/opt/aihot-v2/tools/rotate_forge_token.sh 'NEW_TOKEN'`(只改 `/etc/nginx/snippets/forge-ai-auth.conf`,自动备份→`nginx -t`→reload→失败自动还原)
- 阻塞原因(AUDIT-20261129 §11):需上游 Agent2API(<NODE_B> <YOUR_TAILSCALE_IP_B>:3067)换发新 token;节点曾离线,恢复后按本手册执行
- 配合文档:来源防护见 `ai-v1-origin-guard.md`(轮换不影响 guard;guard 日志不含 Authorization,无泄漏面)

## 0. 前置检查

```bash
# 1) 节点在线判据:连续 3 次 200/401(000=离线,等待)
for i in 1 2 3; do curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 http://<YOUR_TAILSCALE_IP_B>:3067/v1/models; sleep 5; done
# 2) 上游已换发 NEW_TOKEN(线下渠道获取;不写入任何文件/日志/文档)
# 3) 当前 snippet 权限基线:应为 600 root
stat -c '%a %U %n' /etc/nginx/snippets/forge-ai-auth.conf
```

## 1. 轮换步骤

```bash
cd /opt/aihot-v2
# 用 read -rs 避免新 token 进入 shell history(命令行存的是 "$NEW" 字面量,非明文)
read -rs NEW && bash tools/rotate_forge_token.sh "$NEW" && unset NEW
```

脚本自动完成:备份到 `/root/opt-backups/20261129/forge-ai-auth.conf.before-rotate-<ts>`(600)→ 以 600 权限写入新 snippet → `nginx -t` → reload;`nginx -t` 失败会自动还原旧 snippet 并退出。

## 2. 验证(轮换后 5 分钟内做完)

```bash
H='https://xn--888-vw3e05fxyzc07e.cn:9006'
# 1) 来源防护未受影响:伪造 Origin 仍 403
curl -sk -X POST $H/ai/v1/chat/completions -H 'Content-Type: application/json' \
  -H 'Origin: https://evil.example.com' -d '{"model":"x","messages":[]}' -o /dev/null -w 'evil=%{http_code}\n'   # 应 403
# 2) 新 token 生效:合法 Origin 真实最小 POST → 200
curl -sk -X POST $H/ai/v1/chat/completions -H 'Content-Type: application/json' \
  -H "Origin: $H" \
  -d '{"model":"deepseek-v4-pro","messages":[{"role":"user","content":"回复ok"}],"max_tokens":8}' \
  -o /tmp/rt.json -w 'good=%{http_code}\n'; head -c 200 /tmp/rt.json; echo; rm -f /tmp/rt.json
# 3) /forge-ai/v1/ 同 token:同法最小 POST → 200
# 4) 旧 token 已在上游吊销:确认旧 token 直连上游 401(上游侧执行)
# 5) guard 日志正常:tail -3 /var/log/nginx/forge-ai-guard.log(只有 origin/referer/ua/state,无 token)
```

判读:`good=200` 成功;`401/403` = token 未生效 → 检查上游侧是否同步换发、snippet 内容权限;限流 503 = 等 65s 重试(不要连环重试消耗窗口)。

## 3. 回滚

```bash
# 手工回滚(脚本自动回滚外的兜底)
TS=<备份时间戳>
cp -a /root/opt-backups/20261129/forge-ai-auth.conf.before-rotate-$TS /etc/nginx/snippets/forge-ai-auth.conf
chmod 600 /etc/nginx/snippets/forge-ai-auth.conf
nginx -t && systemctl reload nginx
```

注意:回滚到旧 token 仅在上游尚未吊销旧 token 时有效;若已吊销,需上游再签发。

## 4. 注意事项

- **严禁**把新 token 写进任何日志、文档、报告、命令历史(用 `read -rs` 传参);验证输出只记录 http_code 与响应头。
- snippet 同时服务 `/ai/v1/` 与 `/forge-ai/v1/`,轮换后两条通道一起换,缺一不可验证。
- 上游吊销旧 token 后,归档中的旧 token 副本(`/root/nginx-backups/20261129/` 下旧 conf 备份等)即全部失效,可择期清理。
- 轮换不影响限流/来源防护(两者在不同文件,互不引用)。
