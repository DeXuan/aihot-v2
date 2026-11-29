#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_hot_external.py — F3 外部热点源（2026-11-30，对标 imsyy/DailyHotApi 数据契约）

职责
----
* 从「官方 API 直连（无爬虫）」的外部热点源拉取 top N，统一条目契约
  {source, title, url, score, fetchedAt}；
* 60 分钟缓存语义：产物 data/hot-external.json 顶层带 fetchedAt / ttlMinutes，
  仅当缓存年龄 >= TTL 才重新外呼，其余构建直接复用缓存（省时 / 省配额 / 少打扰外部）；
* 拉取失败沿用上次数据并标注 stale（DailyHotApi 缓存免责思路：页面 note 明示
  "展示上次缓存"，不假装是实时数据）。

数据源（2026-11-30 服务器连通性实测选定，详见 docs/features/hot-external.md）：
* hacker-news   https://hacker-news.firebaseio.com/v0/topstories.json → item/{id}.json
                官方 Firebase API，服务器直连 200（单请求 ~7s，详情走 6 线程并行）；
* hellogithub   https://api.hellogithub.com/v1/periodical/volume/（最新刊，官方 API）
                GitHub 热门开源项目精选（≈GitHub Trending 人编校对版）。
* 备选弃用记录：V2EX 官方 API（/api/topics/hot.json）服务器侧超时不可达；
  api.github.com（search/repositories 模拟 trending）被网络环境劫持（301 回环）。
  若未来连通性恢复，在 FETCHERS 注册表加一行即可接入。

调用方
------
* build_v2.py 主流程 5.3b：refresh() 刷新缓存 + load_board() 取第 5 块投影；
* 独立 CLI：python3 build_hot_external.py [--force] [--out DIR] [--dry-run]。

契约（docs/schemas/data-contracts.md §5）
-----------------------------------------
顶层：{ version, fetchedAt, ttlMinutes, stale, staleNote, sources[], board }
sources[i]：{ key, title, source, endpoint, limit, fetchedAt, stale, staleNote, items[] }
sources[i].items[j]（fetch 契约）：{ rank, source, title, url, summary, score, fetchedAt, day }
board（rank 榜单契约投影，与四榜同构）：{ key, title, subtitle, limit, note, items[] }
  —— board.items 为两源合并重排名（1..20），item 字段与 data/rank.json 全名条目一致
     （components 省略：score 为源站热度原值，非站内打分，无分项可复核）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime

try:
    from build_v2.logutil import log as _v2log          # 构建链路统一日志
except Exception:                                       # noqa: BLE001  独立 CLI 场景
    def _v2log(*a):
        print(*a)

__all__ = ["refresh", "load_board", "build_board", "fetch_hacker_news",
           "fetch_hellogithub", "BOARD_KEY", "FILE_NAME"]

# ---------------------------------------------------------------- 配置
BOARD_KEY = "hot-external"
FILE_NAME = "hot-external.json"
TTL_MINUTES = 60                 # 缓存语义：fetchedAt 超 60 分钟才重新外呼
LIMIT_PER_SOURCE = 10            # 每源 top 10
SUMMARY_MAX = 120                # 摘要截断（与站内卡片摘要量级一致）
HTTP_TIMEOUT = 20                # s。HN 实测 0.9~23s/请求（路由抖动大），留余量
DETAIL_WORKERS = 12              # HN item 详情并行度（HN 路由慢，靠并行压墙钟）
DETAIL_DEADLINE_S = 75           # 详情阶段源级墙钟预算：到点收手，用已完成条目（保官方顺序）
UA = "aihot-v2-hot-external/1.0"

HN_API = "https://hacker-news.firebaseio.com/v0"
HN_ENDPOINT = HN_API + "/topstories.json"
HN_ITEM_BASE = "https://news.ycombinator.com/item?id="
HG_ENDPOINT = "https://api.hellogithub.com/v1/periodical/volume/"   # 不带 num = 最新刊

# 源注册表（key, 拉取函数, 官方 endpoint 展示用）。新源在此追加一行。
_FETCHERS = (
    ("hacker-news", "fetch_hacker_news", HN_ENDPOINT),
    ("hellogithub", "fetch_hellogithub", HG_ENDPOINT),
)
_SOURCE_TITLES = {"hacker-news": "Hacker News", "hellogithub": "HelloGitHub"}


