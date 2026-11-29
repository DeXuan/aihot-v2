#!/usr/bin/env python3
"""Tiny AI endpoint smoke test (2 minimal requests). Run when AI_SMOKE=1.

Verifies /ai/v1/chat/completions and /forge-ai/v1/chat/completions through nginx.
Accepts either primary or fallback (X-AI-Fallback header is reported).
"""
import http.client
import json
import ssl
import sys

HOST = "xn--888-vw3e05fxyzc07e.cn"
PORT = 9006
CTX = ssl._create_unverified_context()


def call(path):
    body = json.dumps({
        "model": "deepseek-v4-pro",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 5,
    }).encode()
    c = http.client.HTTPSConnection("127.0.0.1", PORT, timeout=45, context=CTX)
    try:
        c.request("POST", path, body=body, headers={
            "Host": HOST, "Content-Type": "application/json", "Accept": "application/json",
        })
        r = c.getresponse()
        raw = r.read(4000)
        fb = r.getheader("x-ai-fallback") or "0"
        try:
            data = json.loads(raw)
        except Exception:
            data = {}
        ok = r.status == 200 and bool(data.get("choices"))
        model = data.get("model") or "-"
        print("[ai-smoke] %-38s status=%s fallback=%s model=%s %s" %
              (path, r.status, fb, model, "OK" if ok else "FAIL"))
        return ok
    except Exception as e:
        print("[ai-smoke] %-38s ERR %s: %s" % (path, type(e).__name__, e))
        return False
    finally:
        c.close()


def main():
    ok = call("/ai/v1/chat/completions") and call("/forge-ai/v1/chat/completions")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())