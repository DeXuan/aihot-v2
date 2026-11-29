"""修复 nginx 备份屏蔽（方案 B）。

方案 A（嵌套 location ~）实测失效：含 alias 的 location 内嵌套正则 location
会被忽略 —— 造 .bak-testguard 实测仍 200。

方案 B：在 ^~ 块内用 `if ($uri ~ ...) { return 404; }`。
`if + return` 是 nginx 官方认可的「安全 if」用法（不涉及 other modules）。
"""
import re
import shutil
import subprocess
import sys
import time

CONF = "/etc/nginx/conf.d/aihot-v2.conf"
OLD_A = """        # 备份/中间产物一律 404（^~ 会跳过 server 级正则屏蔽，必须就地拦）
        location ~ (\\.bak|\\.prev|\\.tmp|\\.swp|\\.orig|~)$ { return 404; }
"""
NEW_B = """        # 备份/中间产物一律 404（^~ 跳过 server 级正则屏蔽，必须就地拦）
        # ⚠ 不能用嵌套 location ~：含 alias 的 location 内嵌套正则会被 nginx 忽略
        #   （实测 .bak-testguard 仍返回 200）。改用 if+return（官方认可的安全 if）。
        if ($uri ~ "\\.(bak|prev|tmp|swp|orig)([-._]|$)") { return 404; }
"""

s = open(CONF, encoding="utf-8").read()
n_old = s.count(OLD_A)
print("发现方案 A 块: %d 个" % n_old)

if n_old == 0 and s.count(NEW_B) > 0:
    print("已是方案 B，skip（幂等）")
    sys.exit(0)

bak = "/root/aihot-v2.conf.bak-bakguardB-%s" % time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(CONF, bak)
print("备份: %s" % bak)

out = s.replace(OLD_A, NEW_B)
open(CONF, "w", encoding="utf-8").write(out)
print("替换 %d 处；体积 %d → %d B" % (n_old, len(s), len(out)))
print("方案 B 块数: %d" % out.count(NEW_B))

r = subprocess.run(["nginx", "-t"], capture_output=True, text=True)
msg = (r.stderr or r.stdout).strip()
print("\nnginx -t:", msg[-260:])
sys.exit(0 if r.returncode == 0 else 1)