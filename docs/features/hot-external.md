# 外部热点面板（第 5 块）— F3 · 2026-11-30

> 给 F6 README 的素材。一页讲清：功能是什么、源怎么选的、缓存怎么降级的、
> 数据契约在哪、改哪些文件、怎么验证、怎么回滚。

## 1. 功能概述

首页「推荐榜」分区在原有四榜（今日热门 / 本周精选 / 编辑精选 / 史上最佳）之后，
新增第 5 个 tab **「外部热点」**：聚合外部技术社区热点（每源 top 10，共 20 条），
服务端预渲染进 index.html（与四榜同构、零额外请求首屏），rank.js 沿用同一套
tab 切换 / localStorage 记忆 / ensureBoard 兜底逻辑。

- 条目样式复用 `.v2-rank-item` 全套类名（名次徽章 + 标题 + 摘要 + 来源 chip + 热度值）
- 外链一律 `target="_blank" rel="noopener noreferrer"`，URL 原样不改写
- 分值展示为源站热度原值（HN 点赞数 / GitHub 星标数），note 中明示"非站内评分"

## 2. 源选择与理由（2026-11-30 服务器连通性实测）

| 源 | 状态 | 结论 |
|---|---|---|
| Hacker News | `https://hacker-news.firebaseio.com/v0/topstories.json` → `item/{id}.json`，官方 Firebase API，直连 200（单请求 ~7s，详情 6 线程并行） | **采用**，官方 API 无爬虫 |
| HelloGitHub | `https://api.hellogithub.com/v1/periodical/volume/`（不带 num = 最新刊，128 期），官方 API，直连 200；GitHub 热门项目精选 ≈ GitHub Trending 的人编校对版 | **采用**，替代不可达的 GitHub Trending |
| V2EX | 官方 `https://www.v2ex.com/api/topics/hot.json` 服务器侧连接超时（8s 无响应） | 弃用（候选里最优先，但不可达） |
| GitHub Trending | 无官方 API；`api.github.com/search/repositories` 近似方案被网络环境劫持：所有 API 路径 301 回环（DNS 正确解析 140.82.116.3，但响应异常） | 弃用 |

恢复/扩展方法：`build_hot_external.py` 顶部 `_FETCHERS` 注册表加一行
`(key, 函数名, endpoint)` + 实现 `fetch_<key>(limit, fetched_at)` 函数即可，
缓存/降级/渲染逻辑零改动。源连通性变化不影响站点可用性（见 §3 降级）。

## 3. 缓存与降级（对标 imsyy/DailyHotApi 的缓存免责思路）

统一 fetch 契约：`{source, title, url, score, fetchedAt}`（详见
`docs/schemas/data-contracts.md` §5）。

```
refresh() 60 分钟缓存语义：
  读 data/hot-external.json.fetchedAt
  ├─ 距今 < 60min → 缓存命中，本轮构建零外呼（status='cache'）
  └─ 超时（或 CLI --force）→ 逐源拉取（两源独立 try）
       ├─ 源成功 → 新数据
       ├─ 源失败 → 沿用该源上次 items，标 stale=true + staleNote 免责说明
       └─ 无历史缓存 → 该源 items=[]，第 5 块显示占位提示
```

- 拉取失败**不拖垮构建**：refresh 内部按源吞异常；build_v2 5.3b 再包一层兜底
  （C5 铁律：榜单失败绝不影响整站发布）
- stale 状态在页面 note 明示："XX 暂不可达，当前展示上次缓存"（不假装实时）
- 产物原子写（tmp + os.replace，与 rank.json 同策略），部署快照自动覆盖本文件

## 4. 数据流与涉及文件

