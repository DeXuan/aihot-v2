"""把 token-dash-decode.js 插到 token-dashboard.html 的
`<script src="/web/data/token-data.js"></script>` 之后、主渲染脚本之前。
幂等：已含 __TDDEC 标记则 skip。
"""
import re
import shutil
import time

HTML = "/var/www/aihot-v2/token-dashboard.html"
DEC = open("/opt/aihot-v2/_metro3d/_shells/token-dash-decode.js", encoding="utf-8").read()

s = open(HTML, encoding="utf-8").read()
if "__TDDEC" in s:
    print("已存在解码器，skip（幂等）")
    raise SystemExit(0)

bak = "/root/token-dashboard.html.bak-decode-%s" % time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(HTML, bak)
print("备份:", bak)

# 找数据脚本标签
m = re.search(r'<script\s+src="/web/data/token-data\.js"\s*>\s*</script>', s)
if not m:
    print("❌ 未找到 token-data.js 标签")
    raise SystemExit(1)

tag_end = m.end()
inline = "<script>/*__TDDEC*/" + DEC + "</script>"
out = s[:tag_end] + "\n" + inline + s[tag_end:]

open(HTML, "w", encoding="utf-8").write(out)
print("插入位置: 偏移 %d（token-data.js 标签之后）" % tag_end)
print("原体积: %d B → 新体积: %d B（+%d）" % (len(s), len(out), len(out) - len(s)))

# 结构校验：确认解码器在数据脚本之后、主渲染脚本之前
i_data = out.index('src="/web/data/token-data.js"')
i_dec = out.index("/*__TDDEC*/")
i_main = out.index("const $=s=>document.querySelector(s);")
print("顺序: 数据(%d) < 解码器(%d) < 主脚本(%d) : %s"
      % (i_data, i_dec, i_main,
         "✅" if i_data < i_dec < i_main else "❌"))