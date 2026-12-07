#!/usr/bin/env python3
"""Write data/ai-status.json from the local ai-fallback-proxy /health endpoint."""
import json
import os
import ssl
import time
import urllib.request

OUT = "/var/www/aihot-v2/data/ai-status.json"
HEALTH = "http://127.0.0.1:3068/health"


def main():
    primary_reachable = False
    detail = ""
    try:
        with urllib.request.urlopen(HEALTH, timeout=6) as r:
            data = json.loads(r.read())
        primary_reachable = bool(data.get("primary_reachable"))
        detail = data.get("model") or ""
    except Exception as e:
        detail = "%s: %s" % (type(e).__name__, e)
    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "primary_reachable": primary_reachable,
        "mode": "primary" if primary_reachable else "fallback",
        "fallback_model": detail,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, OUT)
    print("[ai-status]", payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())