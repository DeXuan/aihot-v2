# aihot-v2 DOM 契约（构建器 / CSS / JS 三方共同基准）

> 构建器 `build_v2.py` 负责产出符合本契约的 HTML；`aihot-v2.css` 与 `aihot-v2.js` 只依赖本契约中定义的类名与 data 属性。
> **禁止**在 CSS 中使用 `!important`（C6）；**禁止**在 JS 中使用 `innerHTML` 拼接外部数据（S5）。

## 1. 根元素与主题

```html
<html lang="zh-CN" data-theme="dark" data-theme-mode="auto" data-style="tech">
```
主题由**两个正交维度**决定，任何一方都不得依赖另一方：

| 维度 | 属性 | 取值 | 存储键 | 契约范围 |
|---|---|---|---|---|
| 明暗 | `data-theme` | `dark` \| `light` | `aihot_theme_v3`，读取链 **`aihot_theme_v3` → `aihot_theme_v2` → `aihot_theme_v1` → `ai-daily-theme` → `'auto'`** | 只切深浅 |
| 风格 | `data-style` | `tech` \| `minimal` \| `warm` \| `pro` | `aihot_style_v1`（单键，无读取链） | 配色/字体/圆角/阴影/密度/分类色 |

- `data-theme-mode`：`auto` | `dark` | `light`（用户选择；auto 跟随系统）
- ⚠️ **风格令牌选择器必须写全两个属性**：`html[data-style="X"][data-theme="Y"]`（0,2,1）。
  写成 `html[data-style="X"]`（0,1,1）会与 `html[data-theme="light"]` 同特异度，
  浅色模式下被深色令牌反向覆盖（实测必现）。
- ⚠️ **禁止在风格层覆盖布局令牌**：`--v2-maxw / --v2-col-w / --v2-block-gap /
  --v2-day-gap / --v2-hero-pad-t|b / --v2-main-pad-t / --v2-head-h / --v2-sum-lh /
  --v2-title-fs` 只在 `:root` 定义一次。密度（`--v2-gap` / `--v2-card-pad`）与字号层级
  （`--v2-h1-fs` / `--v2-h2-fs`）是唯一例外，且**只在 `@media(min-width:641px)` 内生效**。
  回归用例：`tests/test_themes.js` T8a/T8b/T8c。
- 调色板唯一数据源：`tools/gen_theme_layer.py`（含 192 项 WCAG 实测），
  产物写入 `aihot-v2.css` / `patch_subpages_theme.py` / `bookmarks.html` 三处，
  **禁止手改这三处的标记区间**。
- 详见 `docs/主题风格设计.md`。

## 2. 头部（单一 sticky 栏）

```html
<header class="v2-head" id="v2head">
  <div class="v2-head-inner">
    <a class="v2-brand" href="/web/">AI 每日晨报</a>
    <nav class="v2-seg" id="v2seg" role="tablist" aria-label="内容分区">
      <button class="v2-seg-btn is-on" role="tab" aria-selected="true"  data-pane="timeline">今日</button>
      <button class="v2-seg-btn"     role="tab" aria-selected="false" data-pane="archive">归档</button>
      <button class="v2-seg-btn"     role="tab" aria-selected="false" data-pane="more">更多</button>
    </nav>
    <div class="v2-head-tools">
      <span class="v2-upd" id="v2upd">--:--</span>
      <button class="v2-theme" id="v2theme" type="button" aria-label="切换主题">🌗</button>
    </div>
  </div>
  <div class="v2-subnav" id="v2subnav"></div>   <!-- JS 按 pane 注入锚点，高度 0 时隐藏 -->
</header>
```
- 整栏高度（含 subnav）**≤114px**
- `.v2-subnav` 内的锚点为 `<a class="v2-anchor" href="#sec-0">…</a>`，移动端横滑

## 3. Hero（≤280px）

```html
<section class="v2-hero">
  <div class="v2-hero-inner">
    <h1 class="v2-h1">AI 每日晨报</h1>
    <p class="v2-hero-sub">2026年9月21日 · 每日 AI 资讯简报</p>
    <div class="v2-stats">
      <div class="v2-stat"><b>4</b><span>今日要闻</span></div>
    </div>
  </div>
</section>
```

## 4. 主体与分区 pane