# ---------------------------------------------------------------- 基础工具
def _http_json(url: str, timeout: int = HTTP_TIMEOUT):
    """GET → JSON。4xx/5xx/超时全部抛异常（由调用方按源降级）。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if getattr(resp, "status", 200) != 200:
            raise RuntimeError("HTTP %s for %s" % (getattr(resp, "status", 200), url))
        return json.loads(resp.read().decode("utf-8", "replace"))


def _load_json(path: str):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None
    except Exception as exc:                            # noqa: BLE001
        _v2log("WARN 外部热点缓存损坏（%s: %s），按无缓存处理" % (type(exc).__name__, exc))
        return None


def _fmt_when(iso: str) -> str:
    """'2026-11-30T01:15:33+08:00' → '11-30 01:15'（note 展示用）。"""
    if iso and len(iso) >= 16:
        return iso[5:16].replace("T", " ")
    return iso or ""


def _fmt_score(val) -> float:
    try:
        return float(val or 0)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- 源实现
def fetch_hacker_news(limit: int = LIMIT_PER_SOURCE, fetched_at: str = "") -> dict:
    """HN 官方 API：topstories → item 详情（12 线程并行，保持官方榜单顺序）。

    HN 路由慢且抖动（实测单请求 0.9~23s）：详情阶段设源级墙钟预算
    DETAIL_DEADLINE_S，到点收手、按官方顺序取已完成的条目（部分结果优于超时失败，
    失败语义由上层 stale 降级兜底）。
    """
    ids = _http_json(HN_ENDPOINT, timeout=25)
    if not isinstance(ids, list) or not ids:
        raise RuntimeError("HN topstories 空响应")
    ids = [int(i) for i in ids[: limit + 4] if str(i).lstrip("-").isdigit()]

    by_id, t0 = {}, time.time()
    with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as ex:
        futs = {ex.submit(_http_json, "%s/item/%d.json" % (HN_API, i)): i for i in ids}
        pending = set(futs)
        while pending:
            remain = DETAIL_DEADLINE_S - (time.time() - t0)
            if remain <= 0:
                break
            done, pending = wait(pending, timeout=remain, return_when=FIRST_COMPLETED)
            for fut in done:
                i = futs[fut]
                try:
                    d = fut.result()
                except Exception:                       # noqa: BLE001  单条失败跳过
                    continue
                if isinstance(d, dict) and d.get("title"):
                    by_id[i] = d
    if len(by_id) < len(ids):
        _v2log("WARN HN 详情墙钟 %.1fs：完成 %d/%d（预算 %ds，按官方顺序取前 %d 条）"
               % (time.time() - t0, len(by_id), len(ids), DETAIL_DEADLINE_S, limit))

    items = []
    for i in ids:
        d = by_id.get(i)
        if not d:
            continue
        title = re.sub(r"\s+", " ", str(d.get("title") or "")).strip()
        # 外链不改写：有 url 用原 url；Ask HN 等站内帖用官方 item 页
        url = str(d.get("url") or "").strip() or (HN_ITEM_BASE + str(i))
        comments = int(d.get("descendants") or 0)
        items.append({
            "rank": len(items) + 1,
            "source": "Hacker News",
            "title": title,
            "url": url,
            "summary": ("%d 条评论" % comments) if comments else "",
            "score": int(d.get("score") or 0),
            "fetchedAt": fetched_at,
            "day": fetched_at[:10] if fetched_at else "",
        })
        if len(items) >= limit:
            break
    if not items:
        raise RuntimeError("HN item 详情全部失败")
    return _source_payload("hacker-news", items, fetched_at)


def fetch_hellogithub(limit: int = LIMIT_PER_SOURCE, fetched_at: str = "") -> dict:
    """HelloGitHub 官方 API：最新刊精选 GitHub 项目（curation 顺序即刊内顺序）。"""
    d = _http_json(HG_ENDPOINT, timeout=15)
    cats = d.get("data") or []
    if not isinstance(cats, list) or not cats:
        raise RuntimeError("HelloGitHub volume 空响应")
    vol_day = str(d.get("publish_at") or "")[:10]

    items = []
    for cat in cats:
        for it in (cat.get("items") or []):
            full = str(it.get("full_name") or "").strip()
            if not full:
                continue
            # 外链不改写：官方 github_url 原样输出（缺省时按 full_name 兜底拼官方地址）
            url = str(it.get("github_url") or "").strip() or ("https://github.com/" + full)
            desc = str(it.get("description") or it.get("description_en") or "")
            desc = re.sub(r"\s+", " ", desc).strip()[:SUMMARY_MAX]
            items.append({
                "rank": len(items) + 1,
                "source": "HelloGitHub",
                "title": full,
                "url": url,
                "summary": desc,
                "score": int(it.get("stars") or 0),
                "fetchedAt": fetched_at,
                "day": str(it.get("publish_at") or "")[:10] or vol_day or (fetched_at[:10] if fetched_at else ""),
            })
            if len(items) >= limit:
                return _source_payload("hellogithub", items, fetched_at)
    if not items:
        raise RuntimeError("HelloGitHub volume 无项目条目")
    return _source_payload("hellogithub", items, fetched_at)


def _source_payload(key: str, items: list, fetched_at: str) -> dict:
    return {
        "key": key,
        "title": _SOURCE_TITLES.get(key, key),
        "source": _SOURCE_TITLES.get(key, key),
        "endpoint": dict((k, ep) for k, _, ep in _FETCHERS).get(key, ""),
        "limit": LIMIT_PER_SOURCE,
        "fetchedAt": fetched_at,
        "stale": False,
        "staleNote": "",
        "items": items,
    }


# ---------------------------------------------------------------- 缓存合并
def _merge(prev, new_sources: dict, errors: dict, fetched_at: str, version: str):
    """按源合并：新拉成功 → 用新数据；失败 → 沿用上次缓存并标 stale（缓存免责）。"""
    prev_by_key = {}
    for s in (prev or {}).get("sources") or []:
        if isinstance(s, dict) and s.get("key"):
            prev_by_key[s["key"]] = s

    sources, stale_parts, fresh_ats = [], [], []
    for key, _fn_name, endpoint in _FETCHERS:
        title = _SOURCE_TITLES.get(key, key)
        if key in new_sources:
            sources.append(new_sources[key])
            fresh_ats.append(new_sources[key].get("fetchedAt") or fetched_at)
            continue
        # 拉取失败 → 上次缓存 + stale 免责标注
        old = prev_by_key.get(key)
        if old and old.get("items"):
            stale_src = dict(old)
            stale_src["stale"] = True
            stale_src["staleNote"] = (
                "%s 拉取失败（%s），展示上次缓存（%s 拉取）"
                % (title, errors.get(key, "unknown"), _fmt_when(old.get("fetchedAt") or "")))
            sources.append(stale_src)
            stale_parts.append(stale_src["staleNote"])
        else:
            sources.append({
                "key": key, "title": title, "source": title, "endpoint": endpoint,
                "limit": LIMIT_PER_SOURCE, "fetchedAt": fetched_at, "stale": True,
                "staleNote": "%s 拉取失败且无历史缓存（%s）" % (title, errors.get(key, "unknown")),
                "items": [],
            })
            stale_parts.append(sources[-1]["staleNote"])

    top_fetched_at = max(fresh_ats) if fresh_ats else \
        ((prev or {}).get("fetchedAt") or fetched_at)
    payload = {
        "version": version,
        "fetchedAt": top_fetched_at,
        "ttlMinutes": TTL_MINUTES,
        "stale": bool(stale_parts),
        "staleNote": "；".join(stale_parts),
        "sources": sources,
    }
    payload["board"] = build_board(payload)
    return payload


def build_board(payload: dict) -> dict:
    """fetch 契约 → rank 榜单契约投影（与四榜同构，供服务端渲染 / rank.js 兜底共用）。"""
    items = []
    for src in payload.get("sources") or []:
        src_title = (src or {}).get("title") or (src or {}).get("source") or ""
        for it in (src or {}).get("items") or []:
            items.append({
                "rank": 0,                              # 合并后统一重排
                "url": it.get("url") or "",
                "title": it.get("title") or "",
                "summary": it.get("summary") or "",
                "source": src_title,
                "day": it.get("day") or "",
                "cat": "",                              # 外部条目无站内分类，chip 留空
                "score": _fmt_score(it.get("score")),
            })
    for i, it in enumerate(items, 1):
        it["rank"] = i

    note = ("外部源官方 API 直连（无爬虫、外链原样不改写），60 分钟缓存；"
            "分值为源站热度原值（HN 点赞 / GitHub 星标），非站内评分。"
            "更新于 %s" % _fmt_when(payload.get("fetchedAt") or ""))
    stale_srcs = [(s.get("title") or s.get("key") or "?")
                  for s in (payload.get("sources") or []) if s.get("stale")]
    if stale_srcs:
        note += "。注意：%s 暂不可达，当前展示上次缓存（免责：非实时数据，超时自动重试）" \
                % "、".join(stale_srcs)

    return {
        "key": BOARD_KEY,
        "title": "外部热点",
        "subtitle": "Hacker News × HelloGitHub · 60 分钟缓存",
        "limit": LIMIT_PER_SOURCE,
        "note": note,
        "items": items,
    }


# ---------------------------------------------------------------- 对外入口
def refresh(out_dir: str, version: str = "", force: bool = False,
            dry_run: bool = False, log=None):
    """刷新缓存并返回 (payload, status)。status: 'cache' | 'fresh' | 'stale'。

    60 分钟缓存语义：data/hot-external.json.fetchedAt 距今 < TTL 直接复用（不外呼）；
    仅超时（或 --force）才拉源；单源失败沿用该源上次数据并标注 stale。
    """
    log = log or _v2log
    now = datetime.now().astimezone()
    fetched_at = now.isoformat(timespec="seconds")
    path = os.path.join(out_dir, "data", FILE_NAME)
    prev = _load_json(path)

    if prev and not force:
        try:
            age_s = (now - datetime.fromisoformat(prev.get("fetchedAt"))).total_seconds()
        except (TypeError, ValueError):
            age_s = None
        if age_s is not None and 0 <= age_s < TTL_MINUTES * 60:
            log("外部热点：缓存命中（%.0f 分钟前拉取，TTL %d 分钟），本轮不外呼"
                % (age_s / 60.0, TTL_MINUTES))
            return prev, "cache"
        log("外部热点：缓存已超时（%s），重新拉源…"
            % ("%.0f 分钟前" % (age_s / 60.0) if age_s is not None else "fetchedAt 非法"))

    new_sources, errors = {}, {}
    for key, fn_name, _endpoint in _FETCHERS:
        fn = globals()[fn_name]
        t0 = time.time()
        try:
            new_sources[key] = fn(LIMIT_PER_SOURCE, fetched_at)
            log("外部热点 %s：%d 条（%.1fs）"
                % (key, len(new_sources[key]["items"]), time.time() - t0))
        except Exception as exc:                        # noqa: BLE001  按源降级，不拖垮构建
            errors[key] = "%s: %s" % (type(exc).__name__, exc)
            log("WARN 外部热点 %s 拉取失败（%s）—— 沿用上次缓存并标注 stale"
                % (key, errors[key]))

    payload = _merge(prev, new_sources, errors, fetched_at, version or
                     now.strftime("%Y%m%d%H%M"))
    n_items = sum(len((s or {}).get("items") or []) for s in payload["sources"])
    status = "stale" if payload["stale"] else "fresh"

    if not dry_run:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = os.path.join(os.path.dirname(path), "." + FILE_NAME + ".tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, path)                       # 原子写（与 rank.json 同策略）
            log("外部热点：%d 条（%s）→ data/%s（fetchedAt=%s，stale=%s）"
                % (n_items, status, FILE_NAME, payload["fetchedAt"], payload["stale"]))
        except Exception as exc:                        # noqa: BLE001
            log("WARN 外部热点写盘失败 %s: %s（页面第 5 块本轮仍可用内存数据）"
                % (type(exc).__name__, exc))
    return payload, status


def load_board(out_dir: str):
    """读缓存 → 第 5 块榜单投影。文件缺失返回 None（渲染侧自然退回四榜）。"""
    payload = _load_json(os.path.join(out_dir, "data", FILE_NAME))
    if not payload or not isinstance(payload, dict):
        return None
    board = payload.get("board")
    if isinstance(board, dict) and board.get("key") == BOARD_KEY:
        return board
    if payload.get("sources"):
        return build_board(payload)                     # 旧文件无 board 投影时现算
    return None


# ---------------------------------------------------------------- CLI
def _main() -> int:
    ap = argparse.ArgumentParser(description="F3 外部热点拉取（HN + HelloGitHub，60min 缓存）")
    ap.add_argument("--out", default=os.environ.get("AIHOT_V2_OUT_DIR", "/var/www/aihot-v2"))
    ap.add_argument("--force", action="store_true", help="忽略 TTL 强制重新拉取")
    ap.add_argument("--dry-run", action="store_true", help="拉取与合并但落盘（仍打印结果）")
    args = ap.parse_args()
    payload, status = refresh(args.out, force=args.force, dry_run=args.dry_run)
    for s in payload["sources"]:
        print("%-13s stale=%s items=%d fetchedAt=%s"
              % (s["key"], s["stale"], len(s["items"]), s["fetchedAt"]))
    print("status=%s board_items=%d" % (status, len(payload["board"]["items"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
