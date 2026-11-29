#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
notify_qa_result.py — QA 结果告警
触发场景：aihot-v2-qa-audit.service 在 ExecStartPost 调用本脚本

判定：读 qa_full_audit_report.json，全绿静默，有 FAIL 则通过 webhook 告警

Webhook 配置（任选其一，环境变量优先）：
- WECOM_WEBHOOK    企业微信群机器人：https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...
- DING_WEBHOOK     钉钉群机器人：https://oapi.dingtalk.com/robot/send?access_token=...
- TELEGRAM_BOT + TELEGRAM_CHAT_ID  Telegram：https://api.telegram.org/bot<bot>/sendMessage

都不配置时：只写日志，不发外部消息（保证脚本可安全运行）

用法：
  /opt/aihot-v2/_qa/notify_qa_result.py                     # 用当前目录 JSON
  NOTIFY_JSON=/path/to/qa_full_audit_report.json python3 ... # 指定 JSON
"""
import json, os, sys, ssl, urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get('NOTIFY_JSON', os.path.join(HERE, 'qa_full_audit_report.json'))
LOG = '/var/log/aihot-v2-qa-notify.log'


def log(msg):
    line = f'[{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}] {msg}'
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass
    print(line)


def load_report():
    if not os.path.exists(REPORT):
        log(f'NOT_FOUND {REPORT}')
        return None
    with open(REPORT, 'r', encoding='utf-8') as f:
        return json.load(f)


def fmt_summary(d):
    lines = [
        f'**aihot-v2 QA 审计失败**',
        f'时间：{d["ts"]}',
        f'站点：{d.get("origin","")}',
        f'通过率：**{d["pass"]}/{d["total"]}** ({d["fail"]} FAIL)',
        '',
    ]
    for i in d.get('issues', [])[:10]:
        lines.append(f'- [{i["id"]}] {i["title"]}')
        if i.get('detail'):
            lines.append(f'  {i["detail"][:160]}')
    return '\n'.join(lines)


def send_wecom(msg):
    url = os.environ.get('WECOM_WEBHOOK')
    if not url:
        return False
    payload = json.dumps({'msgtype': 'markdown', 'markdown': {'content': msg}}).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
        body = r.read().decode('utf-8', errors='replace')
        log(f'wecom {r.status}: {body[:200]}')
        return 'ok' in body.lower() or r.status == 200


def send_ding(msg):
    url = os.environ.get('DING_WEBHOOK')
    if not url:
        return False
    # 钉钉 markdown 的 title 字段必带
    payload = json.dumps({'msgtype': 'markdown',
                          'markdown': {'title': 'aihot-v2 QA 审计失败', 'text': msg}}).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
        body = r.read().decode('utf-8', errors='replace')
        log(f'ding {r.status}: {body[:200]}')
        return r.status == 200


def send_telegram(msg):
    bot = os.environ.get('TELEGRAM_BOT')
    chat = os.environ.get('TELEGRAM_CHAT_ID')
    if not (bot and chat):
        return False
    url = f'https://api.telegram.org/bot{bot}/sendMessage'
    payload = json.dumps({'chat_id': chat, 'text': msg, 'parse_mode': 'Markdown'}).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
        body = r.read().decode('utf-8', errors='replace')
        log(f'tg {r.status}: {body[:200]}')
        return r.status == 200


def main():
    d = load_report()
    if not d:
        # 找不到 JSON：视为严重
        log(f'FATAL: 找不到 QA 报告 {REPORT}')
        sys.exit(0)  # 让 service 不失败（QA 脚本本身才是权威判据）

    fail = d.get('fail', 0)
    total = d.get('total', 0)
    passed = d.get('pass', 0)
    log(f'报告读取：{total} 判据 / {passed} 通过 / {fail} 失败')

    if fail == 0:
        log('全绿，不告警')
        sys.exit(0)

    msg = fmt_summary(d)
    sent = []
    for fn, tag in [(send_wecom, 'wecom'), (send_ding, 'ding'), (send_telegram, 'telegram')]:
        try:
            if fn(msg):
                sent.append(tag)
        except Exception as e:
            log(f'{tag} send error: {e}')

    log(f'已发送告警: {sent or "NO_CHANNEL"}')
    sys.exit(0)


if __name__ == '__main__':
    main()