> 2026-10-09 信息架构重构后，一级导航从功能视角（今日/归档/更多）改为**内容视角**。

```html
<main class="v2-main">
  <div class="v2-pane" data-pane="server-diy"> …服务器 DIY 专栏… </div>
  <div class="v2-pane" data-pane="timeline">   …今日速览… </div>
  <div class="v2-pane" data-pane="cats">       …分类浏览（内含 5 个分类子 pane）… </div>
  <div class="v2-pane" data-pane="archive">    …全量归档… </div>
  <div class="v2-pane" data-pane="more">       …工具与签到 / 友情链接 / 专题报告… </div>
</main>
```

- 同一时刻仅一个 pane 有 `is-on`；JS 负责切换并持久化到 `sessionStorage('aihot_v2_pane')`
- 无 `is-on` 的 pane：`display:none`
- ⚠️ **`v2-pane` 有双语义**：一级分区用 `data-pane`，分类子 pane 用 `data-cat`
  （见 §4.1）。JS 选择器**必须限定属性**（`.v2-pane[data-pane]` /
  `.v2-pane[data-cat]`），用裸 `.v2-pane` 会互相误伤。

### 4.1 分类子 pane（`cats` 分区内部）

```html
<div class="v2-pane" id="cat-news"     data-cat="news">
<div class="v2-pane" id="cat-research" data-cat="research">
<div class="v2-pane" id="cat-insight"  data-cat="insight">
<div class="v2-pane" id="cat-tools"    data-cat="tools">
<div class="v2-pane" id="cat-industry" data-cat="industry">
```

- 分类树/前缀规则/排序的**单一数据源**是 `taxonomy.py`；`renderers.py` 只读它渲染
- 侧栏一级链接 `#cat-{key}`、二级链接 `#{cat}-{sub}`，**只渲染实际有内容的子类**
- 分类 pane 内可挂 `cat_extra` 附加模块（签到、友情链接、专题报告）——
  **凡是会与 `more` 分区重复渲染的模块，必须传 `idpfx` 避免重复 id**（见 §7）

## 5. 时间线（timeline pane）

```html
<div class="v2-timeline">
  <div class="v2-day">
    <div class="v2-day-head">
      <span class="v2-day-date">今天 · 9月21日</span>
      <span class="v2-day-cnt">4 条</span>
    </div>
    <div class="v2-cards">
      <article class="v2-card">
        <span class="v2-chip">模型发布/更新</span>
        <h3 class="v2-title"><a href="https://…" target="_blank" rel="noopener noreferrer">标题</a></h3>
        <p class="v2-sum">摘要（CSS 截断 2 行）</p>
        <div class="v2-meta">
          <span class="v2-src">信源名</span>
          <a class="v2-read" href="https://…" target="_blank" rel="noopener noreferrer">阅读原文 →</a>
        </div>
      </article>
    </div>
  </div>
</div>
```
- `archive` pane 复用同一 `.v2-timeline` / `.v2-day` 结构，仅 `v2-day` 数量更多
- 旧日分组（索引 ≥3）加 `data-lazy="1"`，JS 用 IntersectionObserver 挂载

## 6. 更多 pane（区块）

```html
<div class="v2-pane" data-pane="more">
  <section class="v2-block" id="mp" data-block-key="mp">
    <div class="v2-block-head">
      <h2 class="v2-h2">公众号爆款</h2>
      <span class="v2-cnt">39 篇</span>
    </div>
    <div class="v2-grid"> …复用 .v2-card… </div>
  </section>
</div>
```

## 7. 签到（复用 #checkin 契约，兼容既有 localStorage 键）

> ⚠️ **本模块在一页内渲染两份**：`more` 分区的 `#checkin` 块，以及分类「工具产品」
> 内的 `#cat-toolkit` 块（`build_v2.py` 的 `cat_extra["tools"]`）。
> 因此有两条硬约束，违反任一即导致其中一份变「死」（点不动、不记账、且控制台无报错）：
>
> 1. **id 必须加前缀**：分类侧调用 `render_checkin(sites, stats, "cat-")`、
>    `render_block("special", …, "cat-")`。否则一页出现 20 个重复 id（非法 HTML）。
> 2. **JS 必须按 `data-*` 用 `$all` 选取**，禁止 `getElementById` / `querySelector` ——
>    后者只返回 DOM 中第一次出现的元素，第二份实例永远绑不到事件。
>
> 定位元素用：`[data-stat="points|tokens|days"]`、`[data-cum="<siteId>"]`、
> `[data-streak="<siteId>"]`、`.v2-btn[data-site-id="<siteId>"]`。
> 回归用例见 `tests/test_checkin.js`。

