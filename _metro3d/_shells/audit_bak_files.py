"""盘点仓库内全部备份文件：区分已跟踪/未跟踪、统计体积、检查公网暴露。"""
import os
import subprocess

ROOT = "/opt/aihot-v2"
OUT = "/var/www/aihot-v2"
PATS = (".bak", ".bak-", ".bak_", ".pre-", ".orig", ".rej", ".save")


def is_bak(name):
    return any(p in name for p in PATS)


files = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames
                   if d not in ("node_modules", ".git", "__pycache__")]
    if "/_archive" in dirpath or dirpath.startswith(ROOT + "/_archive"):
        continue
    for fn in filenames:
        if is_bak(fn):
            p = os.path.join(dirpath, fn)
            try:
                sz = os.path.getsize(p)
            except OSError:
                sz = 0
            files.append((os.path.relpath(p, ROOT), sz))

files.sort(key=lambda x: -x[1])
# 是否被 git 跟踪
tracked = set()
try:
    out = subprocess.check_output(["git", "-C", ROOT, "ls-files"],
                                  stderr=subprocess.DEVNULL).decode()
    tracked = set(out.split("\n"))
except Exception:
    pass

tr = [f for f in files if f[0] in tracked]
un = [f for f in files if f[0] not in tracked]

print("仓库内备份文件总数: %d   合计 %.1f KB" % (len(files), sum(s for _, s in files) / 1024))
print("  已跟踪(git 管): %d   %.1f KB" % (len(tr), sum(s for _, s in tr) / 1024))
print("  未跟踪(可清):   %d   %.1f KB" % (len(un), sum(s for _, s in un) / 1024))

print("\n=== 最大 12 个 ===")
for name, sz in files[:12]:
    print("  %9.1f KB  %-52s %s" % (sz / 1024, name, "TRACKED" if name in tracked else "untracked"))

# 公网产物目录
pub = []
for dirpath, dirnames, filenames in os.walk(OUT):
    for fn in filenames:
        if is_bak(fn):
            p = os.path.join(dirpath, fn)
            try:
                pub.append((os.path.relpath(p, OUT), os.path.getsize(p)))
            except OSError:
                pass
print("\n公网产物目录内备份文件: %d 个  %.1f KB" % (len(pub), sum(s for _, s in pub) / 1024))
for n, s in pub[:10]:
    print("   %9.1f KB  %s" % (s / 1024, n))