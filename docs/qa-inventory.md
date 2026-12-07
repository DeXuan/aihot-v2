# _qa 资产索引（A2 架构治理 · 2026-11-29）

> 口径：`_qa/` 根级 132 个 .py/.js + 2 个 .mjs = **134 个脚本**；另 `attic/` 39 项（含 _bak_20261017/ 子目录）、资产子目录 shots/ visual_baseline/ shells/。
> 抽查验证：qa_full_audit.js / qa_visual_baseline.js / scan_deadlinks.py / agg_td.js / e2e_shells.mjs 头部注释确认用途。
> 状态定义：**活**=被 systemd/构建流程引用；**库**=被其他脚本 require 的公共件；**工具**=通用可复用（建议保留）；**回归**=近期（11 月）E2E，与在营功能对应；**一次性**=针对特定 issue 的验收/调试探针（历史）；**报告**=运行产物快照。

## 统计摘要

| 状态 | 数量 | 说明 |
|---|---|---|
| 活（systemd 引用） | 4 | qa-audit 服务链 |
| 公共库 | 1 | cdp_util.js |
| 可复用工具/扫描 | 17 | 全站扫描、性能、截图、报告 |
| 近期回归 E2E（11月） | 34 | 与在营功能（主题层/WEAVE/聚合壳/token-dash 等）对应 |
| 一次性验收/调试（10月） | 62 | verify_/chk_/diag_/probe_/recon_/sandbox_ 等 |
| 报告快照 *.json(+1 md) | 16 | 运行产物，其中 visual_baseline_report.json 为在用基线（tracked） |
| 备份 .bak | 2 | qa_buttons_e2e.js.bak / qa_full_audit.js.bak（20261020） |
| attic/ | 39 | 已归档历史 |

## 1. 活（aihot-v2-qa-audit.service：ExecStart + ExecStartPost）

| 脚本 | 用途 |
|---|---|
| qa_full_audit.js | 全站全面自动化审计（7 大类 50+ 判据；11-18 仍在更新） |
| qa_visual_baseline.js | 视觉回归基线（自写 pixel diff，零第三方依赖） |
| gen_report_html.py | QA 结果生成 HTML 报告 |
| notify_qa_result.py | QA 结果通知 |

## 2. 公共库（被 20+ 脚本 require，不可单独归档）

| 脚本 | 用途 |
|---|---|
| cdp_util.js | 零第三方依赖的 Chrome DevTools Protocol 客户端封装 |

## 3. 可复用工具（建议保留）

| 脚本 | 日期 | 用途 |
|---|---|---|
| scan_deadlinks.py | 11-12 | 全站内链死链扫描（#475 衍生） |
| scan_topic_links.py | 11-12 | 专题链接扫描 |
| scan_d11_staleness.py | 11-12 | 双11专题时效性扫描 |
| verify_topic_links_http.py | 11-12 | 专题链接 HTTP 级验证 |
| audit_orphan_cards.py | 10-13 | 孤立卡片审计（结构性页面除外） |
| diag_orphan.py | 10-13 | 孤立内容诊断 |
| gen_report_md.py | 10-10 | QA 结果 Markdown 报告生成 |
| perf_baseline.js | 10-17 | 性能基线采集 |
| perf_body_search.js | 11-16 | 正文搜索性能验证 |
| perf_slow.js / perf_verify.js | 10-17 | 慢路径定位 / 性能修复验证 |
| audit_all_pages.js | 10-20 | 全站逐页移动端审计（360px+深色），通用审计器 |
| audit_mobile_theme.js | 10-19 | 移动端与主题样式全量只读审计 |
| audit_contrast.js | 10-13 | 对比度审计 |
| qa_iphone.js | 10-12 | iPhone 16 Pro Max 视口审计 |
| qa_white_flash.js | 10-16 | 移动端深色白闪修复实测 |
| shot_themes.js | 11-02 | 8 套主题（4 风格×2 明暗）首页截图 → docs/theme-screenshots/ |
| qa_metro3d.mjs | 11-11 | metro3d 三维地铁应用 QA |
| e2e_shells.mjs | 11-11 | 3 个聚合壳 E2E（逐 tab 实测 iframe 内容） |

## 4. 近期回归 E2E（2026-11，对应在营功能，保留或随功能下线再归档）