```html
<section class="v2-block" id="checkin" data-block-key="checkin">
  <div class="v2-block-head"><h2 class="v2-h2">每日签到</h2><span class="v2-cnt">免费积分 / Token 收割</span></div>
  <div class="v2-stats v2-stats--inline">
    <div class="v2-stat"><b id="g-points" data-stat="points">0</b><span>累计积分 / 魔粒</span></div>
    <div class="v2-stat"><b id="g-tokens" data-stat="tokens">0</b><span>累计万 Token</span></div>
    <div class="v2-stat"><b id="g-days"   data-stat="days">0</b><span>累计签到天数</span></div>
  </div>
  <p class="v2-tip">点击「签到」即累计；数据仅存本浏览器（localStorage）。额度以各官网为准。</p>
  <div class="v2-sites">
    <div class="v2-site" id="card-modelscope" data-site-id="modelscope">
      <div class="v2-site-head">
        <span class="v2-favicon">模</span>
        <a class="v2-site-name" href="URL" target="_blank" rel="noopener noreferrer">ModelScope 魔方</a>
        <span class="v2-tag">手动签到</span>
      </div>
      <div class="v2-reward">每日签到得魔粒（约 10/天，连续递增）</div>
      <div class="v2-deadline">活动截止：长期活动</div>
      <div class="v2-note">连续签到奖励递增，具体额度以官网为准</div>
      <div class="v2-site-row">
        <span class="v2-cum">累计获得 <b id="cum-modelscope">0</b> 魔粒</span>
        <span class="v2-cum">连续 <b id="streak-modelscope">0</b> 天</span>
      </div>
      <button class="v2-btn" id="btn-modelscope" type="button" data-site-id="modelscope" data-url="URL">签到</button>
    </div>
  </div>
</section>
```
- 站点数据来自 PG `aihot.checkin_site`（`enabled=true`，按 `sort_order`）
- 计数沿用既有 localStorage 键 `aihot_checkin_v1`（A7：不引入 PG 写接口）

## 8. 友链

```html
<section class="v2-block" id="friendlinks" data-block-key="friendlinks">
  <div class="v2-block-head"><h2 class="v2-h2">友情链接</h2><span class="v2-cnt">我的个人项目 · 共 12 个</span></div>
  <div class="v2-links">
    <article class="v2-link">
      <span class="v2-chip">看板</span>
      <h3 class="v2-link-name"><a href="URL" target="_blank" rel="noopener noreferrer">名称</a></h3>
      <p class="v2-link-desc">说明</p>
    </article>
  </div>
</section>
```

## 9. 页脚与浮钮

```html
<footer class="v2-foot">
  <div class="v2-foot-inner">
    <p>数据来源 AI HOT · 每日 0/9/18 点构建 · <a href="/web/">旧版入口</a></p>
  </div>
</footer>
<a class="v2-top" id="v2top" href="#" aria-label="返回顶部">↑</a>
```

## 10. 设计令牌（CSS 变量，唯一规范集）

| 变量 | 浅色 | 深色 |
|---|---|---|
| `--v2-bg` | `#f5f5f7` | `#0f172a` |
| `--v2-card` | `#ffffff` | `#1e293b` |
| `--v2-ink` | `#1d1d1f` | `#f1f5f9` |
| `--v2-ink2` | `#5f5f63` | `#94a3b8` |
| `--v2-line` | `#e3e3e6` | `#334155` |
| `--v2-accent` | `#0066cc` | `#0a84ff` |
| `--v2-radius` | `14px` | `14px` |
| `--v2-shadow` | `0 1px 3px rgba(0,0,0,.06),0 8px 24px rgba(0,0,0,.06)` | `0 1px 3px rgba(0,0,0,.45),0 8px 24px rgba(0,0,0,.45)` |

对比度验收：`--v2-ink` ≥ 13:1（浅）/ ≥16:1（深）；`--v2-ink2` ≥ 5:1；`--v2-accent` ≥ 4.5:1。

