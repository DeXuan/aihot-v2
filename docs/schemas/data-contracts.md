# aihot-v2 公开数据契约（v1 · 2026-11-30）

所有数据文件构建期生成、构建期固化版本，可直接被第三方消费。顶层均含 `version`（构建时间戳）。

## 1. `data/rank.json` — 推荐榜（四榜）

```json
{
  "today-hot":   { "key": "today-hot",   "title": "今日热门", "subtitle": "...", "limit": 10, "note": "...", "items": [Item] },
  "week-pick":   { ... },
  "editor-pick": { ... },
  "all-time":    { ... }
}
```

**Item 字段（全名）**：
| 字段 | 类型 | 说明 |
|---|---|---|
| rank | int | 榜内名次（score 严格递减） |
| url | string | 相对路径（/web/...） |
| title | string | 标题 |
| summary | string | 摘要 |
| source | string | 来源名 |
| day | string | YYYY-MM-DD |
| cat | string | 分类 |
| score | float | 综合分 |
| components | object | 分项得分（透明可复核） |

> 注（2026-11-30 F3）：首页推荐榜 pane 在四榜之后追加第 5 块「外部热点」tab，
> 其数据不在本文件，见 §5 `data/hot-external.json`（`board` 投影与 Item 全名同构）。

## 2. `data/stats.json` — 站点统计

```json
{ "summary": { "total_pv": 72912, "total_articles": 3675, "total_days": 52, "built_at": "..." },
  "top": [...], "daily": [...], "by_cat": {...} }
```

## 3. `data/search-index.json` — 搜索索引·全量（压缩键，v1）

顶层：`{ "v": "...", "n": 3114, "i": [Item] }`（v = 构建时间戳）

**Item 压缩键 ↔ 全名映射**（消费端展开见 `index_items.py` 与 `web/search.js`，两侧映射必须一致）：

| 压缩键 | 全名 | 类型 |
|---|---|---|
| u | url | string |
| t | title | string |
| s | summary | string |
| b | body | string（截断 120 字） |
| g | tags | string[]（主题语义标签） |
| src | source | string（来源/体裁） |
| tp | topics | string[]（多专题，可空） |
| d | day | string |
| c | primary_cat | string |
| cs | primary_sub | string |
| rc | related_cats | string[][]（相关主题） |

## 3b. `data/search-titles.json` — L1 标题索引（压缩键子集，v1；2026-11-30 F2 落地）

Pagefind 式双层结构：搜索面板（`web/search.js`）**首选拉 L1**，命中后点击直接跳
文章页（L2 = 文章本身，零详情端点）；L1 404/网络失败自动回退 §3 全量文件。
全量文件保留（topic-filter.js / topics_pages.py / apps-admin.html / ops-probe.py
仍依赖 s/b/g/tp/rc）。

顶层：`{ "v": "...", "n": N, "i": [Item] }`，排序 day 新→旧。

**L1 Item 键 = 全量键的子集**（同一套压缩键约定，映射表同上）：

| 键 | 全名 | 缺省 |
|---|---|---|
| u | url | 必有 |
| t | title | 必有 |
| src | source | "" |
| c | primary_cat | null |
| cs | primary_sub | null |
| d | day | "" |

体积实测（2026-11-30，n=3115）：raw 581KB / gz ~165KB（约为全量 gz 的 1/3）。
原规划 <60KB gz 经实测不可达：仅 t（完整中文标题）一项即 ~128KB gz（~41B/条
× 3115 条），截断标题会摧毁标题命中质量，故保留完整标题。

## 5. `data/hot-external.json` — 外部热点（2026-11-30 F3 落地）

外部热点源官方 API 直连（无爬虫），首页推荐榜第 5 块「外部热点」的唯一数据源；
对齐 imsyy/DailyHotApi 的统一数据契约与缓存免责思路。实现：`build_hot_external.py`
（build_v2 主流程 5.3b 调用，亦可独立 CLI 运行）。

```json
{
  "version": "202611300115",             // 构建时间戳（与全站一致）
  "fetchedAt": "2026-11-30T01:15:33+08:00",  // 最近一次成功拉取时间（TTL 计时基准）
  "ttlMinutes": 60,                      // 缓存语义：超 60 分钟才重新外呼
  "stale": false,                        // true = 至少一源展示上次缓存
  "staleNote": "",                       // stale 时的免责说明（人读）
  "sources": [ Source ],
  "board": Board                         // → 推荐榜第 5 块投影（与 §1 Item 全名同构）
}
```

**Source**：`{ key, title, source, endpoint, limit, fetchedAt, stale, staleNote, items[] }`

**Source.items[j]（fetch 契约，统一条目字段）**：
| 字段 | 类型 | 说明 |
|---|---|---|
| rank | int | 源内名次（官方榜单原序） |
| source | string | 来源名（"Hacker News" / "HelloGitHub"） |
| title | string | 标题 |
| url | string | 外链原样不改写（HN 站内帖用官方 item 页） |
| summary | string | 摘要（HN=评论数；HG=官方中文简介，截断 120 字） |
| score | number | 源站热度原值（HN 点赞 / GitHub 星标），非站内评分 |
| fetchedAt | string | 本条拉取时间（ISO8601） |
| day | string | YYYY-MM-DD |

**board（rank 榜单契约投影）**：`{ key:"hot-external", title:"外部热点", subtitle, limit, note, items[] }`。
`board.items` = 两源各 top 10 合并重排名（1..20，Hacker News 在前），item 字段同 §1
全名条目，但 **省略 components**（score 为源站热度原值，无分项可复核）且 score 不保证
单调递减（按源分组保序，非站内综合分语义）。消费端 `web/rank.js`（ensureBoard 兜底
拉本文件取 `.board`）与服务端渲染（tools/rank_render.py，零特判）共用同一投影。

**缓存与降级语义（对标 DailyHotApi）**：
- `refresh()` 先读文件：`fetchedAt` 距今 < `ttlMinutes` 直接复用，不外呼；
- 超时才逐源拉取；单源失败沿用该源上次 `items` 并标 `stale:true` + `staleNote` 免责说明；
- 完全无缓存且拉取失败：该源 items 为空，页面第 5 块展示占位提示，不影响其余四榜；
- 外链一律 `target="_blank" rel="noopener noreferrer"`（服务端渲染与 rank.js 双侧同规）。

源选择与连通性实测（2026-11-30）：Hacker News 官方 Firebase API 200；HelloGitHub
官方 API 200（最新刊 128 期）；V2EX 官方 API 超时、api.github.com 被网络环境劫持
（301 回环）——弃用记录与恢复方法见 `docs/features/hot-external.md`。

## 4. 演进约定

- 字段只增不改语义；改名须保留旧键一个版本周期
- 压缩键表变更 = major 版本，必须同步 `build_search_index.py` / `index_items.py` / `search.js` 三处
