#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 3 个新聚合壳 + 11 个子应用补 nginx location（共 14 条）。

背景（2026-11-11）：
  11 个自研审计应用此前无独立 location，走 `location /web/ { alias ...; }` 兜底 ——
  该 location 不设 CSP，所以内嵌不报错，但**六条安全头全缺**，与站点规范不一致。
  新建 3 个壳把它们收编后，必须给壳和子应用都补上独立 location。

铁律（照抄既有 location 写法）：
  ① 必须用前缀 location `^~`。正则 location 里 `alias` + `try_files $uri` 会把整条 URI
     拼到 alias 后面 → 404。
  ② `add_header` 一旦在 location 内出现，就**不再继承 server 级那组**，
     故六条头必须逐条重写（漏一条就真的少一条）。
  ③ `frame-ancestors 'self'` 是把子应用从 server 级 `'none'` 放宽的关键，
     缺它 iframe 会被拦（表现为 HTTP 200、头全对、DOM 完整但页面一片空白）。

幂等：已存在同名 location 则跳过，可重复执行。
"""
import re
import shutil
import subprocess
import sys
import time

CONF = "/etc/nginx/conf.d/aihot-v2.conf"

CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; "
       "style-src 'self' 'unsafe-inline'; img-src 'self' data: https: blob:; "
       "connect-src 'self' https: http:; worker-src 'self' blob; font-src 'self' data:; "
       "frame-ancestors 'self'")

# (路径, 用途注释)
TARGETS = [
    # ---- 3 个新壳 ----
    ("inquiry",   "聚合外壳：假设检验场（PROBE/TRIAL/HERESY 三合一）"),
    ("audit",     "聚合外壳：人生审计台（FRICTION/DRIFT/PACTS/HALO 四合一）"),
    ("chronicle", "聚合外壳：叙事编年（SAGA/FOSSIL/IDIOM/PROXY 四合一）"),
    # ---- 11 个子应用 ----
    ("probe",    "子 app：被假设检验场壳同源 iframe 承载"),
    ("trial",    "子 app：被假设检验场壳同源 iframe 承载"),
    ("heresy",   "子 app：被假设检验场壳同源 iframe 承载"),
    ("friction", "子 app：被人生审计台壳同源 iframe 承载"),
    ("drift",    "子 app：被人生审计台壳同源 iframe 承载"),
    ("pacts",    "子 app：被人生审计台壳同源 iframe 承载"),
    ("halo",     "子 app：被人生审计台壳同源 iframe 承载"),
    ("saga",     "子 app：被叙事编年壳同源 iframe 承载"),
    ("fossil",   "子 app：被叙事编年壳同源 iframe 承载"),
    ("idiom",    "子 app：被叙事编年壳同源 iframe 承载"),
    ("proxy",    "子 app：被叙事编年壳同源 iframe 承载"),
]


def block(name, note):
    return (
        "    # /web/%s/ —— %s\n"
        "    # 用前缀 location（正则 location 里 alias + try_files $uri 会把整条 URI 拼上去 → 404）；\n"
        "    # add_header 一旦在 location 内出现就不再继承 server 级那组，故六条头必须逐条重写。\n"
        "    location ^~ /web/%s/ {\n"
        "        alias /var/www/aihot-v2/%s/;\n"
        "        index index.html;\n"
        "        try_files $uri $uri/ =404;\n"
        '        add_header Cache-Control "no-cache" always;\n'
        '        add_header X-Content-Type-Options "nosniff" always;\n'
        '        add_header Referrer-Policy "strict-origin-when-cross-origin" always;\n'
        '        add_header X-Frame-Options "SAMEORIGIN" always;\n'
        '        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;\n'
        '        add_header Content-Security-Policy "%s" always;\n'
        "    }\n"
    ) % (name, note, name, name, CSP)


def main():
    src = open(CONF, encoding="utf-8").read()

    # 幂等：已存在 `location ^~ /web/<name>/` 则跳过
    missing = []
    for name, note in TARGETS:
        if re.search(r"location\s+\^~\s+/web/%s/\s*\{" % re.escape(name), src):
            print("skip（已存在）: /web/%s/" % name)
        else:
            missing.append((name, note))

    if not missing:
        print("全部 14 条 location 均已存在，无需改动")
        return 0

    # 插到 `/web/ledger/` 那条 location 之前（与既有聚合壳分组相邻，便于日后维护）
    anchor = "    location ^~ /web/ledger/ {"
    if anchor not in src:
        print("ERROR: 找不到插入锚点 %r" % anchor, file=sys.stderr)
        return 1

    payload = "\n".join(block(n, t) for n, t in missing)
    header = ("    # ===== 2026-11-11 孤岛修复：3 个聚合壳收编 11 个无入口子应用 =====\n"
              "    # 此前这 11 个页面走 /web/ 兜底 alias，六条安全头全缺；\n"
              "    # 建壳后必须给壳与子应用都补独立 location，否则 iframe 内容空白/安全头缺失。\n")
    new = src.replace(anchor, header + payload + "\n" + anchor, 1)

    backup = "/root/aihot-v2.conf.bak-py-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(CONF, backup)
    open(CONF, "w", encoding="utf-8").write(new)
    print("已插入 %d 条 location，备份：%s" % (len(missing), backup))
    print("  新增：%s" % ", ".join(n for n, _ in missing))

    r = subprocess.run(["nginx", "-t"], capture_output=True, text=True)
    print("nginx -t:", (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout) else "")
    return 0 if r.returncode == 0 else 2


if __name__ == "__main__":
    sys.exit(main())