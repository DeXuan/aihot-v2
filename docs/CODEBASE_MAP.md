# 代码地图（2026-11-18）

> 目的：这个仓库有 686 个文件、23k 行 Python，其中约一半是**归档/历史**代码。
> 新人和未来的自己最容易犯的错是改错文件。本表明确划分「活跃」与「归档」。

## 一、活跃代码（改动前必读）

### 1.1 构建入口

| 文件 | 行数 | 职责 |
|---|---|---|
| `build_v2.py` | ~1180 | **唯一构建入口**。编排 1 解析上游 → 5 渲染 → 5.7 原子写 → 6.6 目录页 → 6.7 索引 → 7 SEO → 7.5 推荐 → 7.6 聚合页 → 8 gzip，并写 `build-reports/health.json` |
| `build_v2/` | — | 构建子模块：`render.py`（首页模板与 DIY 分类）、`ai_apps.py`（AI 应用全景目录）、`parse.py`（上游解析）、`config.py`（PG/配置降级链）、`assets.py`（静态资产同步）、`logutil.py` |
| `renderers.py` | 972 | 首页模板渲染（页脚、卡片、区块） |
| `taxonomy.py` | 517 | 分类体系（单值分类规则） |

### 1.2 构建期独立脚本（由 build_v2 以 subprocess 调用）

| 脚本 | 作用 | 调用位置 |
|---|---|---|
| `build_search_index.py` | 生成 `data/search-index.json`（压缩键） | 6.7 步 |
| `patch_related.py` | 文章页「同主题推荐」注入 | 7.5 步 |
| `topics_pages.py` | 6 个议题专题页 | 7.6 步 |
| `section_pages.py` | 12 个主题归档页 | 7.6 步 |
| `topic_classify.py` | 单值主专题分类规则 | 被上面两者 import |
| `patch_subpages_theme.py` | 子页主题层注入（topbar/FAB/进度条） | 定时任务 + 构建后 |
| `seo_fixup.py` | canonical/og/JSON-LD/sitemap | 7 步 |
| `index_items.py` | 索引压缩键的 Python 消费端 | 被 4 个脚本 import |

### 1.3 工具与测试

| 路径 | 作用 |
|---|---|
| `tools/` | `rank_builder.py` / `rank_engine.py` / `precompress_gzip.py` / `gen_theme_layer.py` / `parse_access_log.py` |
| `tests/` | **单元测试**（21 用例，`python3 -m unittest discover -s tests`） |
| `_qa/` | 集成巡检（35 项 CDP 审计 + 5 项视觉基线），**不是**单元测试 |
| `web/` | 前端静态资源（css/js/部分 html），入仓 |
| `docs/` | 设计文档 |
| `deploy/` | 部署脚本与基线 |
| `migrations/` | PG 迁移 SQL |
| `/var/www/aihot-v2/` | **产物目录**（不在仓库），由构建写入 |

### 1.4 新增一个 AI 应用要改哪里

1. `build_v2/render.py` 的 `DIY_ARTICLES` 加一条（`chip` / `name` / `url` / `desc` / `priority`）
2. 若是 `chip="AI应用"`：还要在 `DIY_APP_CATS` 的对应分类里加 URL
3. 全景目录会自动纳入 `AI互动` chip 的应用；`AI应用` 需在 `build_v2/ai_apps.py` 的 `CATS` 里补
4. 装页面到 `/var/www/aihot-v2/<name>/index.html`，跑构建

## 二、归档代码（**不要改，不要引用**）

| 路径 | 规模 | 说明 |
|---|---|---|
| `_archive_20261021/` | 240 文件 | 2026-10-21 的历史版本快照 |
| `_qa/attic/` | 43 文件 | 旧版 QA 脚本与 `build_v2` 历史副本 |
| `_metro3d/src/` | 56 文件 | metro3d 独立子项目源码（有独立构建） |
| `vb-board-refresh/` | 2 文件 | 并发会话的 vb-board 数据刷新脚本（未跟踪） |
| `/opt/aihot-v2/*.bak*` | 87 个 | 服务器上的脚本备份（不进仓） |

**判据**：文件名含 `.bak`、目录名含 `attic`/`archive`、或不在 §1 表内 → 归档。

## 三、数据流（单向，禁止反向写）

```
上游 /var/www/aihot-daily（只读）
   └→ build_v2.py 解析
        ├→ PG aihot.news_item（best-effort）
        ├→ /var/www/aihot-v2/index.html（原子写）
        ├→ data/search-index.json → 搜索
        ├→ topics/section 页（读索引）
        └→ data/ai-apps.json（目录导出）
```

## 四、构建产物与健康度

- `build-reports/health.json`：最近一次构建的分阶段耗时 / 产物体积 / 告警数
- `build-reports/health-history.jsonl`：最近 60 次（趋势用）
- `build-reports/cat-report.json`：分类守恒断言报表

**看构建是否健康**：先看 `health.json` 的 `warnings` 与 `total_seconds`，再看 QA 35 项。
