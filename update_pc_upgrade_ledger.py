#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""update_pc_upgrade_ledger.py — 把新版升级台账页发布到 DIY 专栏（可重复调用）

用法（PC 端 scp 新版 HTML 到服务器 /tmp 后）：
  python3 /opt/aihot-v2/update_pc_upgrade_ledger.py /tmp/pc-upgrade-ledger.html

流程：备份旧页 → 覆盖 → 注入主题外壳 → 重建 index（build_v2）→ 自检。
幂等可重入；卡片首次已挂（priority=3），重复挂载自动跳过。
"""
import os, shutil, subprocess, sys, time

SRC = sys.argv[1] if len(sys.argv) > 1 else ""
DST = "/var/www/aihot-v2/server-diy/pc-upgrade-ledger.html"
HOOK = "pc-upgrade-ledger"
RENDER = "/opt/aihot-v2/build_v2/render.py"

if not SRC or not os.path.isfile(SRC):
    sys.exit("用法: update_pc_upgrade_ledger.py <新版HTML路径>")

# 1. 备份旧页（保留最近 3 份）
if os.path.isfile(DST):
    # 备份写到服务目录外，避免每次发布在 /web/ 下留下 .bak（虽被 nginx 404 拦截）
    bak_dir = "/root/opt-backups/server-diy"
    os.makedirs(bak_dir, exist_ok=True)
    baks = sorted(f for f in os.listdir(bak_dir) if f.startswith("pc-upgrade-ledger.html.bak-"))
    while len(baks) >= 3:
        os.remove(os.path.join(bak_dir, baks[0]))
        baks.pop(0)
    shutil.copy2(DST, os.path.join(bak_dir, "pc-upgrade-ledger.html.bak-" + time.strftime("%Y%m%d-%H%M%S")))

# 2. 覆盖
shutil.copy2(SRC, DST)
print("copied:", SRC, "->", DST, os.path.getsize(DST), "bytes")

# 3. 主题外壳注入（幂等）
subprocess.run([sys.executable, "/opt/aihot-v2/patch_subpages_theme.py", "/var/www/aihot-v2"],
               check=False)

# 4. 卡片兜底检查（正常应已挂载；缺失则提醒人工处理）
s = open(RENDER, encoding="utf-8").read()
if HOOK not in s:
    print("WARN: DIY_ARTICLES 里没有卡片锚点，请人工检查 render.py")

# 5. 重建（读 pg.env 供 build_v2 的 PG ingest 用）
env = dict(os.environ)
env.update({"AIHOT_UPSTREAM_DIR": "/var/www/aihot-daily",
            "AIHOT_V2_OUT_DIR": "/var/www/aihot-v2"})
try:
    with open("/etc/aihot/pg.env") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"')
except FileNotFoundError:
    pass
r = subprocess.run([sys.executable, "/opt/aihot-v2/build_v2.py"], env=env,
                   capture_output=True, text=True)
print("build_v2 exit:", r.returncode)
if r.returncode != 0:
    print(r.stdout[-800:], r.stderr[-800:])

# 6. 自检
import urllib.request, ssl
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
try:
    html = urllib.request.urlopen(
        "https://127.0.0.1:9006/web/server-diy/pc-upgrade-ledger.html",
        context=ctx, timeout=15).read().decode("utf-8", "ignore")
    ok_topbar = "data-v2-topbar" in html
    ok_title = "升级台账" in html
    print("selfcheck: topbar=%s title=%s size=%d" % (ok_topbar, ok_title, len(html)))
    print("DONE" if (ok_topbar and ok_title and r.returncode == 0) else "CHECK-FAILED")
except Exception as e:
    print("selfcheck error:", e)
