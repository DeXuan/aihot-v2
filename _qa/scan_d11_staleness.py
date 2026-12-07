#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
双11 专题时效性扫描（#489）
- 扫描 topic-d11.html 及其收录的全部 d11 文章
- 找出「今晚」「明天」「即将开抢」「倒计时」等相对时间表述
- 找出硬编码的绝对日期节点（已过期 / 未到期）
- 只读，仅输出报告
"""
import os
import re
import sys
from datetime import date

WEB = "/var/www/aihot-v2"
TODAY = date(2026, 11, 12)

REL_PATTERNS = [
    ("今晚", r"今晚"),
    ("明天", r"明天"),
    ("后天", r"后天"),
    ("本周", r"本周"),
    ("即将", r"即将(?:开抢|开卖|开始)"),
    ("倒计时", r"倒计时"),
    ("今天", r"(?<!昨)今天"),
    ("抢购中", r"正在(?:抢购|进行)"),
]

ABS_PATTERN = re.compile(r"(?:2026[年-])?(\d{1,2})\s*月\s*(\d{1,2})\s*日")


def clean_text(path):
    try:
        s = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""
    s = re.sub(r"<script[\s\S]*?</script>", " ", s)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s)


def main():
    # 从专题页里提取收录文章
    topic = os.path.join(WEB, "topic-d11.html")
    if not os.path.exists(topic):
        print("专题页不存在：%s" % topic)
        return 1
    ts = open(topic, encoding="utf-8", errors="ignore").read()
    hrefs = re.findall(r'href="(?:/web/)?(mp-[^"#?]+\.html)"', ts)
    seen = []
    for h in hrefs:
        if h not in seen:
            seen.append(h)
    print("专题页收录文章：%d 篇（去重）" % len(seen))
    print("今天：%s" % TODAY)
    print()

    total_rel = 0
    total_past = 0
    rows = []

    for name in seen:
        p = os.path.join(WEB, name)
        if not os.path.exists(p):
            rows.append((name, "MISSING", 0, 0, ""))
            continue
        txt = clean_text(p)
        rel_hits = []
        for label, pat in REL_PATTERNS:
            n = len(re.findall(pat, txt))
            if n:
                rel_hits.append("%s×%d" % (label, n))
        total_rel += sum(int(x.split("×")[1]) for x in rel_hits)

        past = []
        for m in ABS_PATTERN.finditer(txt):
            mo, d = int(m.group(1)), int(m.group(2))
            if mo not in (10, 11):
                continue
            try:
                dd = date(2026, mo, d)
            except ValueError:
                continue
            if dd < TODAY:
                past.append("%02d-%02d" % (mo, d))
        past_dates = sorted(set(past))
        total_past += len(past_dates)

        rows.append((name, "OK", len(rel_hits), len(past_dates), ",".join(rel_hits)))

    print("== 逐篇时效性 ==")
    print("%-52s %-8s %-10s %-12s %s" % ("文章", "状态", "相对时间词", "已过日期", "明细"))
    for name, st, nrel, npast, detail in rows:
        print("%-52s %-8s %-10d %-12d %s" % (name[:52], st, nrel, npast, detail[:40]))

    print()
    print("相对时间表述合计：%d 处（已失效，读者已错过）" % total_rel)
    print("已过期日期节点合计：%d 个" % total_past)
    return 0


if __name__ == "__main__":
    sys.exit(main())