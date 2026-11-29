"""修复 nginx 备份文件屏蔽漏洞：`location ^~ /web/xxx/` 的 ^~ 语义是
「前缀命中后跳过正则 location」，导致这些块内的 .bak/.prev 等备份文件
绕过 server 级的 `location ~ (\\.bak|...)` 屏蔽规则 → 公网可下载。

修法：在每个 ^~ 块内嵌套一条正则 location 拦截备份文件。

⚠ 嵌套 location 内不能有 add_header（会覆盖外层），只 return 404，安全。
"""
import re
import shutil
import subprocess
import sys
import time

CONF = "/etc/nginx/conf.d/aihot-v2.conf"
GUARD = """        # 备份/中间产物一律 404（^~ 会跳过 server 级正则屏蔽，必须就地拦）
        location ~ (\\.bak|\\.prev|\\.tmp|\\.swp|\\.orig|~)$ { return 404; }
"""

s = open(CONF, encoding="utf-8").read()

# 找所有 ^~ /web/ 块
pat = re.compile(r"(    location \^~ /web/[^\s{]+/\s*\{\n)(.*?)(\n    \})", re.S)
blocks = list(pat.finditer(s))
print("发现 ^~ 块: %d 个" % len(blocks))

need = [b for b in blocks if "location ~ (\\.bak" not in b.group(2)]
print("需要补护栏: %d 个" % len(need))

if not need:
    print("已全部有护栏，skip（幂等）")
    sys.exit(0)

if "--dry" in sys.argv:
    print("\n=== dry-run 显示前 2 个块将插入位置 ===")
    for b in need[:2]:
        print(b.group(1).rstrip())
        print("   <将插入护栏>")
        print(b.group(2).split("\n")[0])
    sys.exit(0)

bak = "/root/aihot-v2.conf.bak-bakguard-%s" % time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(CONF, bak)
print("备份: %s" % bak)


def add_guard(m):
    head, body, tail = m.group(1), m.group(2), m.group(3)
    if "location ~ (\\.bak" in body:
        return m.group(0)
    # forge 是 proxy_pass 反代块，不是静态 alias，不插（无备份文件可言，
    # 且嵌套 location 会抢走 /api/ 转发）
    if "proxy_pass" in body:
        return m.group(0)
    return head + GUARD + body + tail


out = pat.sub(add_guard, s)
open(CONF, "w", encoding="utf-8").write(out)

# 幂等复查
remain = [b for b in pat.finditer(out) if "location ~ (\\.bak" not in b.group(2)]
print("写入完成，仍缺护栏: %d 个" % len(remain))
print("体积: %d → %d B" % (len(s), len(out)))

r = subprocess.run(["nginx", "-t"], capture_output=True, text=True)
print("\nnginx -t:", (r.stderr or r.stdout).strip()[-200:])
sys.exit(0 if r.returncode == 0 else 1)