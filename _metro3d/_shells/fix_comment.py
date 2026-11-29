"""修正页面注释：原写「体积 3.1MB -> 约 200KB」是未达成的目标预估，
实测无损压缩下界在 1.3MB 量级 → 改为如实描述。幂等。
"""
import time

F = "/opt/aihot-v2/web/token-dashboard.html"
s = open(F, encoding="utf-8").read()

OLD = "体积 3.1MB -> 约 200KB -->"
NEW = ("体积 3.1MB -> 1.5MB（列式+delta+varint+base64 无损压缩，"
       "解码见上方 __TDDEC）；200KB 量级需有损按天聚合，本轮不做 -->")

if NEW in s:
    print("注释已是新文案，skip（幂等）")
    raise SystemExit(0)
if OLD not in s:
    print("❌ 未找到旧注释")
    raise SystemExit(1)

open("/root/web-token-dashboard.html.bak-cmt-%s" % time.strftime("%Y%m%d-%H%M%S"),
     "w", encoding="utf-8").write(s)
out = s.replace(OLD, NEW, 1)
open(F, "w", encoding="utf-8").write(out)
print("注释已更正: %d → %d B" % (len(s), len(out)))
i = out.index("体积 3.1MB")
print("新注释:", out[i:i + 140])