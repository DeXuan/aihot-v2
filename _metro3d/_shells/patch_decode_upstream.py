"""把解码器插进上游真源 web/token-dashboard.html，使 sync_subpages() 同步下来
的就是带解码器的版本 —— 这是唯一的持久化路径（页级 patch 会被每 3 小时构建覆盖）。
"""
import re
import shutil
import time

SRC = "/opt/aihot-v2/web/token-dashboard.html"
DEC = open("/opt/aihot-v2/_metro3d/_shells/token-dash-decode.js", encoding="utf-8").read()

s = open(SRC, encoding="utf-8").read()
if "__TDDEC" in s:
    print("真源已含解码器，skip（幂等）")
    raise SystemExit(0)

bak = "/root/web-token-dashboard.html.bak-%s" % time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
print("备份真源:", bak)

m = re.search(r'<script\s+src="/web/data/token-data\.js"\s*>\s*</script>', s)
if not m:
    print("❌ 未找到 token-data.js 标签")
    raise SystemExit(1)

out = s[:m.end()] + "\n<script>/*__TDDEC*/" + DEC + "</script>" + s[m.end():]
open(SRC, "w", encoding="utf-8").write(out)

i_data = out.index('src="/web/data/token-data.js"')
i_dec = out.index("/*__TDDEC*/")
i_main = out.index("const $=s=>document.querySelector(s);")
print("真源体积: %d → %d B" % (len(s), len(out)))
print("顺序: 数据 < 解码器 < 主脚本 : %s" % ("✅" if i_data < i_dec < i_main else "❌"))