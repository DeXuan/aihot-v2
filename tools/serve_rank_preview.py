#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""serve_rank_preview.py — 起本地静态服务，供浏览器测试用

为什么需要它
------------
预览页里的 CSS/JS 引用是 `/web/aihot-v2.css` 这类**绝对路径**
（与线上一致）。`file://` 协议下这些请求会失败 → 页面裸奔 →
排版断言全部失真。所以必须用 http:// 让路径解析正常。

用法：
    python tools/serve_rank_preview.py --port 8931
    # 然后
    #   node tests/rank_audit.js --url http://127.0.0.1:8931/web/index.html
    #   node tests/test_themes.js http://127.0.0.1:8931/web/index.html

路由：
    /            → _rank_preview.html
    /web/*       → web/* 下的真实文件（aihot-v2.css / rank.js / …）
    其余 → 404

⚠️ 只绑 127.0.0.1（绝不 0.0.0.0）：这是开发调试服务，
   绑全网卡等于把未构建的产物暴露到局域网。
"""
import argparse
import http.server
import os
import socketserver
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
PREVIEW = os.path.join(ROOT, "_rank_preview.html")


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/web", "/web/", "/web/index.html"):
            return self._send_file(PREVIEW, "text/html; charset=utf-8")
        if path.startswith("/web/"):
            rel = path[len("/web/"):]
            # 防目录穿越
            target = os.path.normpath(os.path.join(WEB, rel))
            if not target.startswith(WEB):
                return self.send_error(403)
            if os.path.isfile(target):
                ext = os.path.splitext(target)[1]
                mime = {".css": "text/css", ".js": "application/javascript",
                        ".json": "application/json"}.get(ext, "text/plain")
                return self._send_file(target, mime + "; charset=utf-8")
        self.send_error(404)

    def _send_file(self, p, mime):
        try:
            with open(p, "rb") as f:
                data = f.read()
        except OSError:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")   # 测试期间禁用缓存
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8931)
    args = ap.parse_args()
    if not os.path.isfile(PREVIEW):
        print("ERROR: 先跑 python tools/make_rank_preview.py 生成预览页")
        return 2
    with Server(("127.0.0.1", args.port), Handler) as httpd:
        print("serving http://127.0.0.1:%d/web/index.html  (Ctrl+C 停)" % args.port)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nbye")
    return 0


if __name__ == "__main__":
    sys.exit(main())