断点：`≤380 / ≤640 / ≤1024 / ≥1500`。移动端可点目标 `min-height:44px`。

## 10.1 主题风格切换器（/web/style-switch.js）

```html
<!-- 主站与书架页都只需这一个按钮，面板由脚本运行时创建 -->
<button class="v2-style" type="button" data-v2-style-btn
        aria-haspopup="true" aria-expanded="false"
        aria-label="切换主题风格" title="主题风格">🎨</button>
```

| 元素 | 契约 |
|---|---|
| 入口 | `[data-v2-style-btn]`；可出现**多个**（每页每个入口一份） |
| 面板 | `.v2-style-panel[role=menu]`，挂在**入口的父元素**内（需定位上下文） |
| 选项 | `button[data-style-opt="tech|minimal|warm|pro"][role=menuitemradio]` |
| 选中态 | `.is-on` + `aria-checked="true"` + 面板内 ✓（三通道，缺一不可） |
| 关闭 | 点击外部 / `Esc` |

⚠️ **多实例铁律**（与 §7 签到同源）：**禁用 `getElementById` / `querySelector` 单选**。
单选只绑到 DOM 中第一次出现的那份，用户点的另一份永远无响应，
且因 `init()` 有 try/catch 而**零报错静默失效**。

⚠️ **必须用 document 级事件委托，不能逐个 `addEventListener`**。
移动端抽屉里的入口由 `aihot-v2.js` 的 `initSeg()` 在本脚本 `init()` **之后**才创建；
此刻 `$all('[data-v2-style-btn]')` 只能拿到头部那一个 —— 逐个绑定会让抽屉这份
（移动端唯一可见入口）完全无响应，且零报错。

```
document.addEventListener('click', function (ev) {
  var opt = ev.target.closest('[data-style-opt]');   // ① 面板内选项
  if (opt) { ...apply...; return; }
  if (ev.target.closest('.v2-style-panel')) return;  // ② 面板本体：点空白不关
  var btn = ev.target.closest('[data-v2-style-btn]');// ③ 入口：切换展开
  if (btn) { ...panelOf(btn)...; return; }
  closePanels();                                     // ④ 点外部：关闭
}, false);
```

⚠️ `panelOf()` 是**懒建**的（首次点击才挂面板），此时选项还没有 `is-on` ——
展开时必须补调一次 `apply(read())`，否则首次展开面板无选中态。
且 `buildPanel()` 里**不得**再给选项绑 click（会与委托重复，一次点击切两次）。

⚠️ **init 顺序**：必须「先读持久值 → 建面板 → 再 apply」。
`apply()` 负责给 `[data-style-opt]` 打 `is-on`；若它先于 `buildPanel()` 执行，
选项 DOM 尚不存在，首次展开面板将一个选中态都没有（2026-10-10 实测）。

**移动端（≤640px）入口不在头部，在汉堡抽屉内**：`aihot-v2.js` 的
`buildDrawerSettings()` 在抽屉底部生成「外观」区，三行 44px 整行按钮：
深浅色（`[data-v2-theme-btn]`）/ 主题风格（`[data-v2-style-btn]`）/ 我的收藏。
头部同名的三个图标按钮在 ≤640px 被 `display:none`，避免双入口。

> 为什么不留在头部：430px 下头部子元素 `min-content` 合计 **785px**
> （brand 91 + 分区条 428 + 汉堡 32 + 工具区 214 + gap），而工具区只剩 86px，
> 其 `overflow:hidden` 会把三个按钮整体推出视口（实测 x=406~546）。
> 被裁掉的元素不产生页面级滚动条，故 `scrollWidth` 仍是 430 ——
> 这类缺陷靠页面级溢出指标查不出来，须逐元素量 `getBoundingClientRect()`。
> 同时分区按钮条改为 `order:3; flex:1 0 100%` 独立成第二行横滚。

#### ⚠️ 抽屉必须是视口固定的独立滚动面板（≤900px）

`.v2-navdrawer` 不得继续作为 `.v2-head`（`position:sticky`）内的 static 子元素：

