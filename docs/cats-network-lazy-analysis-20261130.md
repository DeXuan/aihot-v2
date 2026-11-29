# cats 面板体积分析：DOM 懒渲染已完备，下一杠杆是 JSON 网络级重构（2026-11-30）

## 实测（当前 index.html 1.57MB / 287KB gz）

| 分类 | raw | gz | lazy |
|---|---|---|---|
| tools | 495KB | 94KB | 1 |
| insight | 214KB | 50KB | 1 |
| research | 128KB | 29KB | 1 |
| travel | 45KB | 9KB | 1 |
| shopping | 22KB | 5KB | 1 |
| news | 19KB | 4KB | 0 |
| industry | 0KB | 0KB | — |

**核心发现**：`render_cat_pane(lazy=True)` 已全类启用（2026-10-17/20 两轮：`<template>` + render_card_lite 轻量卡 + showCat 克隆，first-paint DOM 节点 -98%）。**DOM 级懒渲染没有剩余收益**——template HTML 仍计入传输体积，这是设计使然（翻页零请求）。

## 下一杠杆：网络级重构（范围评估）

把 `<template>` 里的卡片 HTML 换成 JSON 数据（`data/cats.json`），showCat 改为客户端从 JSON 构建卡片。预期：index.html gz 287KB → ~150KB（-48%）。

**代价（为何是独立项目而非小补丁）**：
- render_card / render_card_lite 两套卡片渲染迁到客户端模板（安全铁律：textContent 渲染需重写）
- showCat 克隆逻辑 → JSON 渲染逻辑（分页/subnav 锚点/锚点 id 约定联动）
- 历史包袱区：#455、#A 两轮修复注释均在，回归面大
- 建议以 research（128KB）单分类先行试点，验证后再推广

## 结论
「cats 懒渲染」作为优化项**已关闭**（早已实现）。后续若做，按上述范围立项为「cats 网络级重构」。

## 2026-11-30 增补：成本/收益量化否决（第二层侦察）

- render_card_lite 已是 150B/张（#455 完成），无进一步压缩空间
- JSON 化重算：page-2+ 模板 ~490KB raw → 数据 ~250KB，gz 级节省仅 **60-90KB**
- 流量基线：47 IP/天 → 每日节省 ~3.5MB
- **裁决：手术风险（#455 战斗-tested 翻页链回归）≫ 收益，项目正式关闭**
- 重启条件：日均 IP > 500 或移动端占比 > 60% 时重新评估

## 2026-11-30 增补二：#12 mp 共享 CSS 的实现点已定位（侦察完成，待协调实施）

- 20/20 页采样：3 个 style 块跨页字节级全同（32KB + 4.6KB + 1.1KB = 38KB/页），仅文章专属块（5-10KB）各异
- **来源不是 build_v2**：32KB 块签名「隐藏 #themeToggle」= patch_subpages_theme.py 主题注入器产物（每 9 分钟 marker 幂等注入）
- **实现方案**（比路线图估的 5-8 天小一个量级）：注入器改为写一次 `/web/v2-theme-layer.css` + 注入 `<link>` 标签 + 清理正则剥离旧内联块 → 注入器每周期跑全量页 → **一个 9 分钟周期自动迁移全部 2944 页**
- 收益：服务器 -110MB raw；访客首 mp 页拉一次 ~9KB gz 后全站缓存
- **实施前置**：注入器正被并行会话活跃迭代（00:40 的 v2-related 注入即经此通道）——需与其协调后改造，避免注入内容互相覆盖
