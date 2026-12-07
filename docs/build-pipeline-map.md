# aihot-v2 构建管道地图（A2 架构治理审计 · 2026-11-29）

> 审计基线：git HEAD = d88a5c5，审计时工作区有 15 个未提交变更（另见漂移分诊）。
> 方法：读脚本头部 + git log + 在 build_v2/ 与 systemd/cron 中 grep 同名引用；未运行任何构建。

## 1. 调度层（谁在跑构建）

| 单元 / 入口 | 触发 | 命令 | 状态 |
|---|---|---|---|
| aihot-v2-build.timer | 每日 00:05 | `aihot-v2-build.service` | 活 |
| ├ ExecStartPre | 构建前 | `python3 hwtm/ensure_diy_entry.py` | **活·⚠️ 未入库（漂移）** |
| ├ ExecStart | 构建 | `python3 /opt/aihot-v2/build_v2.py` | 活（构建入口） |
| └ ExecStartPost | 构建后 | `systemctl start aihot-v2-qa-audit.service` | 活 |
| aihot-theme-inject.timer | 每 5 分钟 | `python3 patch_subpages_theme.py /var/www/aihot-v2` | 活 |
| aihot-v2-build-stats.timer | 每日 00:10 | `python3 build_stats.py` → `/var/www/aihot-v2/data/stats.json` | 活 |
| aihot-v2-build-search.timer | 每日 00:13 | `python3 build_search_index.py` | 活 |
| aihot-v2-parse-log.timer | 每日 23:45 | `aihot-v2-parse-log.service`（nginx 日志解析） | 活 |
| aihot-daily-check.timer | 每日 00:10 | `daily_check.py` | 活 |
| cron 00:10 | 每日 | `python3 tools/diy_stats.py --yesterday` → `stats/*.json` | **活·⚠️ 脚本未入库** |
| strata-card-watchdog.service | timer | `_strata/watchdog.sh`（STRATA 卡片被构建覆盖后重插） | **活·⚠️ 未入库** |

## 2. build_v2.py 主管线（步骤序号来自源码注释）

```
输入: /var/www/aihot-daily (upstream HTML) + PostgreSQL soulquad
输出: /var/www/aihot-v2/  (HTML + data/search-index.json + sitemap.xml + *.gz + health)

build_v2.py
├─ import taxonomy.py            # 分类（CATEGORIES/CAT_MAP/classify_content）
├─ import renderers.py           # 渲染层（T7 从 build_v2.py 拆出）
├─ import rank_engine (tools/)   # 排序权重
├─ from build_v2 import parse / assets / db(pg_ingest) / render / config / logutil
│   └─ build_v2/render.py 内含 DIY_APP_CATS / DIY_ARTICLES / APP_ICONS（DIY 专栏数据）
├─ 步骤 6.5  from build_v2.ai_apps import render_page, write_json   # AI 应用全景目录 /web/ai-apps.html
├─ 步骤 6.x  subprocess → build_search_index.py                     # 搜索索引（v23 压缩键格式）
├─ 步骤 7    import seo_fixup; seo_fixup.run(OUT_DIR)               # canonical/og/JSON-LD/sitemap+priority
├─ 步骤 7.5  subprocess → patch_related.py                          # 文章页「同主题推荐」静态注入
├─ 步骤 7.6  subprocess → topics_pages.py + section_pages.py        # 6 议题专题 + 12 主题归档页
├─ 步骤 8    import precompress_gzip (tools/)                       # .gz 预压缩（nginx gzip_static）
└─ _write_health → build-reports/health.json
```

 QA 对应（aihot-v2-qa-audit.service，每次构建后触发）：
 `_qa/qa_full_audit.js` → `_qa/qa_visual_baseline.js --check` → `_qa/gen_report_html.py` → `_qa/notify_qa_result.py`；日志 `/var/log/aihot-v2-qa.log`。

## 3. patch_*.py 与争议文件判定表

