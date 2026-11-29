#!/usr/bin/env python3
"""Public smoke test for the published site (no secrets, no Chrome).

Checks the externally visible contract from GitHub Actions:
home, apps-all (74 cards), apps.json, apps-status.json, forge, ai-apps.
Usage: python3 tools/public_smoke.py [base_url]
"""
import json
import os
import ssl
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else
        os.environ.get("AIHOT_PUBLIC_BASE", "https://xn--888-vw3e05fxyzc07e.cn:9006")).rstrip("/")
CTX = ssl.create_default_context()


def get(path, timeout=25):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "aihot-public-smoke/1.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read()


def main():
    failures = []

    def check(name, cond, detail=""):
        print("[%s] %-28s %s" % ("PASS" if cond else "FAIL", name, detail))
        if not cond:
            failures.append(name)

    s, body = get("/web/")
    text = body.decode("utf-8", "replace")
    check("home 200", s == 200 and "AI 每日晨报" in text, "status=%s" % s)

    s, body = get("/web/data/apps.json")
    data = json.loads(body)
    n = int(data.get("total") or 0)
    check("apps.json 200", s == 200, "status=%s" % s)
    check("apps.json has apps", n >= 1 and len(data.get("apps", [])) == n, "total=%d" % n)
    check("apps categories >=5", len(data.get("categories", [])) >= 5,
          "cats=%d" % len(data.get("categories", [])))

    s, body = get("/web/apps-all.html")
    text = body.decode("utf-8", "replace")
    cards = text.count('class="card"')
    check("apps-all 200", s == 200, "status=%s" % s)
    check("apps-all cards == manifest", cards == n, "cards=%d total=%d" % (cards, n))

    s, body = get("/web/data/apps-status.json")
    st = json.loads(body)
    check("apps-status 200", s == 200, "status=%s" % s)
    check("apps-status entries == manifest", st.get("total") == n and len(st.get("apps", {})) == n,
          "total=%s" % st.get("total"))

    for path in ("/web/forge/", "/web/ai-apps.html"):
        s, _ = get(path)
        check(path + " 200", s == 200, "status=%s" % s)

    print("PUBLIC SMOKE %s" % ("PASSED" if not failures else "FAILED: " + ", ".join(failures)))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())