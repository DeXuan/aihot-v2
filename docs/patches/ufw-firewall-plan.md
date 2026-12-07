# 决策项 P3：ufw 启用方案（需用户逐项确认后由主线执行）

## 背景
ufw inactive，11 个 nginx 端口 + sshd 22 全部 0.0.0.0 公网可达。PG/socat/3080 已绑 Tailscale IP，不受影响。

## 建议规则（确认后执行）
ufw default deny incoming
ufw allow 22/tcp        # 或改为仅 Tailscale：ufw allow in on tailscale0 to any port 22
ufw allow 80,443/tcp    # 主站
ufw allow 9001,9002,9003,9004,9006,9007,8686,9999,20128/tcp  # 各活跃站点（逐个确认：photovault/study/jijin/aihot-daily/aihot-v2/kaoshibao/JH/9router）
ufw enable

## 决策点
1. 22 端口是否限 Tailscale 接口（腾讯云控制台 webshell 可作备份通道）
2. 9007（kaoshibao→127.0.0.1:5678 n8n 类）是否需要公网
3. 20128（9router）是否需要公网
4. enable 前务必确认 allow 22 在列表内，防止锁死
