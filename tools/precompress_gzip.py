# -*- coding: utf-8 -*-
"""#453 构建期 gzip 预压缩（挂载于 assets.py）

对 OUT_DIR 下**首屏静态资源 + index.html** 生成 .gz 预压缩副本（level 9）。
nginx gzip_static on 时直接发送，省每次请求的动态压缩 CPU。

为什么只压首屏资源、不压内容子页（mp-*.html 等 1100+ 个）：
- 内容子页每日大量更新（0/9/18 点构建 + 融合长文），每个都生成 .gz
  每次构建全量重压，CPU 成本高、磁盘翻倍（90MB→180MB），收益低。
- 内容子页是「点击才访问」的二级页面，不是首访传输瓶颈；nginx 动态
  gzip（level 5）已覆盖它们，gzip_static 只对静态长缓存资源有净收益。
- 因此：只压 站点根下的 index.html / 静态 css/js/json + data/ 下关键 JSON。

安全约束：
- 只压 mime 可压类型 & >1000B（与 nginx gzip_min_length 对齐）
- 源文件更新后 .gz 必须重生成 → 每次构建删除旧 .gz 再压（防 stale）
- 源码目录 /opt/aihot-v2/web 不压（那是真源），只压 OUT_DIR 产物
"""
from __future__ import annotations

import gzip
import os

try:
    from build_v2.config import OUT_DIR
    from build_v2.logutil import log
except Exception:                                   # noqa: BLE001
    OUT_DIR = "/var/www/aihot-v2"
    def log(*a):                                    # noqa: E306
        print(*a)

COMPRESSIBLE_EXT = {".html", ".css", ".js", ".json", ".svg", ".csv", ".xml", ".txt"}
# 站点根级白名单前缀（首屏资源 + index），不递归压内容子页
ROOT_ONLY_PREFIXES = (
    # 2026-11-18：AI 应用全景目录（导航页，99KB）加入预压缩，避免每次请求动态压
    "index.html", "ai-apps.html", "aihot-v2.css", "aihot-v2.js", "share.js",
    "qrcode-lite.js",
    "style-switch.js", "bookmark.js", "search.css", "search.js",
    "stats.css", "stats.js", "rank.css", "rank.js", "rank_config.json",
    "v2-extras.css",  # #465 2026-10-18：功能 CSS 合并件（stats+rank+search）
    "manifest.json", "apple-touch-icon.png",
)
# data/ 下关键 JSON（rank/search-index 均短缓存，预压缩后请求直发）
DATA_INCLUDE = ("rank.json", "search-index.json", "token-data.js", "stats.json",
                 "archive-more.json",  # 2026-10-31 归档折叠数据（首次展开才拉）
                 "ai-apps.json",       # 2026-11-18 AI 应用目录机器可读导出
                 "hot-external.json",  # 2026-11-30 F3 外部热点（rank.js ensureBoard 兜底源）
                 # 2026-11-30 F2 双层索引：L1 标题索引（build_search_index.py
                 # 自带 gz 伴生；登记于此使预压缩策略与全量索引一致）
                 "search-titles.json")


def _should_compress(root: str, fn: str) -> bool:
    """是否生成 .gz：白名单根级文件 + data/ 关键 JSON；不碰 server-diy/ 子站。"""
    if "server-diy" in root.replace("\\", "/").split("/"):
        return False
    if fn in ROOT_ONLY_PREFIXES:
        return True
    rel = os.path.relpath(os.path.join(root, fn), OUT_DIR).replace("\\", "/")
    if rel.startswith("data/") and fn in DATA_INCLUDE:
        return True
    return False


def gzip_precompress(out_dir: str | None = None, level: int = 9) -> None:
    """为白名单文件生成 .gz 副件（先清旧 .gz，再全量重生成，原子写）。"""
    out_dir = out_dir or OUT_DIR
    made = removed = skipped = 0

    # 1) 清理旧 .gz（只清我们管的白名单，避免误删外部 .gz 真文件）
    for fn in os.listdir(out_dir):
        if fn.endswith(".gz"):
            base = fn[:-3]
            if base in ROOT_ONLY_PREFIXES or base.startswith("data/"):
                try:
                    os.remove(os.path.join(out_dir, fn))
                    removed += 1
                except OSError:
                    pass
    data_dir = os.path.join(out_dir, "data")
    if os.path.isdir(data_dir):
        for fn in os.listdir(data_dir):
            if fn.endswith(".gz") and fn[:-3] in DATA_INCLUDE:
                try:
                    os.remove(os.path.join(data_dir, fn))
                    removed += 1
                except OSError:
                    pass

    # 2) 生成
    candidates = []
    for fn in ROOT_ONLY_PREFIXES:
        p = os.path.join(out_dir, fn)
        if os.path.isfile(p):
            candidates.append(p)
    if os.path.isdir(data_dir):
        for fn in DATA_INCLUDE:
            p = os.path.join(data_dir, fn)
            if os.path.isfile(p):
                candidates.append(p)

    for p in candidates:
        ext = os.path.splitext(p)[1].lower()
        if ext not in COMPRESSIBLE_EXT:
            continue
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_size < 1000:
            skipped += 1
            continue
        gz_path = p + ".gz"
        tmp = gz_path + ".tmp"
        try:
            with open(p, "rb") as fi, gzip.open(tmp, "wb", compresslevel=level) as fo:
                while True:
                    blk = fi.read(1 << 20)
                    if not blk:
                        break
                    fo.write(blk)
            os.replace(tmp, gz_path)
            made += 1
        except OSError as exc:
            log(f"WARN gzip 预压缩失败 {p}: {exc}")
            try:
                os.remove(tmp)
            except OSError:
                pass

    log(f"gzip 预压缩：生成 {made}，清理旧 {removed}，跳过 {skipped}")


if __name__ == "__main__":
    gzip_precompress()
