#!/usr/bin/env python3
"""Read-only internal link checker for the aihot-v2 portal."""
import concurrent.futures as cf
import http.client
import json
import re
import ssl
import sys
import urllib.parse

AUTH_GATED = {"/web/life-sim/", "/web/token-dashboard.html"}
HOST = "xn--888-vw3e05fxyzc07e.cn"
PORT = 9006
HTML = "/var/www/aihot-v2/index.html"
CTX = ssl._create_unverified_context()


def check(path):
    try:
        conn = http.client.HTTPSConnection("127.0.0.1", PORT, timeout=6, context=CTX)
        conn.request("GET", urllib.parse.quote(path, safe="/%"), headers={"Host": HOST, "User-Agent": "linkcheck"})
        r = conn.getresponse()
        body = r.read(2048)
        conn.close()
        return path, r.status, len(body), r.getheader("location") or ""
    except Exception as e:  # noqa: BLE001
        return path, 0, 0, f"{type(e).__name__}: {e}"


def main():
    html = open(HTML, encoding="utf-8", errors="replace").read()
    raw = re.findall(r'href="(/web/[^"#?]*)"', html)
    paths = sorted({p for p in raw if not p.startswith("/web/_")})
    print(f"{len(raw)} hrefs, {len(paths)} unique internal paths")

    results = []
    with cf.ThreadPoolExecutor(max_workers=24) as ex:
        for res in ex.map(check, paths):
            results.append(res)

    bad = [r for r in results if r[1] not in (200, 301, 302, 304, 307, 308)
           and not (r[1] == 401 and r[0] in AUTH_GATED)]
    auth = [r for r in results if r[1] == 401 and r[0] in AUTH_GATED]
    redirects = [r for r in results if r[1] in (301, 302, 307, 308)]
    print(f"OK={len(results)-len(bad)-len(redirects)-len(auth)} redirect={len(redirects)} AUTH={len(auth)} BAD={len(bad)}")
    print("AUTH gated:", [r[0] for r in auth])
    print("\n=== redirects ===")
    for p, s, n, loc in redirects[:20]:
        print(s, p, "->", loc)
    print("\n=== broken ===")
    for p, s, n, loc in sorted(bad, key=lambda x: x[0])[:60]:
        print(s, p, loc[:80])
    json.dump(results, open("/tmp/linkcheck.json", "w"), ensure_ascii=False)
    print(f"\nJSON -> /tmp/linkcheck.json")


if __name__ == "__main__":
    main()