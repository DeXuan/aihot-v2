"""实测公网产物目录内全部备份文件的 HTTP 可达性。"""
import os
import subprocess

OUT = "/var/www/aihot-v2"
PATS = (".bak", ".pre-", ".orig")
HOST = "恭喜发财888.cn"


def is_bak(n):
    return any(p in n for p in PATS)


files = []
for dirpath, dirnames, filenames in os.walk(OUT):
    dirnames[:] = [d for d in dirnames if d not in ("_qa", "node_modules")]
    for fn in filenames:
        if is_bak(fn):
            p = os.path.join(dirpath, fn)
            files.append((os.path.relpath(p, OUT), os.path.getsize(p)))
files.sort()

hit, miss = [], []
for rel, sz in files:
    url = "https://127.0.0.1:9006/web/" + rel
    try:
        r = subprocess.run(
            ["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code} %{size_download}",
             "-H", "Host: " + HOST, url],
            capture_output=True, text=True, timeout=20)
        code, dl = (r.stdout or "000 0").split()
    except Exception:
        code, dl = "err", "0"
    if code == "200":
        hit.append((rel, sz, dl))
    else:
        miss.append((rel, code))

print("备份文件总数: %d" % len(files))
print("🔴 公网可下载 (200): %d 个，合计 %.1f KB" %
      (len(hit), sum(s for _, s, _ in hit) / 1024))
for rel, sz, dl in hit:
    print("   %9.1f KB  %s" % (sz / 1024, rel))
print("\n不可达 (404/403): %d 个" % len(miss))
for rel, code in miss[:6]:
    print("   %s  %s" % (code, rel))