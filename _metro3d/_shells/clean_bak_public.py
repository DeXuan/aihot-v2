"""清理公网产物目录内的 .bak 备份文件。

安全措施（按规则逐条落实）：
1. 先在仓库外建完整备份（/root/bak_cleanup_<ts>/，保留相对路径）
2. 备份后逐一校验 md5，确认备份可用
3. 分批删除，每批 <= 10 个
4. 每批删除后实测 HTTP 404，确认不再暴露
5. 遇到任何失败立即停止
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time

OUT = "/var/www/aihot-v2"
PATS = (".bak", ".pre-", ".orig")
HOST = "恭喜发财888.cn"
TS = time.strftime("%Y%m%d-%H%M%S")
BK = "/root/bak_cleanup_" + TS
BATCH = 10


def is_bak(n):
    return any(p in n for p in PATS)


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def http_code(rel):
    url = "https://127.0.0.1:9006/web/" + rel
    try:
        r = subprocess.run(
            ["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}",
             "-H", "Host: " + HOST, url],
            capture_output=True, text=True, timeout=20)
        return (r.stdout or "000").strip()
    except Exception:
        return "err"


files = []
for dirpath, dirnames, filenames in os.walk(OUT):
    dirnames[:] = [d for d in dirnames if d not in ("_qa", "node_modules")]
    for fn in filenames:
        if is_bak(fn):
            p = os.path.join(dirpath, fn)
            files.append(p)
files.sort()

if not files:
    print("无备份文件，退出")
    sys.exit(0)

print("发现备份文件 %d 个，合计 %.1f KB" %
      (len(files), sum(os.path.getsize(f) for f in files) / 1024))
print("备份目录: %s" % BK)

# ── 1. 备份 ──────────────────────────────────────────────
for p in files:
    rel = os.path.relpath(p, OUT)
    dst = os.path.join(BK, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(p, dst)

# ── 2. 校验备份 ──────────────────────────────────────────
bad = []
for p in files:
    rel = os.path.relpath(p, OUT)
    dst = os.path.join(BK, rel)
    if not os.path.isfile(dst) or md5(p) != md5(dst):
        bad.append(rel)
if bad:
    print("❌ 备份校验失败 %d 个，中止:" % len(bad))
    for b in bad[:10]:
        print("   ", b)
    sys.exit(1)
print("✅ 备份完成，%d 个文件 md5 全部一致（%.1f KB）"
      % (len(files), sum(os.path.getsize(f) for f in files) / 1024))

# ── 3. 分批删除 + 逐批验证 ───────────────────────────────
removed = 0
for i in range(0, len(files), BATCH):
    chunk = files[i:i + BATCH]
    print("\n--- 批次 %d（%d 个）---" % (i // BATCH + 1, len(chunk)))
    for p in chunk:
        os.remove(p)
        removed += 1
        print("  已删 %s" % os.path.relpath(p, OUT))
    # 逐批复验
    time.sleep(0.4)
    still = []
    for p in chunk:
        rel = os.path.relpath(p, OUT)
        code = http_code(rel)
        if code != "404":
            still.append((rel, code))
    if still:
        print("  ❌ 批次验证失败，仍有可访问:")
        for rel, code in still:
            print("     %s  http=%s" % (code, rel))
        print("\n备份仍在 %s，中止后续批次" % BK)
        sys.exit(1)
    print("  ✅ 本批 %d 个全部 404" % len(chunk))

print("\n=== 完成 ===")
print("已删 %d 个，备份在 %s" % (removed, BK))

# 最终全量复验
left = []
for dirpath, dirnames, filenames in os.walk(OUT):
    dirnames[:] = [d for d in dirnames if d not in ("_qa", "node_modules")]
    for fn in filenames:
        if is_bak(fn):
            left.append(os.path.join(dirpath, fn))
print("残留备份文件: %d 个" % len(left))