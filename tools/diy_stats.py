#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 晨报 DIY 专栏 · 隐私友好使用统计
数据源：nginx visitor 日志（管道分隔：ip|iso|request|status|bytes|referer|rt|ua）
原则：无 Cookie、无前端埋点、不落盘原始 IP（仅内存去重计数）、不引外部服务。
用法：
  diy_stats.py                 # 统计今天
  diy_stats.py --yesterday     # 统计昨天（cron 用）
  diy_stats.py --day=2026-11-21
"""
import sys, os, json, gzip, re
from collections import Counter
from datetime import datetime, timedelta

LOG_CANDIDATES = ['/var/log/nginx/aihot-v2.log']
OUT_DIR = '/opt/aihot-v2/stats'
APPS = [('neuroverse', '神经星云'), ('emergence', '涌现馆')]
UA_BOT = re.compile(r'bot|spider|crawl|slurp|bingpreview|facebookexternalhit|headless', re.I)


def open_log(path):
    if path.endswith('.gz'):
        return gzip.open(path, 'rt', errors='replace')
    return open(path, 'r', errors='replace')


def classify_ua(ua):
    u = (ua or '').lower()
    if 'micromessenger' in u:
        return 'WeChat'
    if UA_BOT.search(u):
        return 'Bot'
    if 'iphone' in u or 'ipad' in u:
        return 'iOS'
    if 'android' in u:
        return 'Android'
    if 'windows' in u or 'macintosh' in u or 'x11' in u:
        return 'Desktop'
    return 'Other'


def parse_line(line):
    p = line.rstrip('\n').split('|')
    if len(p) < 8:
        return None
    m = re.match(r'^(\S+)\s+(\S+)', p[2] or '')
    if not m:
        return None
    rt_raw = p[6].strip()
    try:
        rt = float(rt_raw)
    except Exception:
        rt = None
    path = m.group(2)
    # 去掉查询串，便于文件类型判定（如 /web/x/index.html?v=1）
    path_clean = path.split('?', 1)[0]
    return dict(ip=p[0], ts=p[1], method=m.group(1), path=path,
                status=p[3], referer=p[5], rt=rt, ua='|'.join(p[7:]),
                path_clean=path_clean)


def target_day(argv):
    if '--yesterday' in argv:
        return (datetime.now() - timedelta(days=1)).date()
    for a in argv:
        if a.startswith('--day='):
            return datetime.strptime(a.split('=', 1)[1], '%Y-%m-%d').date()
    return datetime.now().date()


def main():
    day = target_day(sys.argv[1:])
    day_str = day.isoformat()
    data = {name: dict(pv=0, ua=Counter(), refs=Counter(), ips=set(),
                       hours=[0] * 24, rts=[], files=Counter()) for name, _ in APPS}

    for path in LOG_CANDIDATES + [p + '.1' for p in LOG_CANDIDATES]:
        if not os.path.exists(path):
            continue
        try:
            with open_log(path) as f:
                for line in f:
                    if day_str not in line:
                        continue
                    r = parse_line(line)
                    if not r or r['method'] != 'GET':
                        continue
                    for name, _ in APPS:
                        prefix = '/web/%s/' % name
                        if not r['path'].startswith(prefix):
                            continue
                        if r['status'] not in ('200', '304'):
                            continue
                        d = data[name]
                        d['pv'] += 1
                        d['files'][r['path_clean'][len(prefix):] or 'index.html'] += 1
                        d['ua'][classify_ua(r['ua'])] += 1
                        d['ips'].add(r['ip'])
                        is_html = (r['path_clean'] == prefix or r['path_clean'].endswith('index.html'))
                        if is_html and r['rt'] is not None:
                            d['rts'].append(r['rt'])
                            ref = r['referer'] or '-'
                            if ref != '-':
                                host = re.sub(r'^https?://([^/]+).*', r'\1', ref)
                                d['refs'][host] += 1
                        try:
                            hour = int(r['ts'][11:13])
                            if 0 <= hour < 24:
                                d['hours'][hour] += 1
                        except Exception:
                            pass
                        break
        except Exception as e:
            print('WARN 读取失败 %s: %s' % (path, e), file=sys.stderr)

    report = dict(day=day_str, generated=datetime.now().isoformat(timespec='seconds'), apps={})
    lines = ['═══ DIY 专栏使用统计 · %s ═══' % day_str]
    for name, label in APPS:
        d = data[name]
        html_pv = d['files'].get('index.html', 0) + d['files'].get('', 0)
        avg_rt = (sum(d['rts']) / len(d['rts']) * 1000) if d['rts'] else None
        item = dict(pv=d['pv'], html_pv=html_pv, uv=len(d['ips']),
                    ua=dict(d['ua']), refs=d['refs'].most_common(5),
                    avg_load_ms=round(avg_rt, 1) if avg_rt is not None else None,
                    hours=d['hours'], files=d['files'].most_common(6))
        report['apps'][name] = item
        lines.append('')
        lines.append('【%s】%s' % (label, name))
        lines.append('  请求 PV: %d   HTML 打开: %d   独立访客 UV: %d' % (d['pv'], html_pv, len(d['ips'])))
        if avg_rt is not None:
            lines.append('  平均首屏耗时: %.0f ms' % avg_rt)
        if d['ua']:
            lines.append('  设备分布: ' + ' · '.join('%s %d' % kv for kv in d['ua'].most_common()))
        if d['refs']:
            lines.append('  来源 Top: ' + ' · '.join('%s ×%d' % kv for kv in d['refs'].most_common(5)))
        peak = max(range(24), key=lambda h: d['hours'][h])
        lines.append('  峰值时段: %02d:00（%d 次）' % (peak, d['hours'][peak]))

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, day_str + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    lines.append('')
    lines.append('已写入: ' + out)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
