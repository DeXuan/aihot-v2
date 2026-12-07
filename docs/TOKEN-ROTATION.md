# forge / Agent2API Token 轮换手册

> 状态说明：当前主上游 `<NODE_B>`（<YOUR_TAILSCALE_IP_B>）离线时，AI 请求由 `ai-fallback-proxy` 回退到本机 9router。
> 轮换完成前，Web nginx 与上游必须使用**同一个**旧 token；新 token 暂存在服务器 `/root/.new_forge_token.pending`（600），不进仓库。

## 1. 涉及的位置（四处必须一致）

| 位置 | 说明 |
|---|---|
| 上游 `/opt/agent2api-watch/profiles.env` | `PRIMARY_TOKEN=...`，**值带双引号**，600 |
| 上游 `/root/.claude/settings.json` | `env.ANTHROPIC_AUTH_TOKEN` |
| Web `/etc/nginx/snippets/forge-ai-auth.conf` | `proxy_set_header Authorization "Bearer ...";`，600 |
| Web `/opt/forge-service/.env` | `FORGE_LLM_TOKEN=...`，600（forge-service 自己的模型调用） |

## 2. 为什么不能只 reload

上游 nginx 的 `init_by_lua_block` 只在 **master 启动**时读取 `profiles.env`。`nginx -s reload` 不会重跑它，改完 token 必须：

```bash
s6-svc -r /run/service/svc-nginx     # 容器内 s6 托管
```

## 3. 轮换步骤（上游在线时）

```bash
# 0) 生成新 token（在 Web 服务器，600 权限文件，不进命令行历史）
umask 077
printf 'sk-a2a-%s' "$(openssl rand -hex 24)" > /root/.new_forge_token.pending

# 1) 上游：备份并写入新 token（保留双引号格式）
#    profiles.env: PRIMARY_TOKEN="<NEW>"
#    settings.json: env.ANTHROPIC_AUTH_TOKEN=<NEW>
s6-svc -r /run/service/svc-nginx

# 2) 上游验证（去掉引号后比较）
#    新 token chat=200；旧 token=401

# 3) Web：切换 nginx（脚本会备份 + nginx -t + reload）
bash /opt/aihot-v2/tools/rotate_forge_token.sh "$(cat /root/.new_forge_token.pending)"

# 4) Web：forge-service 同步
#    /opt/forge-service/.env: FORGE_LLM_TOKEN=<NEW>（600）
systemctl restart forge-service

# 5) 验证主链路（fallback=0 表示主上游生效）
python3 /opt/aihot-v2/tools/ai_smoke.py
```

## 4. 验证判据

- `ai_smoke.py` 两个端点均 `200` 且 `fallback=0`；
- 旧 token 在上游 `401`；
- `systemctl is-active forge-service` 为 active；
- `/web/forge/` 200。

## 5. 回滚

- Web nginx：`/root/opt-backups/<date>/forge-ai-auth.conf.before-rotation`
- 上游：`profiles.env.bak-rotate3-*`、`settings.json.bak-rotate3-*`
- 回滚后 `nginx -t && systemctl reload nginx`，上游 `s6-svc -r /run/service/svc-nginx`。

## 6. 常见坑

1. `profiles.env` 的值带引号；直接 `cut` 取值会带上 `"`，导致 401。
2. `nginx -s reload` 不会重新执行 `init_by_lua`，必须重启 master。
3. Web 先切新 token、上游仍旧时，主链路会 401；`ai-fallback-proxy` 会自动回退 9router，业务不中断，但会掩盖不一致。
4. `forge-service` 是独立消费者，只改 nginx 会导致 `/web/forge/` 的模型调用 401。
5. 新 token 只存 600 文件，不入 Git、不进命令行参数、不写日志。