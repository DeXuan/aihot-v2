#!/usr/bin/env python3
"""Public smoke test: contract + all 74 apps + AI status (no secrets, no Chrome).

Run from GitHub Actions or locally:
  python3 tools/public_smoke.py [base_url]
"""
import concurrent.futures as cf
import json
import os
import ssl
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else
        os.environ.get("AIHOT_PUBLIC_BASE", "https://xn--888-vw3e05fxyzc07e.cn:9006")).rstrip("/")
CTX = ssl.create_default_context()
FAILS = []


def get(path, timeout=25):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "aihot-public-smoke/1.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read()


def check(name, cond, detail=""):
    print("[%s] %-34s %s" % ("PASS" if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def probe_app(app):
    path = app["path"]
    try:
        s, body = get(path, timeout=20)
        text = body[:200_000].decode("utf-8", "replace")
        ok = s == 200 and "<title" in text.lower()
        return app["id"], ok, s
    except Exception as e:
        return app["id"], False, "%s: %s" % (type(e).__name__, e)


def main():
    s, body = get("/web/")
    check("home 200", s == 200 and "AI 每日晨报" in body.decode("utf-8", "replace"), "status=%s" % s)

    s, body = get("/web/data/apps.json")
    data = json.loads(body)
    apps = data.get("apps", [])
    n = int(data.get("total") or 0)
    check("apps.json 200", s == 200, "status=%s" % s)
    check("apps.json has apps", n >= 1 and len(apps) == n, "total=%d" % n)
    check("apps categories >=5", len(data.get("categories", [])) >= 5,
          "cats=%d" % len(data.get("categories", [])))

    s, body = get("/web/apps-all.html")
    cards = body.decode("utf-8", "replace").count('class="card"')
    check("apps-all 200", s == 200, "status=%s" % s)
    check("apps-all cards == manifest", cards == n, "cards=%d total=%d" % (cards, n))

    s, body = get("/web/data/apps-status.json")
    st = json.loads(body)
    check("apps-status 200", s == 200, "status=%s" % s)
    check("apps-status entries == manifest", st.get("total") == n and len(st.get("apps", {})) == n,
          "total=%s" % st.get("total"))

    s, body = get("/web/data/ai-status.json")
    ai = json.loads(body)
    check("ai-status 200", s == 200, "status=%s" % s)
    check("ai-status mode", ai.get("mode") in ("primary", "fallback"), "mode=%s" % ai.get("mode"))

    for path in ("/web/forge/", "/web/ai-apps.html"):
        s, _ = get(path)
        check(path + " 200", s == 200, "status=%s" % s)

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(probe_app, apps))
    bad = [(i, c) for i, ok, c in results if not ok]
    check("all %d app pages" % n, not bad, "bad=%s" % bad[:5])

    print("PUBLIC SMOKE %s" % ("PASSED" if not FAILS else "FAILED: " + ", ".join(FAILS)))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())