| 文件 | 判定 | 依据 |
|---|---|---|
| **patch_subpages_theme.py** | **活（管线外）** | aihot-theme-inject.service ExecStart 直接执行；最近提交 33d124a（2026-11+）仍在演进 |
| **patch_related.py** | **活（管线内）** | build_v2.py 步骤 7.5（L1118-1133）subprocess 调用；其 `.bak-gov-20261110` 为备份 |
| **patch_sitemap_priority.py** | **已合入 → 可归档** | 一次性 patch（改 seo_fixup.py 加 `_priority`）；grep seo_fixup.py 命中 2 处 `_priority`，效果已在 |
| **patch_archive_lazy.py** | **已合入 → 可归档** | 一次性 patch（2026-10-20 改 renderers.py 归档 pane 懒加载）；renderers.py 含 `v2-archive-tpl`/`data-pane="archive"` 3 处 |
| **patch_js_archive.py** | **已合入 → 可归档** | 一次性 patch（改 web/aihot-v2.js）；`mountArchivePane`/`archiveMounted` 命中 4 处 |
| **patch_e2e_a.py** | **已合入 → 可归档** | 一次性 patch（改 _qa/qa_buttons_e2e.js 断言 5→6）；「6 个 seg-btn」命中 |
| **patch_qa_c4.py** | **已合入 → 可归档** | 一次性 patch（改 _qa/qa_full_audit.js 分页判据 lazy-aware）；showCat/lazy 命中 |
| **根级 ai_apps.py** | **孤儿副本 → 可归档** | 全仓无 `import ai_apps`；build_v2.py L1045 `from build_v2.ai_apps import …`；tests/test_ai_apps.py 只测包版（964 行）＞根版（628 行）。d88a5c5 刚补入库（可随时从 git 历史找回） |
| **renderers.py** | **活** | build_v2.py L100 `from renderers import …`；git log 近期仍有提交 |
| **section_pages.py** | **活** | build_v2.py 步骤 7.6 subprocess 循环调用（L1148） |
| **seo_fixup.py** | **活** | build_v2.py 步骤 7 `import seo_fixup`（L1109-1110） |
| topics_pages.py | 活 | 同上（步骤 7.6） |
| insert-card.py | **一次性辅助 → 可归档** | 往 build_v2/render.py DIY_ARTICLES 插 Loom 条目（幂等+备份）；效果已体现在 render.py 未提交 diff 中 |
| taxonomy.py / build_stats.py / build_search_index.py / daily_check.py / topics.py / topic_classify.py / validate_v2.py / sync_subpages.py / index_items.py / gen_topic_docs.py / gen_arch_titles.py / style_audit.py / update_pc_upgrade_ledger.py / rank_config.json | 活或被管线/工具引用（index_items.py 是 4 个消费端共享的索引展开库） | 不动 |

## 4. 归档决策（2026-11-29 执行，见 _archive_20261129/MANIFEST.md）

- 移入 `/opt/aihot-v2/_archive_20261129/`：5 个已合入的一次性 patch + 根级 ai_apps.py 孤儿副本 + insert-card.py + 根目录 32 个 `*.bak-*`（gitignore 已声明不入仓，纯磁盘垃圾）。
- **不动**：patch_subpages_theme.py / patch_related.py（活）；`build_v2/` 内约 90 个 `render.py.bak-*`（建议下一批次归档，本轮因并行构建 agent 独占 build_v2/ 而保守不动）；`mp-20261013-ai-cert-tax-3600.html`（tracked 源码资产）。

## 5. 已识别技术债（后续建议）

1. **hwtm/ensure_diy_entry.py、tools/diy_stats.py、_strata/ 未入库但被 systemd/cron 引用** —— 生产关键路径零版本控制，最高优先级提交。
2. **双份 ai_apps 模块**已收敛为 build_v2/ai_apps.py；根级副本本轮归档。
3. `patch_subpages_theme.py`（85KB）与 `build_v2/render.py`（64KB）双巨石：注入层逻辑（主题层/GRIDFIX/FAB）与构建渲染耦合在两个超大文件，建议长期拆分。
4. `.bak-时间戳` 手工备份文化：全仓 120+ 个 .bak 文件（含 build_v2/ 内 90 个）。git 已是历史记录，建议以「先 commit 再改」替代「先 cp 再改」，存量分批归档。
5. nginx `/etc/nginx/conf.d/` 有 6 个 `.bak` conf + 1 个 `.pre` 变体（清单见 MANIFEST.md 附录），本轮按指令未动。
