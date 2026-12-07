#!/usr/bin/env python3
"""Probe all 74 apps and write data/apps-status.json for the directory page.

Reuses portfolio_health's HTTP probe (127.0.0.1:9006 + Host header).
Run manually, from run_checks.sh, or via the aihot-apps-status systemd timer.
"""
import concurrent.futures as cf
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_health as ph  # noqa: E402

OUT = "/var/www/aihot-v2/data/apps-status.json"


def main() -> int:
    apps, _skipped = ph.discover_apps(ph.WEB_ROOT)
    results = {}

    def one(app):
        rec = ph.probe(app, "/web/%s/" % app, "app")
        return app, {
            "status": rec.get("status") or 0,
            "ok": bool(rec.get("ok")),
            "ms": rec.get("elapsed_ms"),
            "failures": rec.get("failures") or [],
        }

    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        for app, rec in ex.map(one, apps):
            results[app] = rec

    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(apps),
        "ok": sum(1 for r in results.values() if r["ok"]),
        "apps": results,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, OUT)
    print("[apps-status] total=%d ok=%d -> %s" % (payload["total"], payload["ok"], OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())