```
build_v2.py (5.3b 步)
  ├─ build_hot_external.refresh()  → data/hot-external.json（60min 缓存 + stale）
  │     └─ board: {key,title,subtitle,limit,note,items[]}（rank 契约投影）
  ├─ load_board() → 注入 rank_payloads["hot-external"]（rank.json 保持四榜不变，F5 契约）
  ├─ render.py → rank_render.render_rank_pane() 原样多渲染一个 section+tab（零特判）
  └─ tools/precompress_gzip.py → 生成 data/hot-external.json.gz
web/rank.js
  └─ DATA_URLS 路由表：ensureBoard('hot-external') 兜底拉 hot-external.json 取 .board
     （服务端预渲染是主路径，此分支仅在 section 缺失时触发）
```

改动清单（2026-11-30，均有 `.bak-f3-20261130-011213` 备份）：

| 文件 | 变更 |
|---|---|
| `build_hot_external.py` | 新增：外部源拉取 / 60min 缓存 / stale 降级 / board 投影（可独立 CLI） |
| `build_v2.py` | 5.3b 步：refresh + 注入第 5 块（rank.json 写盘之后、ctx 组装之前，四榜契约不受影响） |
| `tools/precompress_gzip.py` | DATA_INCLUDE 追加 `hot-external.json` |
| `web/rank.js` | 新增 DATA_URLS 按榜路由 + absorb() 归一化（rank.json 路径行为不变） |
| `docs/schemas/data-contracts.md` | 追加 §5 外部热点契约（§1 加第 5 块指针注） |
| `docs/features/hot-external.md` | 本文档 |

不改动：`tools/rank_render.py`（payload 注入即复用）、`tools/rank_engine.py`、
`web/rank_config.json`（四榜配置不含外部源）、`data/rank.json` 契约、nginx、构建锁。

## 5. 验证方法

```bash
# 手动刷新（绕过构建）
python3 /opt/aihot-v2/build_hot_external.py --force

# 全量构建（锁 + 部署保险 + QA 自动跑）
systemctl start aihot-v2-build.service

# 第 5 块渲染检查
grep -c 'data-rank-board' /var/www/aihot-v2/index.html          # 4 榜 20 → 5 榜 30
grep -o 'id="rank-hot-external"' /var/www/aihot-v2/index.html   # 应存在
python3 -c "import json;d=json.load(open('/var/www/aihot-v2/data/hot-external.json'));print(d['fetchedAt'],d['stale'],len(d['board']['items']))"

# 部署保险 smoke（K1/K2/K3 同源阈值）
python3 /opt/aihot-v2/ops/bin/deploy_guard.py smoke
```

QA 门禁影响面：K1（catSecs）无关；K2（AIHOT_RANK 内联=0）无关（第 5 块走服务端
DOM，无内联 JSON）；K3（data-rank-board≥20）30 ≥ 20 通过；全量 QA B1b（推荐榜
挂载 items≥5）通过；E1 只抽查站内链接，新外链不参与可达性断言。

## 6. 风险与回滚

- **外部源全部失效**：第 5 块显示占位/上次缓存（stale 免责），四榜与整站不受影响
- **构建耗时**：缓存命中零外呼；超时轮 +约 10~15s（HN 慢源），远小于 300s 预算
- **回滚**：
  ```bash
  cp -a /opt/aihot-v2/build_v2.py.bak-f3-20261130-011213 /opt/aihot-v2/build_v2.py
  cp -a /opt/aihot-v2/web/rank.js.bak-f3-20261130-011213 /opt/aihot-v2/web/rank.js
  cp -a /opt/aihot-v2/tools/precompress_gzip.py.bak-f3-20261130-011213 /opt/aihot-v2/tools/precompress_gzip.py
  cp -a /opt/aihot-v2/docs/schemas/data-contracts.md.bak-f3-20261130-011213 /opt/aihot-v2/docs/schemas/data-contracts.md
  rm -f /opt/aihot-v2/build_hot_external.py /opt/aihot-v2/docs/features/hot-external.md
  systemctl start aihot-v2-build.service   # 重建后 hot-external.json 残留无害（无消费端）
  ```
  注：build_v2.py 回滚会同时回退其他会话（R1 锁等）在备份点之后的改动，回滚前
  先 diff 确认；外部热点相关代码全部集中在标注 `5.3b` 的独立代码块内，可按块摘除。
