import re
BASE = "/var/www/aihot-v2"
h = open(f"{BASE}/index.html", encoding="utf-8").read()
for target in ["guoqing-final-20260921.html",
               "mp-20261013-ai-property-fee-audit.html",
               "guoqing-final-20260923.html"]:
    print(f"=== {target} ===")
    for m in re.finditer(r'href="([^"]*)"', h):
        u = m.group(1)
        if target.replace(".html","") in u:
            print(f"  {u}")
    print(f"  count in html: {h.count(target)}")