```css
@media (max-width:900px){
  :root{--v2-drawer-top:60px}          /* JS 按实测头部高度覆盖 */
  .v2-navdrawer{
    position:fixed; left:0; right:0; top:var(--v2-drawer-top);
    max-height:calc(100vh - var(--v2-drawer-top));
    max-height:calc(100dvh - var(--v2-drawer-top));
    overflow-y:auto; -webkit-overflow-scrolling:touch;
    overscroll-behavior:contain;       /* 滚到底不带动背景页 */
    z-index:49;                        /* 低于头部 50 */
  }
  .v2-navdrawer-inner{padding-bottom:calc(16px + env(safe-area-inset-bottom))}
  html.v2-drawer-open,html.v2-drawer-open body{overflow:hidden;overscroll-behavior:none}
}
```

**为什么**（真实事故 2026-10-10，用户报「列表滑不到底」）：

1. 抽屉挂在 sticky 头部内 → 跟随吸顶，页面滚动带不动它；
2. 既有 `@media(max-width:900px)` 把 `.v2-navdrawer-inner` 改成
   `max-height:none; overflow:visible` → 抽屉自己不滚，把滚动责任推给页面；
3. 抽屉内面板就地展开后内容 936px，远超多数手机视口。

三条叠加 = 上面看得见、下面摸不着、怎么滑都不动。
实测 390×844 与 360×640 下**四个选项全部不可达**。

**配套要求**：

- `--v2-drawer-top` 必须由 JS 按 `header.getBoundingClientRect().height`
  实时写入（头部高度随断点变化：桌面 54px / 移动换行后 105px），
  并在 `resize` / `orientationchange` / `visualViewport.resize` 时重算。
- iOS Safari 上 `html/body { overflow:hidden }` 不生效，需
  `body { position:fixed; top:-scrollY }` 兜底，关闭时 `scrollTo(0, lockY)` 还原。
- 必须提供 `Esc` 与「点击抽屉外」两条关闭途径 —— 背景已锁，
  抽屉是唯一滚动上下文，没有关闭途径会卡死。
- 关闭时需调 `window.AIHOT_STYLE_CLOSE_PANELS()` 收起风格面板，避免残留。
- 抽屉内的风格面板自身也要 `max-height:min(52vh,360px)` + `overflow-y:auto`，
  矮屏（`max-height:520px`）再压到 `44vh`。
- 桌面端（≥901px）抽屉 `display:none!important`，以上规则不影响。

回归：`tests/test_themes.js` **T9u–T9z**（18 项，4 种视口）。
**判据必须真实滚动后再量** —— `dr.scrollTop = dr.scrollHeight`
+ 两次 `requestAnimationFrame`；只量初始坐标会误报"不可达"
（用户本来就是靠滑动才能看到下面的选项）。

内容子页（246 个）不加载此脚本，由 `patch_subpages_theme.py` 的 `STYLE_SWITCH`
提供「循环切换」入口（桌面并入 `.v2-topbar`，移动端 `#v2-style-fab` 胶囊），
并带守卫 `if (document.querySelector('[data-v2-style-btn]')) return;` 防双入口。
**不得**为此修改 `HOME_BAR` 常量 —— `strip_layer` 靠它精确匹配剥离旧栏。

回归用例：`tests/test_themes.js`（T2–T12，89 项）。其中 **T9k** 断言「移动端每个可见控件都完整落在视口内」（360/390/430 三档，**排除祖先有 `overflow-x:auto/scroll` 的元素**—— 横向滚动条内的子元素出界属设计如此，不排除会得到几十条假缺陷）。

## 11. JS 行为清单（aihot-v2.js）

0. 主题风格四选一在 **`/web/style-switch.js`**（独立文件，首页 + 书架页共用一份实现；
   禁止在两处各写一份 —— 历史上主题键分叉导致用户设置静默丢失）
1. 主题三态（auto/light/dark）+ 链式键兜底 + 持久化
2. 分段切换（今日/归档/更多）+ `sessionStorage` 记忆 + subnav 锚点按 pane 注入
3. scroll-spy 高亮（IntersectionObserver，`rootMargin` 补偿吸顶高度）
4. 签到：读 `aihot_checkin_v1` 本地计数 + 按钮点击 = 记录 + `window.open` 站点 URL
5. 卡片「复制链接」浮出按钮（`navigator.clipboard`，失败静默）
6. 旧日分组懒挂载（`data-lazy="1"`）
7. 回顶按钮显隐
8. **全部外部数据用 `textContent`**；不使用 `innerHTML` 拼接外部字段

