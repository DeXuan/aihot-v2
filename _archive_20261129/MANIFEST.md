# _archive_20261129 归档清单（A2 架构治理 · 2026-11-29）

> 归档 = 可逆移动（mv），未删除任何文件。恢复方式：按「原路径」列 mv 回去即可。
> tracked 文件（patch_*.py、ai_apps.py）在 git 历史中另有副本（如 d88a5c5），双保险。

## A. 一次性 patch 脚本（效果已合入目标文件，grep 验证命中）

| 原路径 | 归档至 | 判定依据 |
|---|---|---|
| /opt/aihot-v2/patch_sitemap_priority.py | root/ | 一次性改 seo_fixup.py 加 `_priority`；seo_fixup.py 已含 `_priority`（2 处命中） |
| /opt/aihot-v2/patch_archive_lazy.py | root/ | 一次性改 renderers.py 归档懒加载；renderers.py 已含 `v2-archive-tpl`（3 处命中） |
| /opt/aihot-v2/patch_js_archive.py | root/ | 一次性改 web/aihot-v2.js；`mountArchivePane` 已存在（4 处命中） |
| /opt/aihot-v2/patch_e2e_a.py | root/ | 一次性改 _qa/qa_buttons_e2e.js 断言；「6 个 seg-btn」已存在 |
| /opt/aihot-v2/patch_qa_c4.py | root/ | 一次性改 _qa/qa_full_audit.js 分页判据；showCat lazy-aware 逻辑已存在 |

## B. 孤儿/一次性文件

| 原路径 | 归档至 | 判定依据 |
|---|---|---|
| /opt/aihot-v2/ai_apps.py | root/ | 根级孤儿副本（628 行旧版）；全仓无 import 引用；活版为 build_v2/ai_apps.py（964 行，build_v2.py L1045 引用 + tests/test_ai_apps.py 覆盖）。git 历史 d88a5c5 可找回 |
| /opt/aihot-v2/insert-card.py | root/ | 一次性注册脚本（往 render.py DIY_ARTICLES 插 Loom 条目，幂等）；效果已在 render.py 工作区 diff 中 |

## C. 根目录散落备份（*.bak-*，gitignore 已声明不入仓，共 33 个）

原路径均在 /opt/aihot-v2/，归档至 root/：
- build_v2.py.bak-20261021-145703、build_v2.py.bak-20261031-arch-lazy、build_v2.py.bak-76（3）
- build_search_index.py.bak-20261020、build_search_index.py.bak-tagconv（2）
- patch_related.py.bak-gov-20261110（1）
- patch_subpages_theme.py.bak-*（12 个：20261019/20261020×5/20261021-newtab×2/20261022-layerhead/fab-aria-20261102-112943/games-20261108）
- renderers.py.bak-*（7 个：subnav/arch-lazy/chip/chip2/tfnav/tford/tjs）
- section_pages.py.bak-20261020-170000（1）
- seo_fixup.py.bak-*（4 个：20261020-170000/metasync/suffix/titlefix）
- sync_subpages.py.bak-20261026-tplexclude（1）
- taxonomy.py.bak-20261019-xianyu（1）
- topics.py.bak-short、topics.py.bak-topicstbl（2）

## D. docroot 散落备份（移至 /var/www/aihot-v2/_archive_20261129/）

| 原路径 | 归档至 | 判定依据 |
|---|---|---|
| /var/www/aihot-v2/404.html.bak-20261118 | （本目录） | nginx `location ~ (\.bak\|...)` 拦截 + if+return 双保险，curl 实测 HTTP 404；正式 404.html 在用 |
| /var/www/aihot-v2/loom.bak-20261119-123639/ | （本目录） | loom 应用整目录备份；URL 含 .bak 子串被 nginx 拦截 |
| /var/www/aihot-v2/loom.bak-20261119-124403/ | （本目录） | 同上 |
| /var/www/aihot-v2/loom.bak-20261119-144251/ | （本目录） | 同上 |
| /var/www/aihot-v2/loom.bak-20261119-183947/ | （本目录） | 同上 |

## E. 列清单未动（按指令保留）

**/etc/nginx/conf.d/（禁改 nginx）：**
- aihot-v2.conf.bak-ft-20261123-172726
- aihot-v2.conf.bak-life-sim-20261127-090849
- aihot-v2.conf.bak-pre-vbapi-20261118
- aihot-v2.conf.bak-rift-20261129-142845
- aihot-daily.conf.bak.1795666552
- aihot-daily.conf.bak-pre-hsts-20261116
- aihot-v2.conf.pre-shell-frame（.pre 变体，额外发现）

**仓库（不属于本轮范围 / 并行 agent 独占）：**
- build_v2/ 内约 90 个 render.py.bak-*、assets.py.bak-*、diy_classify.json.bak-*（建议下一批次归档）
- /var/www/aihot-v2/mp-20261112-food-baking.html（今日 18:05 新文件，非 .bak，疑似并行任务产物）
- /opt/aihot-v2/mp-20261013-ai-cert-tax-3600.html（tracked 源码资产）
- _archive_20261021/、_archive_old_favicon/（历史归档先例，保持原样）