| 脚本 | 日期 | 用途 |
|---|---|---|
| e2e_theme.js | 11-12 | F 组：#351-353 主题令牌层（8 套）实测 |
| diag_theme.js | 11-02 | 主题令牌层诊断 |
| chk_ttag.js | 11-12 | ttag 检查 |
| e2e_bookmarks.js | 11-02 | #509 收藏页悬停风格浏览器实测 |
| e2e_diy_mobile.js | 11-02 | #510 DIY 专栏移动端显示实测 |
| e2e_engines.js / _e2e_engines.js | 11-02 | I/D/E 组三份共享引擎浏览器加载+函数调用实测 |
| e2e_groupB_shengling.js | 11-02 | B 组 shengling 壳 tab 收敛 E2E |
| e2e_mobile5w.js | 11-02 | #508 移动端五种宽度排版 |
| e2e_token_dash.js | 11-11 | token-dashboard 压缩改造 E2E |
| e2e_topic_filter.js | 11-16 | 主题筛选 E2E |
| _e2e_agg_new_sources.js | 11-03 | WEAVE/PRISM 聚合器 4 新源接入验证 |
| _e2e_agora_fn.js | 11-03 | AGORA 功能回归 |
| _e2e_p0_honest.js / _e2e_p0_regress.js | 11-03 | P0 诚实性验证 / 修复回归 |
| _e2e_prism_ui_render.js | 11-03 | PRISM UI 渲染验证 |
| _e2e_thread_actions.js / _click.js / _responsive.js | 11-03 | WEAVE v1.2.0 线索操作三连测 |
| _e2e_version_render.js | 11-03 | 版本号渲染+截图 |
| _e2e_weave_detectors.js / _detectors2.js | 11-03 | WEAVE 12 检测器验证 |
| _e2e_weave_ui_render.js | 11-03 | WEAVE 新线索 UI 渲染 |
| _probe_agora_empty.js | 11-03 | AGORA 空框架逐路由探测 |
| probe_appearance_accept.js | 11-12 | #476 外观入口验收探针 |
| probe_head_appearance.js | 11-12 | #476 实施前基线探针 |
| probe_drawer_p0.js | 11-16 | P0-1/P0-3 抽屉实测 |
| verify_c3.js | 11-16 | 搜索分类筛选（C3）验证 |
| qa_buttons_e2e.js | 11-12 | 首页全按钮功能 E2E（#458，v3 修正版） |
| qa_forge_full.js | 11-10 | forge 应用全量 QA |
| topic-filter.js | 11-16 | 主题筛选行为验证 |
| _shot_td.js / _td_struct_e2e.js | 11-11 | token-dashboard 截图 / 结构 E2E |
| agg_td.js | 10-13 | token-dashboard 聚合检查 |

## 5. 一次性历史（验收/调试探针，对应 10 月中下旬 issue 攻坚，建议下一批归档 attic）

> ✅ **已归档（2026-11-30）**：75 项移入 `attic/`（MANIFEST-batch2），全部通过引用交叉检查（零引用）。探针 5/7 基线在 SRE 观测（见 RUNBOOK 7.10）。

verify 批（验收后已成历史）：verify_456 / verify_460_3 / verify_460_5 / verify_460_6 / verify_460_7 / verify_464 / verify_466 / verify_467 / verify_a1 / verify_b4 / verify_f1 / verify_f2 / verify_f2_batch / verify_f3 / verify_f4 / verify_nav5 / verify_related / verify_section_pages / verify_topics_pages / verify_theme_new_ui（20 个，10-17~10-19）

chk 批（newtab/GridFix/热区攻坚）：chk_chips / chk_chips2 / chk_chips3 / chk_chips4 / chk_console / chk_csp / chk_ctx / chk_d11_linkage / chk_exec / chk_gf2 / chk_gf_run / chk_grid_cols / chk_grid_cols2 / chk_timing / chk_newtab / chk_newtab_art / chk_newtab_art2 / chk_newtab_art3 / chk_newtab_diag / chk_newtab_final / chk_newtab_live / chk_newtab_real / chk_newtab_vis / chk_newtab_vis2 / chk_newtab_vis3 / chk_newtab_vis4 / chk_newtab_vis5（27 个，10-20~10-21）

diag 批：diag_452_455 / diag_460_7b / diag_460_7c / diag_462 / diag_462b / diag_462c / diag_bg_causes / diag_f2 / diag_new2 / diag_overs_chain / diag_small / diag_ui_issues（12 个，10-17~10-20）

其余一次性：audit_460_4（#460-4 字号验收）/ audit_pages（10-13 逐页审计初版，被 audit_all_pages.js 取代）/ analyze_ia.js（IA 结构采集）/ p40 / pbg / pbg2 / pbg3 / psrch（10-20 ORIGIN 探针）/ probe_tiny_small / probe_vis（10-19/20）/ recon_460_6 / recon_460_7（10-18 热区侦察）/ sandbox_rules / sandbox_rules2 / sandbox_rt / sandbox_gridfix2（10-20 注入规则沙箱）/ test_pager（10-16 分页初测）

## 6. 报告快照（*.json 运行产物）

visual_baseline_report.json（**在用视觉基线，tracked，随构建更新**）；audit_all_pages_report.json、audit_mobile_theme_report.json、qa_buttons_e2e_report.json(.md)、diag_bg_causes.json、diag_small.json、verify_464/466/467/a1/b4/c3/f1/f2/f2_batch/f3/f4/nav5/related/section_pages/topics_pages _report.json（一次性报告）。

## 7. 备份与 attic

- qa_buttons_e2e.js.bak-20261020-1750、qa_full_audit.js.bak-20261020-1745：备份，可归档。
- attic/（39 项）：dbg_*/probe_*/pfl_*/pfl2-6/pm2/pp/ve/vt/chk2/chk_new/_fix_arch_titles/_patch_n8/_trace2/build_v2_trace2/qa_td_external（token-dashboard 外部回归，gitignore 注释提及）及 _bak_20261017/ 子目录 —— 前人已归档，保持原样。
- 资产目录：shots/（截图）、visual_baseline/（基线图）、shells/（壳测试夹具）—— 保留。