## 12. 推荐榜（v10 · 2026-10-10）

第 4 个一级分区。`buildSubnav` 对 `pane === 'rank'` **返回空 targets**（不生成锚点条）——
否则 4 个 `.v2-block.v2-rank-block` 会被通用规则 `$all('.v2-block[id]')` 全抓进 subnav，
与区块内自带的 `.v2-rank-tabs` 形成两排重复 tab。

```html
<button class="v2-seg-btn" data-pane="rank">推荐榜</button>
<div class="v2-pane" data-pane="rank">
  <div class="v2-rank-wrap">
    <section class="v2-block v2-rank-block" id="rank-week-pick" data-rank-board="week-pick">
      <div class="v2-block-head">
        <h2 class="v2-h2">本周精选</h2>
        <span class="v2-cnt">近 7 天 · 综合质量优先</span>
        <div class="v2-rank-tabs" role="tablist" aria-label="榜单切换">
          <button class="v2-rank-tab" data-rank-board="today-hot">今日热门</button>
          <button class="v2-rank-tab is-on" aria-selected="true"
                  data-rank-board="week-pick">本周精选</button>
        </div>
      </div>
      <p class="v2-rank-note">暂无阅读数据，按内容质量排序</p><!-- 仅降级时输出 -->
      <ol class="v2-rank-list">
        <li class="v2-rank-item" data-rank="1">
          <span class="v2-rank-no" aria-label="第 1 名">1</span>
          <div class="v2-rank-body">
            <h3 class="v2-title"><a href="…">标题</a></h3>
            <p class="v2-sum">摘要两行…</p>
            <div class="v2-rank-meta">
              <span class="v2-chip" data-sem="time">分类</span>
              <span class="v2-src">来源</span>
              <span class="v2-c-date">10-08</span>
            </div>
          </div>
          <div class="v2-rank-score" title="推荐分数 87.4"><b>87.4</b><span>分</span></div>
        </li>
      </ol>
    </section>
  </div>
</div>
```

### 硬约束

| 项 | 值 | 理由 |
|---|---|---|
| 复用类名 | `.v2-title` `.v2-sum` `.v2-chip` `.v2-src` `.v2-c-date` | 榜单条目与普通卡片视觉一致（风格统一） |
| 新增类名 | 仅 `.v2-rank-*` | 名次徽章与分数是榜单独有 |
| 名次编号 | **每个榜独立 1..N** | 4 个榜各有 Top N，不是一条连续序列 |
| 名次语义色 | `--v2-amber`(1) `--v2-ink2`(2) `--v2-cat-amber`(3) `--v2-ink3`(4+) | **禁用红涨绿跌**（那是 A 股行情约定） |
| 标题热区 | 链接 `display:block;padding:12px 0;margin:-12px 0` | ⚠️ **不得用 `inline-flex`** —— 会撑破父级 `line-clamp:2` |
| 移动端条目 | `grid-template-areas:"no body" ". score"` | 320px 下分数若占独立列，标题会挤成每行 3~4 字 |
| 抽屉 | `PANES` 必须含 `['rank', '🏆', '推荐榜']` | 窄屏分区条要横滚，抽屉是唯一稳定入口 |
| 抽屉分区数 | **6 个** | `tests/test_themes.js` T9m2 断言 |

### 外部依赖

| 文件 | 必须登记在 | 漏了会怎样 |
|---|---|---|
| `rank.css` / `rank.js` | `build_v2.py` 的 `STATIC_ASSETS` | 线上 404，功能静默失效（无报错） |
| `rank_config.json` | 同上 | 榜单配置读不到，全部降级为占位 |
| `/web/data/rank.json` | nginx `location` + `max-age=300` | tab 兜底失效 |
| `data/rank.json` | **`sw.js` 显式旁路** | `.json` 命中 `STATIC_RE` 走 SWR → 用户看到隔日榜单且无提示 |

### 回归

- `tests/test_rank_engine.py` 89 项 / `test_rank_builder.py` 35 项 /
  `test_rank_render.py` 39 项 / `test_parse_access_log.py` 38 项
- `tests/rank_audit.js` 真实浏览器 5 视口 × 16 项 = 80 项
