#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sre_alerts — SRE 观测告警（并行会话路线图 #10 / #3 软额度）
四项检查，边缘触发（状态变化才写告警），统一进 /var/log/ops-alert.log：
  1. TLS 证书剩余有效期 <30 天 → ALERT
  2. 根磁盘使用率 >90% → ALERT（>95% CRITICAL）
  3. 构建/QA 上次退出非 0 → ALERT
  4. /ai/v1/ 每日额度软记账：当日总请求 >1000 或单 IP >300 → ALERT
用法：python3 sre_alerts.py [--once]   （cron */15 调用）
状态文件：/var/run/sre-alerts.state（边缘触发去重）
"""
import json, os, ssl, subprocess, sys, datetime

ALERT_LOG = "/var/log/ops-alert.log"
STATE = "/var/run/sre-alerts.state"
GUARD_LOG = "/var/log/nginx/forge-ai-guard.log"
DOMAIN = "xn--888-vw3e05fxyzc07e.cn"
DISK_WARN, DISK_CRIT = 90, 95
CERT_DAYS = 30
QUOTA_TOTAL, QUOTA_IP = 1000, 300

def alert(tag, msg):
    line = "[%s] SRE/%s: %s" % (datetime.datetime.now().strftime("%F %T"), tag, msg)
    try:
        with open(ALERT_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line)

def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}

def save_state(d):
    try:
        json.dump(d, open(STATE, "w", encoding="utf-8"))
    except OSError:
        pass

def edge(state, key, bad, tag, msg):
    """边缘触发：bad 从 False→True 才告警；恢复写 RECOVER。"""
    prev = state.get(key, False)
    if bad and not prev:
        alert(tag, msg)
    elif not bad and prev:
        alert(tag, "RECOVER: " + key)
    state[key] = bad

def check_cert(state):
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
        with ssl.create_connection((DOMAIN, 9006), timeout=10) as sock:
            with ctx.wrap_socket(sock) as s:
                der = s.getpeercert(True)
        # 用 openssl 解析有效期（避免引入 cryptography 依赖）
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".der") as t:
            t.write(der); tmp = t.name
        out = subprocess.run(["openssl", "x509", "-in", tmp, "-inform", "DER", "-noout", "-enddate"],
                             capture_output=True, text=True).stdout
        os.unlink(tmp)
        end = out.strip().split("=", 1)[1]
        exp = datetime.datetime.strptime(end, "%b %d %H:%M:%S %Y %Z")
        days = (exp - datetime.datetime.utcnow().replace(tzinfo=None)).days
        edge(state, "cert", days < CERT_DAYS, "CERT", "证书剩余 %d 天（<%d）" % (days, CERT_DAYS))
        return days
    except Exception as e:
        print("CERT check error:", e)
        return None

def check_disk(state):
    st = os.statvfs("/")
    used_pct = round((1 - st.f_bavail / st.f_blocks) * 100)
    edge(state, "disk", used_pct >= DISK_WARN, "DISK",
         "根磁盘 %d%%（阈值 %d%%）" % (used_pct, DISK_WARN)
         + (" CRITICAL" if used_pct >= DISK_CRIT else ""))
    return used_pct

def check_build(state):
    def last_exit(unit):
        r = subprocess.run(["systemctl", "show", unit, "-p", "ExecMainStatus", "--value"],
                           capture_output=True, text=True)
        return r.stdout.strip()
    build_rc = last_exit("aihot-v2-build.service")
    qa_rc = last_exit("aihot-v2-qa-audit.service")
    bad = (build_rc not in ("0", "") or qa_rc not in ("0", ""))
    edge(state, "build", bad, "BUILD",
         "上次构建/QA 退出码异常: build=%s qa=%s" % (build_rc, qa_rc))
    return bad

def check_quota(state):
    today = datetime.date.today().strftime("%d/%b/%Y")
    per_ip, per_state, total = {}, {}, 0
    try:
        with open(GUARD_LOG, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "[" + today not in line:
                    continue
                total += 1
                ip = line.split(" - ", 1)[0]
                per_ip[ip] = per_ip.get(ip, 0) + 1
                for st in ("ok", "blank", "bad"):
                    if "state=" + st in line:
                        per_state[st] = per_state.get(st, 0) + 1
                        break
    except FileNotFoundError:
        return
    over_total = total > QUOTA_TOTAL
    top_ip = max(per_ip.items(), key=lambda x: x[1]) if per_ip else ("", 0)
    over_ip = top_ip[1] > QUOTA_IP and top_ip[0] != "127.0.0.1"
    edge(state, "quota", over_total or over_ip, "QUOTA",
         "当日 /ai/v1/ 总请求 %d（阈值 %d）| top-IP %s=%d | 分态 %s"
         % (total, QUOTA_TOTAL, top_ip[0][:15], top_ip[1], per_state))
    state["quota_today"] = {"total": total, "states": per_state, "top_ip": top_ip[0]}

def main():
    state = load_state()
    state["cert_days"] = check_cert(state)
    state["disk_pct"] = check_disk(state)
    check_build(state)
    check_quota(state)
    save_state(state)
    if "--once" in sys.argv:
        print("STATE " + json.dumps({k: v for k, v in state.items()}, ensure_ascii=False, default=str))

if __name__ == "__main__":
    main()
