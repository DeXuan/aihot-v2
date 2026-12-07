#!/usr/bin/env python3
"""【v24-pgwatch】PG 监听自愈检查：
根因：PostgreSQL 在 tailscale0 就绪前启动时，listen_addresses 里的
Tailscale IP 绑定失败 → 只剩 127.0.0.1（本机 ss 看得到）。
后果：凭 /etc/aihot/pg.env（host=<YOUR_TAILSCALE_IP_A>）连接的所有消费者
（rank_builder/build_v2/daily_check）全部连接拒绝 → rank.json 四榜为空。
方案：检查 <YOUR_TAILSCALE_IP_A>:5432 是否监听，未监听则 systemctl restart postgresql，
再验证；写结果日志。cron 部署：/etc/cron.d/aihot-pgwatch（每 10 分钟）。
"""
import socket
import subprocess
import sys
import time

HOST = "<YOUR_TAILSCALE_IP_A>"
PORT = 5432
LOG = "/var/log/aihot-pgwatch.log"


def listen_ok() -> bool:
    try:
        with socket.create_connection((HOST, PORT), timeout=4):
            return True
    except OSError:
        return False


def log(msg: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"[{stamp}] {msg}\n")


def main() -> int:
    if listen_ok():
        return 0
    log(f"PG {HOST}:{PORT} 未监听 → 重启 postgresql")
    subprocess.run(["systemctl", "restart", "postgresql"], check=False)
    for _ in range(12):  # 最多等 60s
        time.sleep(5)
        if listen_ok():
            log("重启后监听恢复 ✓")
            return 0
    log("重启后仍未监听 ✗ —— 需人工介入（tailscale0 状态 / postgresql.conf listen_addresses）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
