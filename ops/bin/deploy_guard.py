#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deploy_guard.py — R3 部署保险：快照 / smoke / 自动回滚（RUNBOOK 7.8）

背景：2026-11-30 00:05 调度构建曾产出 cats 空壳版并上线（旧门禁未拦，K1-K3 已补）。
本脚本让守卫失败时自动止损：
  snapshot  构建前快照 docroot 关键产物（index.html + data/*.json 等，md5 清单）到
            /var/backups/aihot-deploy/snap-<ts>/，滚动保留 5 份。
  guard     部署后 smoke（_qa/deploy_smoke.js，无 Chrome，<30s）；
            失败 → 从最近快照还原 → 复跑 smoke 确认 → 写告警日志。
  smoke     只跑 smoke（演练/手检用），退出码透传。
  rollback  手动回滚到指定/最近快照（演练/应急用）。

接线（RUNBOOK 7.8）：
  aihot-v2-build.service.d/zz-r3-deploy-guard.conf  → ExecStartPre snapshot
  aihot-v2-build.service 主文件                      → ExecStartPost systemctl start aihot-v2-deploy-guard.service
  aihot-v2-deploy-guard.service                     → ExecStart=本脚本 guard

日志：/var/log/aihot-v2-deploy-guard.log（[SNAPSHOT]/[SMOKE]/[GUARD-FAIL]/[ROLLBACK]/[RESTORE]/[SMOKE-AFTER]/[ROLLBACK-OK]/[ROLLBACK-CRITICAL]）
最近回滚详情：/var/backups/aihot-deploy/LAST_ROLLBACK.json；最近 smoke 明细：last_smoke.json
退出码：0=正常/回滚成功恢复；1=snapshot 失败；2=回滚后仍不通过（需人工介入）
"""
import argparse
import fcntl
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

DOCROOT = '/var/www/aihot-v2'
BACKUP_DIR = '/var/backups/aihot-deploy'
LOG = '/var/log/aihot-v2-deploy-guard.log'
LOCK = os.path.join(BACKUP_DIR, '.guard.lock')
LAST_ROLLBACK = os.path.join(BACKUP_DIR, 'LAST_ROLLBACK.json')
LAST_SMOKE = os.path.join(BACKUP_DIR, 'last_smoke.json')
SMOKE_CMD = ['/usr/bin/node', '/opt/aihot-v2/_qa/deploy_smoke.js']
KEEP = 5  # 滚动保留份数（任务要求）
BASE_FILES = ['index.html', 'index.html.gz', 'sitemap.xml', '404.html']  # 存在才收


def log(tag, msg):
    line = '%s [%s] %s' % (datetime.now().astimezone().isoformat(timespec='seconds'), tag, msg)
    try:
        with io.open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass
    print(line)


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def collect_files():
    """快照范围：docroot 关键产物（index.html 等 + data/*.json 与 .gz 配对）"""
    out = [n for n in BASE_FILES if os.path.isfile(os.path.join(DOCROOT, n))]
    data = sorted(glob.glob(os.path.join(DOCROOT, 'data', '*.json')))
    data += sorted(glob.glob(os.path.join(DOCROOT, 'data', '*.json.gz')))
    out += ['data/' + os.path.basename(p) for p in data]
    return out


def list_snaps():
    return sorted(glob.glob(os.path.join(BACKUP_DIR, 'snap-*')))


# ---------------------------------------------------------------- snapshot
def cmd_snapshot(_args):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    files = collect_files()
    if 'index.html' not in files:
        log('SNAPSHOT-FAIL', 'docroot index.html missing, abort snapshot')
        return 1
    ts = datetime.now().strftime('%Y%m%d-%H%M%S')
    snap = os.path.join(BACKUP_DIR, 'snap-' + ts)
    manifest = []
    total = 0
    for rel in files:
        src = os.path.join(DOCROOT, rel)
        dst = os.path.join(snap, rel)
        os.makedirs(os.path.dirname(dst) or snap, exist_ok=True)
        shutil.copy2(src, dst)
        size = os.path.getsize(src)
        total += size
        manifest.append('%s %d %s' % (md5_of(src), size, rel))
    idx_md5 = md5_of(os.path.join(DOCROOT, 'index.html'))
    with io.open(os.path.join(snap, 'MANIFEST.txt'), 'w', encoding='utf-8') as f:
        f.write('# aihot deploy snapshot %s (docroot=%s)\n' % (ts, DOCROOT))
        f.write('# origin index.html md5: %s\n' % idx_md5)
        f.write('# md5  size  relpath\n')
        f.write('\n'.join(manifest) + '\n')
    log('SNAPSHOT', 'snap=%s files=%d bytes=%d index.md5=%s' % (snap, len(manifest), total, idx_md5))
    # 滚动保留 5 份：仅清理本目录下 snap-<ts> 备份目录（不触碰 docroot）
    for old in list_snaps()[:-KEEP]:
        shutil.rmtree(old)
        log('SNAPSHOT-PRUNE', 'rotated out (keep=%d): %s' % (KEEP, old))
    return 0


# ---------------------------------------------------------------- smoke
def run_smoke(json_path=None):
    cmd = list(SMOKE_CMD)
    if json_path:
        cmd += ['--json', json_path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return 1, '[SMOKE] timeout after 60s'


def cmd_smoke(args):
    jp = args.json or (LAST_SMOKE if os.access(BACKUP_DIR, os.W_OK) else None)
    rc, out = run_smoke(jp)
    for line in out.rstrip().splitlines():
        log('SMOKE', line)
    return rc


# ---------------------------------------------------------------- rollback
def read_manifest(snap):
    path = os.path.join(snap, 'MANIFEST.txt')
    entries = []
    with io.open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            md5_, size, rel = line.split(None, 2)
            entries.append((md5_, int(size), rel))
    return entries


def restore(snap):
    entries = read_manifest(snap)
    ok = fail = 0
    for md5_, size, rel in entries:
        src = os.path.join(snap, rel)
        dst = os.path.join(DOCROOT, rel)
        try:
            os.makedirs(os.path.dirname(dst) or DOCROOT, exist_ok=True)
            shutil.copy2(src, dst)
            if md5_of(dst) == md5_ and os.path.getsize(dst) == size:
                ok += 1
            else:
                fail += 1
                log('RESTORE-FAIL', 'md5/size mismatch after restore: %s' % rel)
        except Exception as e:
            fail += 1
            log('RESTORE-FAIL', '%s: %s' % (rel, e))
    return ok, fail, len(entries)


def cmd_rollback(args):
    snap = getattr(args, 'frm', None) or (list_snaps()[-1] if list_snaps() else None)
    if not snap or not os.path.isfile(os.path.join(snap, 'MANIFEST.txt')):
        log('ROLLBACK-CRITICAL', 'no usable snapshot found in %s' % BACKUP_DIR)
        return 2
    log('ROLLBACK', 'restoring docroot from %s' % snap)
    ok, fail, total = restore(snap)
    log('RESTORE', 'snapshot=%s restored=%d/%d fail=%d' % (os.path.basename(snap), ok, total, fail))
    rc, out = run_smoke(LAST_SMOKE)
    after_pass = (rc == 0)
    log('SMOKE-AFTER', 'PASS' if after_pass else 'FAIL')
    if not after_pass:
        for line in out.rstrip().splitlines():
            log('SMOKE', line)
    detail = {
        'ts': datetime.now().astimezone().isoformat(timespec='seconds'),
        'snapshot': snap, 'restored': ok, 'restore_total': total, 'restore_fail': fail,
        'smoke_after': 'PASS' if after_pass else 'FAIL', 'smoke_json': LAST_SMOKE,
    }
    try:
        with io.open(LAST_ROLLBACK, 'w', encoding='utf-8') as f:
            json.dump(detail, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    if fail == 0 and after_pass:
        log('ROLLBACK-OK', 'site restored to last good snapshot, smoke passed')
        return 0
    log('ROLLBACK-CRITICAL', 'restore or post-smoke failed, manual intervention needed (see %s)' % LOG)
    return 2


# ---------------------------------------------------------------- guard
def cmd_guard(args):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    lockf = open(LOCK, 'w')
    fcntl.flock(lockf, fcntl.LOCK_EX)  # 防并发构建时双重回滚
    try:
        rc, out = run_smoke(args.json or LAST_SMOKE)
        lines = out.rstrip().splitlines()
        summary = lines[-1] if lines else 'no output'
        if rc == 0:
            log('SMOKE', summary)
            log('GUARD-PASS', 'smoke ok, no rollback needed')
            return 0
        for line in lines:
            log('SMOKE', line)
        log('GUARD-FAIL', 'smoke failed (rc=%d) -> auto rollback' % rc)
        return cmd_rollback(args)
    finally:
        try:
            fcntl.flock(lockf, fcntl.LOCK_UN)
            lockf.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description='aihot-v2 deploy guard (snapshot/smoke/rollback)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('snapshot', help='构建前快照 docroot 关键产物')
    p_smoke = sub.add_parser('smoke', help='只跑部署 smoke')
    p_smoke.add_argument('--json', default=None, help='smoke 结果 JSON 落盘路径')
    p_rb = sub.add_parser('rollback', help='回滚到指定/最近快照并复检')
    p_rb.add_argument('--from', dest='frm', default=None, help='指定快照目录（默认最近）')
    p_guard = sub.add_parser('guard', help='smoke 失败则自动回滚（部署链入口）')
    p_guard.add_argument('--json', default=None, help='smoke 结果 JSON 落盘路径')
    args = ap.parse_args()
    if args.cmd == 'snapshot':
        sys.exit(cmd_snapshot(args))
    if args.cmd == 'smoke':
        sys.exit(cmd_smoke(args))
    if args.cmd == 'rollback':
        sys.exit(cmd_rollback(args))
    if args.cmd == 'guard':
        sys.exit(cmd_guard(args))


if __name__ == '__main__':
    main()
