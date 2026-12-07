# #14 render.py 拆模块 —— 开工侦察（2026-11-30，下一窗口可直接执行）

## 现状
`build_v2/render.py` 92,860B / 1300 行 / 仅 8 个顶层函数：

| 函数 | 行区间 | 规模 |
|---|---|---|
| _classify_summary / _rich_desc | 17-47 | 私有助手 |
| **render_diy_hero** | **48-540** | **493 行（DIY 渲染主体）** |
| **render_diy_all** | **541-728** | **188 行** |
| section_inner | 729-737 | 9 行 |
| derive_day / classify_source_type / scan_special_reports | 738-末尾 | 小工具（tests/test_render.py 覆盖） |

## 建议第一刀：DIY 集群外置
render_diy_hero + render_diy_all ≈ **680 行（52%）** → `build_v2/render_diy.py`。

**已踩过的侦察坑**：块内引用的"依赖"用 regex 提取会严重过匹配——DIY 卡片模板字符串里含大量大写词（文章标题/项目名），会被误认为模块级标识符。**下一窗口必须用 `ast` 模块做依赖建模**（Name 节点 vs 常量字符串区分）。

## 执行清单（下一窗口）
1. `python3 -c "import ast"` 对 48-728 行做 Name/Attribute 依赖建模 → 得出真实外部依赖清单
2. 新建 `build_v2/render_diy.py`：两函数 + 精确 import（预期来源：renderers 的 esc/_link_attrs/render_card 系列、taxonomy.classify_content、build_v2.parse、模块常量 DIY_ARTICLES/DIY_APP_* 等）
3. render.py 留 re-export：`from build_v2.render_diy import render_diy_hero, render_diy_all`（全部消费方零改动）
4. 回归：40 单测 → 39 项门禁 → `systemctl start aihot-v2-build.service` 全量构建（flock+guard 自动兜底）→ 构建耗时对比（基线 43-111s）
5. 备份：render.py.bak-split-<ts>；回滚 = cp 回 + 删新模块

## 剩余刀位（首刀验证后）
- 剩余 620 行 = 卡片渲染（render_card 系在 renderers.py？本文件的 render_day_group/render_flat_grid/render_block 系）+ 小工具。第二刀按同法。
