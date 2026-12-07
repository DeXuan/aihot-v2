/*
 * aihot-v2.js — 「AI 每日晨报」v2 站点交互脚本
 * 用途：负责站点全部交互行为（主题明暗三态 / 分段切换 / subnav 锚点 + scroll-spy /
 *       签到 / 卡片复制链接 / 旧日分组懒挂载 / 回顶）。
 *       「主题风格四选一」不在此文件：见 /web/style-switch.js（首页与书架页共用一份实现，
 *       避免两份逻辑漂移 —— 历史上书架页主题键与主站不一致，导致用户设置静默丢失）。
 * 依赖契约：aihot-v2/spec/dom-contract.md（§1/§3/§5/§7/§11）。
 * 安全铁律：禁止用拼接字符串写入外部数据；外部文本一律 textContent；JS 创建的
 *           target="_blank" 外链补 rel="noopener noreferrer"（见 window.open 的
 *           'noopener' 特性参数）。
 * 约束：零依赖纯原生 JS，体积 ≤20KB，IIFE + 'use strict'。
 * 修订日期：2026-09-21
 */
(function () {
  'use strict';

  /* ---------- 通用工具 ---------- */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $all(sel, ctx) {
    return Array.prototype.slice.call((ctx || document).querySelectorAll(sel));
  }
  function make(tag, cls) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    return e;
  }
  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function lsRemove(k) { try { localStorage.removeItem(k); } catch (e) {} }
  function ssGet(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
  function ssSet(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }

  /* execCommand 兜底：非安全上下文下 navigator.clipboard 不可用 */
  function fallbackCopy(text) {
    var ta, ok = false;
    try {
      ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand('copy');
      document.body.removeChild(ta);
    } catch (e) { ok = false; }
    return ok === true;
  }

  /* Toast 通知：轻量级、非阻塞、3 秒自动消失 */
  function notify(msg, type) {
    type = type || 'info';
    var wrap = document.getElementById('v2toast-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'v2toast-wrap';
      wrap.setAttribute('aria-live', 'polite');
      wrap.setAttribute('role', 'status');
      document.body.appendChild(wrap);
    }
    var t = make('div', 'v2-toast v2-toast-' + type);
    t.textContent = msg;
    wrap.appendChild(t);
    requestAnimationFrame(function () { t.classList.add('is-on'); });
    setTimeout(function () {
      t.classList.remove('is-on');
      setTimeout(function () { if (t.parentNode) t.parentNode.removeChild(t); }, 300);
    }, 3000);
  }

  /* 导出给 /web/style-switch.js（主题风格切换器）复用同一套 Toast。
     不导出的话风格面板要自己再写一份通知，两处样式/时序会漂移。 */
  try { window.AIHOT_V2_NOTIFY = notify; } catch (e) {}

  /* aria-live 通知辅助技术 */
  function announce(msg) {
    var live = document.getElementById('v2-live');
    if (!live) {
      live = document.createElement('div');
      live.id = 'v2-live';
      live.className = 'sr-only';
      live.setAttribute('aria-live', 'polite');
      live.setAttribute('role', 'status');
      document.body.appendChild(live);
    }
    live.textContent = msg;
  }

  function headOffset() {
    var head = document.getElementById('v2head');
    return head ? head.getBoundingClientRect().height : 0;
  }

  /* ---------- 1. 主题三态 ---------- */
  var THEME_KEYS = ['aihot_theme_v3', 'aihot_theme_v2', 'aihot_theme_v1', 'ai-daily-theme'];
  var MODES = ['auto', 'light', 'dark'];
  var MODE_ICON = { auto: '🌗', light: '☀️', dark: '🌙' };

  function readTheme() {
    for (var i = 0; i < THEME_KEYS.length; i++) {
      var v = lsGet(THEME_KEYS[i]);
      if (v === 'auto' || v === 'light' || v === 'dark') return v;
    }
    return 'auto';
  }

  function applyTheme(mode) {
    var root = document.documentElement;
    root.setAttribute('data-theme-mode', mode);
    var dark = (mode === 'auto')
      ? (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)
      : (mode === 'dark');
    root.setAttribute('data-theme', dark ? 'dark' : 'light');
    var label = mode === 'dark' ? '深色' : mode === 'light' ? '浅色' : '跟随系统';
    // ⚠️ 多实例：移动端抽屉里另有一份主题按钮（头部那个在 ≤640px 被隐藏）。
    //    用 getElementById 只能更新到 DOM 中第一份 → 抽屉里的会永远停在旧图标。
    $all('[data-v2-theme-btn]').forEach(function (btn) {
      var ico = btn.querySelector('.v2-drawer-ico');
      if (!ico) {
        ico = make('span', 'v2-drawer-ico');
        ico.setAttribute('aria-hidden', 'true');
        // #476 2026-11-12：先清掉按钮自身的裸文本节点。旧头部按钮把图标直接
        // 写在 HTML 里（`>🌗</button>`），再插入 ico 会两者并存 → 按钮显示
        // 「🌗🌗」两个叠字（实测 innerHTML 为
        // `<span class="v2-drawer-ico">🌗</span>🌗`）。抽屉那份是 JS 建的、
        // 本就没有裸文本，所以只有头部入口中招。
        Array.prototype.slice.call(btn.childNodes).forEach(function (n) {
          if (n.nodeType === 3 && n.nodeValue && n.nodeValue.trim()) btn.removeChild(n);
        });
        btn.insertBefore(ico, btn.firstChild);
      }
      ico.textContent = MODE_ICON[mode];
      var val = btn.querySelector('.v2-drawer-val');
      if (val) val.textContent = label;
      btn.setAttribute('title', '深浅色：' + label);
    });
    // #476 2026-11-12：外观入口的副值与 title 跟随深浅色（入口本身不是主题钮，
    // 不会命中上面的选择器，必须单独同步一次，否则打开抽屉会看到过期文案）
    $all('[data-v2-appearance-btn]').forEach(function (btn) {
      btn.setAttribute('title', '外观（深浅色：' + label + '）');
      var v = btn.querySelector('.v2-drawer-val');
      if (v) v.textContent = label;
    });
    announce('主题已切换为' + label);
  }

  /* ---------- 外观入口（#476 2026-11-12，#476 P0-1 第 2 项）----------
     把「深浅色」与「主题风格」两个入口合并成一个「外观」，点开二选。
     两套设置互不影响是**结构性**保证：面板里那两行仍分别是
     [data-v2-theme-btn] 与 [data-v2-style-btn]，各自由既有脚本的 document 级
     委托处理，本函数只管「把面板打开/收起」，不碰任何设置值。
     与抽屉 buildDrawerSettings() 同一份实现 → 两处入口行为天然一致。 */
  function buildAppearancePanel() {
    var p = make('div', 'v2-appearance-panel');
    p.setAttribute('role', 'group');
    p.setAttribute('aria-label', '外观设置');
    p.hidden = true;

    var hd = make('p', 'v2-appearance-hd');
    hd.textContent = '外观';
    p.appendChild(hd);

    // ① 深浅色：点击三态循环（跟随系统 → 浅色 → 深色）
    var tBtn = make('button', 'v2-appearance-row');
    tBtn.type = 'button';
    tBtn.setAttribute('data-v2-theme-btn', '');
    var tIco = make('span', 'v2-drawer-ico');
    tIco.setAttribute('aria-hidden', 'true');
    tIco.textContent = MODE_ICON[readTheme()];
    var tTx = make('span', 'v2-drawer-tx');
    tTx.textContent = '深浅色';
    var tVal = make('span', 'v2-drawer-val');
    var tm = readTheme();
    tVal.textContent = tm === 'dark' ? '深色' : tm === 'light' ? '浅色' : '跟随系统';
    tBtn.appendChild(tIco); tBtn.appendChild(tTx); tBtn.appendChild(tVal);
    p.appendChild(tBtn);

    // ② 主题风格：子面板由 style-switch.js 挂到本行的**父元素**（即本面板）上，
    //    所以这里必须先把行 append 进面板，panelOf() 才能算对挂载点。
    var sBtn = make('button', 'v2-appearance-row');
    sBtn.type = 'button';
    sBtn.setAttribute('data-v2-style-btn', '');
    sBtn.setAttribute('aria-haspopup', 'true');
    sBtn.setAttribute('aria-expanded', 'false');
    var sIco = make('span', 'v2-drawer-ico');
    sIco.setAttribute('aria-hidden', 'true');
    sIco.textContent = '🎨';
    var sTx = make('span', 'v2-drawer-tx');
    sTx.textContent = '主题风格';
    var sVal = make('span', 'v2-drawer-val');
    sVal.setAttribute('data-v2-style-label', '');
    sBtn.appendChild(sIco); sBtn.appendChild(sTx); sBtn.appendChild(sVal);
    p.appendChild(sBtn);

    return p;
  }

  /* 收起所有外观面板（头部一份 + 抽屉一份）。与 style-switch.js 的
     AIHOT_STYLE_CLOSE_PANELS 分离：那个只管风格子面板，本函数只管外层。 */
  function closeAppearancePanels() {
    $all('.v2-appearance-panel').forEach(function (p) { p.hidden = true; });
    $all('[data-v2-appearance-btn]').forEach(function (b) {
      b.setAttribute('aria-expanded', 'false');
    });
  }

  function initAppearance() {
    // 头部入口的面板常驻挂载（不必等首次点击）：
    // ① 用户首次点开零延迟；② QA 的「工具栏按钮已挂载」判据在页面加载后
    //    就能查到 [data-v2-theme-btn] / [data-v2-style-btn]，无需先展开。
    // 面板默认 hidden，不占视觉位置 —— 外观入口仍只占 1 个位置。
    var headBtn = document.querySelector('.v2-head-tools > [data-v2-appearance-btn]');
    if (headBtn && !headBtn._v2aPanel) {
      var hp = buildAppearancePanel();
      headBtn.parentNode.appendChild(hp);
      headBtn._v2aPanel = hp;
    }

    // ⚠️ 事件委托，不用逐个 addEventListener —— 与主题/风格同一条多实例铁律
    //    （spec/dom-contract.md §7）：抽屉里的入口由 initSeg() 在本函数之后才创建，
    //    逐个绑定会漏掉它 →「手机上看得到、点了没反应」且零报错。
    document.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var btn = t.closest('[data-v2-appearance-btn]');
      if (btn) {
        ev.preventDefault();
        ev.stopPropagation();
        var open = btn.getAttribute('aria-expanded') === 'true';
        closeAppearancePanels();
        // 打开/收起外观时顺手收起风格子面板，避免下次展开残留
        if (window.AIHOT_STYLE_CLOSE_PANELS) {
          try { window.AIHOT_STYLE_CLOSE_PANELS(); } catch (e) {}
        }
        if (!open) {
          if (!btn._v2aPanel) {
            var lp = buildAppearancePanel();
            (btn.parentNode || document.body).appendChild(lp);
            btn._v2aPanel = lp;
          }
          btn._v2aPanel.hidden = false;
          btn.setAttribute('aria-expanded', 'true');
          announce('外观设置已展开');
        }
        return;
      }
      // 点面板本体（含里面的深浅色行/风格行/风格选项）不关闭
      if (t.closest('.v2-appearance-panel')) return;
      closeAppearancePanels();
    }, false);

    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' || ev.keyCode === 27) closeAppearancePanels();
    }, false);
  }

  function initTheme() {
    var mode = readTheme();
    applyTheme(mode);

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onChange = function () { if (readTheme() === 'auto') applyTheme('auto'); };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }

    // ⚠️ 同上：多实例必须 $all + data 属性，禁用 getElementById。
    //    见 spec/dom-contract.md §7 的多实例铁律。
    //    用**事件委托**而非逐个 addEventListener：抽屉内的按钮由 initSeg() 在
    //    本函数之后才创建，此刻 $all 只能拿到头部那一个，逐个绑定会漏掉抽屉那份
    //    （抽屉是移动端唯一入口 → 等于功能完全失效且零报错）。
    document.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('[data-v2-theme-btn]') : null;
      if (!btn) return;
      ev.preventDefault();
      var idx = MODES.indexOf(readTheme());
      var next = MODES[(Math.max(idx, 0) + 1) % MODES.length];
      lsSet('aihot_theme_v3', next);   // 始终持久化到最新键
      applyTheme(next);
    }, false);
  }

  /* ---------- 2 & 3. 分段切换 + subnav 注入 + scroll-spy ---------- */
  var spyObserver = null;
  var spyTargets = [];

  function anchorTitle(t, isTimeline) {
    // 分类分组（.v2-cat-sec）优先用中文子类标题，避免把 data-sub 的英文 key 暴露给用户
    var sub = t.querySelector('.v2-sub-title');
    if (sub && sub.textContent && sub.textContent.trim()) return sub.textContent.trim();
    var h = t.querySelector(isTimeline ? '.v2-day-date' : '.v2-h2');
    if (h && h.textContent && h.textContent.trim()) return h.textContent.trim();
    var cand = t.querySelector('.v2-day-head, .v2-block-head');
    if (cand && cand.textContent && cand.textContent.trim()) {
      return cand.textContent.trim().slice(0, 16);
    }
    return t.id;
  }

  function markAnchor(id) {
    var subnav = document.getElementById('v2subnav');
    if (!subnav) return;
    $all('.v2-anchor', subnav).forEach(function (a) {
      a.classList.toggle('is-on', a.getAttribute('href') === '#' + id);
    });
  }

  function setupSpy(targets) {
    if (spyObserver) { spyObserver.disconnect(); spyObserver = null; }
    spyTargets = targets || [];
    if (!spyTargets.length) return;
    if (!('IntersectionObserver' in window)) return;
    var h = headOffset() + 8;
    spyObserver = new IntersectionObserver(function () {
      // 在回调里用实时布局判断：取顶边已越过吸顶线、底仍在线上方的目标中最靠下的一个
      var line = headOffset() + 8;
      var visible = [];
      spyTargets.forEach(function (t) {
        var r = t.getBoundingClientRect();
        if (r.top <= line + 4 && r.bottom > line) visible.push(t);
      });
      if (!visible.length) return;
      markAnchor(visible[visible.length - 1].id);
    }, { rootMargin: '-' + h + 'px 0px -55% 0px', threshold: 0 });
    spyTargets.forEach(function (t) { spyObserver.observe(t); });
  }

  function buildSubnav(pane) {
    // 2026-10-21：顶部锚点导航条已移除（无用 + 移动端遮挡）。
    // 保留函数签名与调用点，内部直接清空不生成，避免大改调用链。
    var subnav = document.getElementById('v2subnav');
    if (!subnav) return;
    while (subnav.firstChild) subnav.removeChild(subnav.firstChild);
    var paneEl = $('.v2-pane[data-pane="' + pane + '"]');
    if (!paneEl) return;

    var isTimeline = (pane === 'timeline');
    // 「分类浏览」分区的锚点用分类子类分组（.v2-cat-sec），其余沿用
    // timeline→日期组、archive/more→内容 block
    //
    // ⚠️ 「推荐榜」必须走独立分支：它内部有 4 个 .v2-block.v2-rank-block，
    //    若按通用规则 $all('.v2-block[id]') 全抓进 subnav，会与区块内
    //    自带的 .v2-rank-tabs 形成**两排重复 tab**（用户看着像 bug）。
    //    榜单切换靠 tab 按钮，不需要锚点导航 → 直接不生成 subnav。
    var targets;
    if (pane === 'rank') {
      targets = [];
    } else {
      targets = isTimeline
        ? $all('.v2-day[id]', paneEl)
        : (pane === 'cats'
            ? $all('.v2-cat-sec[id]', paneEl)
            : $all('.v2-block[id]', paneEl));
    }

    targets.forEach(function (t) {
      var id = t.getAttribute('id');
      var a = make('a', 'v2-anchor');
      a.setAttribute('href', '#' + id);
      a.textContent = anchorTitle(t, isTimeline);
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        var y = t.getBoundingClientRect().top + window.pageYOffset - headOffset() - 8;
        window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
        if (history.replaceState) history.replaceState(null, '', '#' + id);
      });
      subnav.appendChild(a);
    });

    subnav.style.display = targets.length ? '' : 'none';
    setupSpy(targets);
    // subnav 内容已重建 → 高度变化 → 同步给 CSS 变量供侧栏 sticky 使用
    syncSubnavH();
  }

  function initSeg() {
    var seg = document.getElementById('v2seg');
    if (!seg) return;
    var btns = $all('.v2-seg-btn', seg);
    // #466（2026-10-18）：more pane 首帧只挂 <template>，首次切到此分区才克隆挂载；
    // DOM 减 ~160 节点（128 个 <a>），与 stats 懒加载语义统一，无新增请求。
    var moreMounted = false;
    // 2026-10-20 (A-2): archive pane 首帧只挂 <template>（254KB 内联归档列表）。
    // 首次切到「全量归档」才克隆挂载，与 more pane 语义一致，DOM 减 ~1140 卡片。
    var archiveMounted = false;
    function mountArchivePane() {
      var tpl = document.getElementById('v2-archive-tpl');
      if (!tpl) return;
      var pane = $('.v2-pane[data-pane="archive"]');
      if (!pane) return;
      var frag = tpl.content.cloneNode(true);
      pane.appendChild(frag);
      tpl.remove();
      archiveMounted = true;
      initCopyLinks(pane);
      // 折叠区随 template 一起挂载，绑定必须放在克隆之后（init() 时它还在 template 里）
      try { initArchiveFold(); } catch (e) {}
    }

    function mountMorePane() {
      var tpl = document.getElementById('v2-more-tpl');
      if (!tpl) return;
      var pane = $('.v2-pane[data-pane="more"]');
      if (!pane) return;
      var frag = tpl.content.cloneNode(true);
      pane.appendChild(frag);
      tpl.remove();
      moreMounted = true;
      // 懒挂载后才进 DOM 的交互 → 补绑定（各自幂等：initCheckin 用 _checkinBound，
      // initCopyLinks 用已注入的 .copy-link 跳过）
      initCheckin();
      initCopyLinks(pane);
    }

    function setPane(pane, doScroll, restore) {
      if (restore === undefined) restore = true;   // 历史行为：恢复记忆位置
      // #466：切到 more 且未挂载 → 先克隆挂载（懒渲染）
      if (pane === 'more' && !moreMounted) mountMorePane();
      // 2026-10-20 (A-2)：archive 同理（254KB 内联归档，首帧不建 DOM）
      if (pane === 'archive' && !archiveMounted) mountArchivePane();
      // ⚠️ 只切换一级 pane（带 data-pane）。分类 pane（带 data-cat）由 initCats 独立管理，
      // 用 $('.v2-pane') 全量切换会把分类选中态清掉，导致内容整块消失。
      // 切走前记忆滚动位置（侧栏在 cats pane 内，切走再回来会丢位置 → 视觉跳动）
      var cur = $('.v2-pane[data-pane].is-on');
      if (cur && cur.getAttribute('data-pane') !== pane) {
        rememberPaneScroll(cur.getAttribute('data-pane'));
      }
      $all('.v2-pane[data-pane]').forEach(function (p) {
        p.classList.toggle('is-on', p.getAttribute('data-pane') === pane);
      });
      btns.forEach(function (b) {
        var on = b.getAttribute('data-pane') === pane;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      ssSet('aihot_v2_pane', pane);
      // URL 同步（#460-5）：仅当 hash 为空或已是 #pane= 时才写，
      // 避免覆盖 #rank-*/#cat-* 等既有深链（rank.js / initAnchorRouting 依赖）。
      // replaceState 不产生历史记录、不触发 hashchange。
      try {
        var _h = location.hash || '';
        if (!_h || _h.indexOf('#pane=') === 0) {
          if (history.replaceState) history.replaceState(null, '', '#pane=' + pane);
        }
      } catch (e) { /* file:// 等场景静默降级 */ }
      buildSubnav(pane);
      // subnav 内容变了 → 高度可能变 → 重算 --v2-subnav-h（侧栏 sticky 依赖它）
      syncSubnavH();
      // 选中项在侧栏长列表里可能滚出可视区 → 保证可见。
      // 仅 cats 分区需要：其他分区的侧栏是 display:none，滚了也是空跑 reflow。
      if (pane === 'cats') ensureNavVisible('side');
      if (doScroll) {
        // 2026-10-21 修复：用户主动点击导航（seg 按钮/抽屉）→ restore=false，
        // 不回滚记忆位置，直接回到分区顶部（原行为点"DIY 专栏"会跳到上次
        // 离开时的中部位置，反直觉）。
        // 历史/深链（hashchange 前进后退）→ restore=true → 恢复记忆位置。
        if (restore && restorePaneScroll(pane)) return;
        // 2026-10-21 修复2：滚到 pane 绝对头部。
        // 旧写法 head.bottom + pageYOffset 在页面已滚动时 = 当前偏移+55，
        // 点导航会"跳到相对当前位置下方 55px"（用户感知的跳中部）。
        // 改为固定 head 底边相对文档顶部的值（sticky 头部高度）。
        var head = document.getElementById('v2head');
        if (head) {
          var y = head.getBoundingClientRect().bottom;
          if (window.pageYOffset > 0) {
            // 绝对位：head 顶部贴文档顶(sticky)，底边即头部总高
            y = head.offsetHeight;
          }
          window.scrollTo({ top: Math.max(0, y), behavior: 'smooth' });
        }
      }
    }

    btns.forEach(function (b) {
      b.addEventListener('click', function () {
        // 用户主动点导航：回到分区顶部，不恢复上次位置
        setPane(b.getAttribute('data-pane'), true, false);
      });
    });

    // #pane=xxx 深链监听（#460-5）：外部改 hash（前进/后退/手改 URL）时同步分区
    window.addEventListener('hashchange', function () {
      var m = /^#pane=([\w-]+)$/.exec(location.hash || '');
      if (!m) return;
      // 按「pane 容器」判断而非按钮：stats/more 已从主导航降级，没有按钮但深链要能用
      var _pe = document.querySelector('.v2-pane[data-pane="' + m[1] + '"]');
      if (_pe && !_pe.classList.contains('is-on')) setPane(m[1], true);
    }, false);

    // 抽屉里的「DIY 专栏」行 → 复用分区条按钮（2026-10-10）
    // ⚠️ 必须用**事件委托**：抽屉行由 buildDrawerSettings() 在本函数之后才创建，
    //   在此处 $all('[data-v2-drawer-pane]') 只会拿到空集 → 点了没反应且零报错。
    // setPane 是本闭包私有，外部拿不到 → 走「点对应 seg 按钮」这一唯一入口，
    // 既复用滚动记忆/subnav 重建，又不会产生第二套切分区逻辑。
    document.addEventListener('click', function (ev) {
      var r = ev.target.closest ? ev.target.closest('[data-v2-drawer-pane]') : null;
      if (!r) return;
      ev.preventDefault();
      var pane = r.getAttribute('data-v2-drawer-pane');
      var sb = document.querySelector('.v2-seg-btn[data-pane="' + pane + '"]');
      if (!sb) {
        // 该分区没有主导航按钮（stats/more 已降级到抽屉）→ 直接切，不再报错
        setPane(pane, true, false);
        return;
      }
      sb.click();
      // 分区按钮在窄屏是横向滚动条第 2 行，点击后要把它滚进可视区，
      // 否则用户会看到"点了没反应"（内容变了但按钮还藏在滚动区外）。
      try { sb.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (e) {}
    }, false);

    var saved = ssGet('aihot_v2_pane');
    var initial = saved;
    // #pane=xxx 深链优先于 sessionStorage（#460-5）：分区可分享、刷新可保持
    var _paneHash = /^#pane=([\w-]+)$/.exec(location.hash || '');
    if (_paneHash && document.querySelector('.v2-pane[data-pane="' + _paneHash[1] + '"]')) {
      initial = _paneHash[1];
    }
    if (!initial) {
      var ob = seg.querySelector('.v2-seg-btn.is-on');
      initial = ob ? ob.getAttribute('data-pane')
                   : (btns[0] && btns[0].getAttribute('data-pane'));
    }
    setPane(initial, false);   // 初始恢复不滚动
  }

  /* ---------- 4. 签到 ---------- */
  function todayUTC8() {
    return new Date(Date.now() + (480 + new Date().getTimezoneOffset()) * 60000)
      .toISOString().slice(0, 10);
  }
  function yesterdayUTC8() {
    var d = new Date(Date.now() + (480 + new Date().getTimezoneOffset()) * 60000);
    d.setDate(d.getDate() - 1);
    return d.toISOString().slice(0, 10);
  }

  /* ⚠️ 签到模块在一页内会渲染多份（工具分类 + 「工具与签到」分区）。
     所有元素选取必须用 $all + data-*，用 getElementById/querySelector 只会命中
     DOM 中第一次出现的那份，导致另一份按钮完全无响应（2026-10-10 修复）。 */
  function initCheckin() {
    var sites = window.AIHOT_V2_CHECKIN;
    if (!sites || !sites.length) return;

    function readStore() {
      var raw = lsGet('aihot_checkin_v1');   // 沿用既有键，不得改键名
      if (!raw) return {};
      try { return JSON.parse(raw) || {}; } catch (e) { return {}; }
    }
    function writeStore(obj) { lsSet('aihot_checkin_v1', JSON.stringify(obj)); }

    // 汇总统计：每一个实例都要同步刷新，不是只有一个
    // ⚠️ store 必须显式声明：本文件是 'use strict'，未声明变量赋值会抛 ReferenceError，
    // 而 init() 里有 try/catch 会把它吞掉，表现为"整个签到模块静默失效"。
    var store = readStore();
    var STAT_KEYS = ['points', 'tokens', 'days'];

    function setTextAll(nodes, txt) {
      for (var i = 0; i < nodes.length; i++) nodes[i].textContent = txt;
    }

    function refresh() {
      store = readStore();
      var points = 0, tokens = 0, days = 0;
      var today = todayUTC8();
      sites.forEach(function (s) {
        var rec = store[s.id] || { last: '', total: 0, streak: 0, days: 0 };
        var total = rec.total || 0;
        if (s.unit === '万Token') tokens += total;
        else points += total;
        days += rec.days || 0;

        setTextAll($all('[data-cum="' + s.id + '"]'), String(total));
        setTextAll($all('[data-streak="' + s.id + '"]'), String(rec.streak || 0));

        // 同一站点可能有多个按钮实例，逐一刷新为已签/未签态
        var btns = $all('.v2-btn[data-site-id="' + s.id + '"]');
        for (var b = 0; b < btns.length; b++) {
          var btn = btns[b];
          if (rec.last === today) {
            btn.textContent = '今日已签 ✓';
            btn.classList.add('is-done');
          } else {
            btn.textContent = '签到';
            btn.classList.remove('is-done');
          }
        }
      });
      var vals = { points: points, tokens: tokens, days: days };
      STAT_KEYS.forEach(function (k) {
        setTextAll($all('[data-stat="' + k + '"]'), String(vals[k]));
      });
    }

    sites.forEach(function (s) {
      // 同一站点在一页内可能有多个按钮实例，全部绑定，不能只绑第一个
      // #466：懒挂载后二次 initCheckin 会重复扫描所有实例 → 用 _checkinBound 幂等防重复绑定
      var btns = $all('.v2-btn[data-site-id="' + s.id + '"]');
      for (var bi = 0; bi < btns.length; bi++) {
        if (btns[bi]._checkinBound) continue;
        btns[bi]._checkinBound = true;
        bindCheckinBtn(btns[bi], s);
      }
    });

    function bindCheckinBtn(btn, s) {
      btn.addEventListener('click', function () {
        if (btn._busy) return;
        btn._busy = true;
        setTimeout(function () { btn._busy = false; }, 800);
        var today = todayUTC8();
        store = readStore();
        var rec = store[s.id] || { last: '', total: 0, streak: 0, days: 0 };
        var url = s.url || btn.getAttribute('data-url');
        if (rec.last === today) {
          notify('今日已签到', 'info');
          if (url) window.open(url, '_blank', 'noopener');
          return;
        }
        rec.total = (rec.total || 0) + (s.daily || 0);
        rec.streak = (rec.last === yesterdayUTC8()) ? (rec.streak || 0) + 1 : 1;
        rec.days = (rec.days || 0) + 1;
        rec.last = today;
        store[s.id] = rec;
        writeStore(store);
        refresh();
        notify('签到成功 +' + (s.daily || 0) + (s.unit || '') + '，连续' + rec.streak + '天', 'success');
        if (url) window.open(url, '_blank', 'noopener');
      });
    }

    // 导出 / 清空按钮同样在每个签到实例里各有一份，需全部绑定
    // #466：与按钮绑定同款幂等保护（懒挂载二次 initCheckin 场景）
    var resets = $all('.v2-reset');
    for (var ri = 0; ri < resets.length; ri++) {
      if (resets[ri]._checkinBound) continue;
      resets[ri]._checkinBound = true;
      resets[ri].addEventListener('click', function () {
        if (!confirm('确定要清空所有签到数据？此操作不可撤销。')) return;
        lsRemove('aihot_checkin_v1');
        store = {};
        refresh();
        notify('签到数据已清空', 'info');
      });
    }

    var exps = $all('.v2-export');
    for (var ei = 0; ei < exps.length; ei++) {
      if (exps[ei]._checkinBound) continue;
      exps[ei]._checkinBound = true;
      exps[ei].addEventListener('click', function () { exportCheckin(); });
    }

    function exportCheckin() {
      var snap = readStore();
      if (!Object.keys(snap).length) { notify('暂无签到数据可导出', 'info'); return; }
      var blob = new Blob([JSON.stringify(snap, null, 2)], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = 'aihot-checkin-' + (todayUTC8() || 'data') + '.json';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      // 与 click 存在竞态，立即释放会拿到空文件
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      notify('数据已导出', 'success');
    }

    refresh();
  }

  /* ---------- 5. 卡片「复制链接」浮出按钮 ---------- */
  // #466（2026-10-18）：支持 root 容器参数——more pane 懒挂载后由 mountMorePane()
  // 传入 new pane 补绑定，避免全量重扫重复注入（每卡已 append 的按钮不可再追加）。
  function initCopyLinks(root) {
    if (window.matchMedia && window.matchMedia('(hover: none)').matches) return;  // 触摸设备不注入

    $all('.v2-card', root || document).forEach(function (card) {
      if (card.querySelector('.copy-link')) return;   // #466：幂等，已注入跳过
      var linkEl = card.querySelector('.v2-read') || card.querySelector('.v2-title a');
      if (!linkEl) return;
      var url = linkEl.getAttribute('href');
      if (!url) return;
      var btn = make('button', 'copy-link');
      btn.type = 'button';
      btn.textContent = '复制链接';
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        function done(ok) {
          btn.textContent = ok ? '已复制 ✓' : '复制失败';
          setTimeout(function () { btn.textContent = '复制链接'; }, 1400);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(function () { done(true); },
            function () { done(fallbackCopy(url)); });
        } else {
          done(fallbackCopy(url));
        }
      });
      card.appendChild(btn);
    });
  }

  /* ---------- 6. 旧日分组懒挂载 ---------- */
  function initLazyDays() {
    var lazy = $all('.v2-day[data-lazy="1"]');
    if (!lazy.length) return;

    function reveal(day) {
      var cards = day.querySelector('.v2-cards');
      if (cards) cards.style.display = '';
      day.removeAttribute('data-lazy');
    }

    if (!('IntersectionObserver' in window)) {
      lazy.forEach(reveal);   // 兜底：无 IO 直接全部展开
      return;
    }
    lazy.forEach(function (day) {
      var cards = day.querySelector('.v2-cards');
      if (cards) cards.style.display = 'none';   // 初始折叠
    });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          reveal(entry.target);
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '200px' });
    lazy.forEach(function (day) { io.observe(day); });
  }

  /* ---------- 7. 回顶 ---------- */
  function initTop() {
    var top = document.getElementById('v2top');
    if (!top) return;
    var ticking = false;
    function onScroll() {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        if (window.pageYOffset > 400) top.classList.add('is-show');
        else top.classList.remove('is-show');
        ticking = false;
      });
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    top.addEventListener('click', function (ev) {
      ev.preventDefault();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  /* ---------- 启动 ---------- */
  /* ---------- 9. 锚点跨分区路由 ----------
     站内链接（如「更多内容」磁贴 → #fund）目标位于非激活分区内时，
     直接滚动是看不到内容的（分区 display:none）。故先切分区再滚动。 */
  function initAnchorRouting() {
    document.addEventListener('click', function (ev) {
      try {
        var t = ev.target;
        var a = t && t.closest ? t.closest('a[href^="#"]') : null;
        if (!a) return;
        var href = a.getAttribute('href') || '';
        if (href === '' || href === '#') return;          // 回顶按钮由 initTop 处理
        var el = document.getElementById(href.slice(1));
        if (!el) return;                                  // 目标不存在 → 交回默认行为
        // 锚点可能落在分类 pane 内（无 data-pane），需向上找到所属的一级 pane
        var pane = el.closest ? el.closest('.v2-pane[data-pane]') : null;
        if (!pane) return;
        if (pane.classList.contains('is-on')) return;         // 已在激活分区
        ev.preventDefault();
        var key = pane.getAttribute('data-pane');
        if (key) {
          var seg = document.querySelector('.v2-seg-btn[data-pane="' + key + '"]');
          if (seg) seg.click();                           // 复用 setPane（持久化 + subnav 重建）
        }
        requestAnimationFrame(function () {
          var y = el.getBoundingClientRect().top + window.pageYOffset - headOffset();
          window.scrollTo({ top: y > 0 ? y : 0, behavior: 'smooth' });
          if (window.history && history.replaceState) {
            history.replaceState(null, '', '#' + href.slice(1));
          }
        });
      } catch (e) {}
    }, false);
  }

  /* ---------- 分类导航（侧边栏 + 移动抽屉 + 子类筛选 + 加载更多）---------- */

  // 分类 pane 切换：仅在「分类浏览」分区内部生效，不干扰一级分区切换
  function showCat(catKey, subKey) {
    var content = document.getElementById('v2content');
    if (!content) return;
    var panes = $all('.v2-pane[data-cat]', content);
    if (!panes.length) return;
    var target = null;
    panes.forEach(function (p) {
      var on = p.getAttribute('data-cat') === catKey;
      p.classList.toggle('is-on', on);
      if (on) target = p;
    });
    if (!target) {
      panes[0].classList.add('is-on');
      target = panes[0];
    }
    // 2026-10-21 (A-fix): lazy-load category — clone EVERY .v2-cat-sec template
    // independently into that section's own .v2-grid-stage, mounting tpl.content
    // directly (no extra wrapper div — template content already has .v2-grid root).
    // Fixes: (1) sections after the first were never cloned → empty card area
    //        (2) nested .v2-grid wrapper → single column + right whitespace
    if (target && target.dataset.lazy === '1' && target.dataset.loaded !== '1') {
      var _secs = $all('.v2-cat-sec', target);
      for (var i = 0; i < _secs.length; i++) {
        var _sec = _secs[i];
        var _stage = _sec.querySelector('.v2-grid-stage');
        if (!_stage) continue;
        var _tpls = $all('template[data-page]', _sec);
        for (var j = 0; j < _tpls.length; j++) {
          var _tpl = _tpls[j];
          var _pg = _tpl.getAttribute('data-page') || '1';
          if (_stage.querySelector('.v2-grid[data-page="' + _pg + '"]')) { _tpl.remove(); continue; }
          _stage.appendChild(_tpl.content.cloneNode(true));
          _tpl.remove();
        }
        // 仅显示第 1 页，其余页默认隐藏（与 applyPage 的翻页状态一致）
        var _gl = $all('.v2-grid[data-page]', _stage);
        for (var k = 0; k < _gl.length; k++) {
          _gl[k].hidden = (parseInt(_gl[k].getAttribute('data-page'), 10) !== 1);
        }
      }
      target.dataset.loaded = '1';
    }
    // 侧边栏选中态
    $all('.v2-nav-item').forEach(function (li) {
      li.classList.toggle('is-on', li.getAttribute('data-cat') === target.getAttribute('data-cat'));
    });
    // 抽屉内选中态（移动端同一份 DOM 的副本）
    $all('#v2navdrawer-inner .v2-nav-item').forEach(function (li) {
      li.classList.toggle('is-on', li.getAttribute('data-cat') === target.getAttribute('data-cat'));
    });
    applySubFilter(target, subKey || '');
    markSubActive(target, subKey || '');
    // 分类页内的分类色需作用到 pane 上（供 tab / load按钮 / 卡片左边框取用）
    content.style.setProperty('--cat-color', target.style.getPropertyValue('--cat-color') || 'var(--v2-accent)');
    setupCatSpy();
    // 侧栏与抽屉内的选中项：长列表时需滚动到可视区
    requestAnimationFrame(function () {
      ensureNavVisible('side');
      ensureNavVisible('drawer');
    });
    return target;
  }

  // 二级子类导航高亮：与当前筛选的tab 保持一致
  function markSubActive(pane, subKey) {
    var catKey = pane ? pane.getAttribute('data-cat') : '';
    $all('.v2-nav-sub').forEach(function (a) {
      var on = a.getAttribute('data-cat') === catKey &&
               (a.getAttribute('data-sub') || '') === (subKey || '');
      a.classList.toggle('is-on', on);
    });
  }

  // 平滑滚动到指定元素（考虑吸顶头部高度，避免被遮住）
  function scrollToEl(el) {
    if (!el) return;
    var y = el.getBoundingClientRect().top + window.pageYOffset - headOffset() - 12;
    window.scrollTo({ top: y > 0 ? y : 0, behavior: 'smooth' });
  }

  // 子类筛选：按 data-sub 显隐分组，并同步 tab 选中态
  function applySubFilter(pane, subKey) {
    if (!pane) return;
    var secs = $all('.v2-cat-sec', pane);
    secs.forEach(function (sec) {
      sec.hidden = !!subKey && sec.getAttribute('data-sub') !== subKey;
    });
    var tabs = $all('.v2-tabs .v2-tab', pane);
    tabs.forEach(function (t) {
      var on = (t.getAttribute('data-sub') || '') === (subKey || '');
      t.classList.toggle('is-on', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  function currentCat() {
    var on = $('.v2-pane[data-cat].is-on');
    return on ? on.getAttribute('data-cat') : '';
  }

  function currentSub() {
    var on = $('.v2-pane[data-cat].is-on .v2-tabs .v2-tab.is-on');
    return on ? (on.getAttribute('data-sub') || '') : '';
  }

  function initCats() {
    var content = document.getElementById('v2content');
    if (!content) return;

    // 默认激活首个分类
    var first = $('.v2-pane[data-cat]', content);
    if (first) showCat(first.getAttribute('data-cat'), '');

    // 分类点击（事件委托：同时覆盖侧边栏与抽屉副本）
    document.addEventListener('click', function (ev) {
      /* 一级分类：切到该分类 + 清空子类筛选 + 滚动到分类头
         二级子类：切到该分类 + 应用该子类筛选 + 滚动到该分组
         ——两级都必须真实滚动，否则会出现「点了没反应」的错觉。 */
      var subLink = ev.target.closest ? ev.target.closest('.v2-nav-sub') : null;
      if (subLink) {
        ev.preventDefault();
        var scat = subLink.getAttribute('data-cat');
        var ssub = subLink.getAttribute('data-sub') || '';
        var pane2 = showCat(scat, ssub);
        closeDrawer();
        requestAnimationFrame(function () {
          var sec = pane2 ? pane2.querySelector('.v2-cat-sec[data-sub="' + ssub + '"]') : null;
          scrollToEl(sec && !sec.hidden ? sec : pane2);
        });
        if (history.replaceState) history.replaceState(null, '', '#' + scat + '-' + ssub);
        return;
      }
      var link = ev.target.closest ? ev.target.closest('.v2-nav-link') : null;
      if (link) {
        ev.preventDefault();
        var cat = link.getAttribute('data-cat');
        var pane1 = showCat(cat, '');
        closeDrawer();
        requestAnimationFrame(function () {
          scrollToEl(pane1 ? pane1.querySelector('.v2-cat-head') : null);
        });
        if (history.replaceState) history.replaceState(null, '', '#cat-' + cat);
        return;
      }
      // 子类筛选 tab
      var tab = ev.target.closest ? ev.target.closest('.v2-pane[data-cat] .v2-tabs .v2-tab') : null;
      if (tab) {
        ev.preventDefault();
        var pane = tab.closest('.v2-pane[data-cat]');
        applySubFilter(pane, tab.getAttribute('data-sub') || '');
        return;
      }
      /* 文章列表页码翻页（2026-10-13 起，替代原「加载更多」无限滚动）。
         服务端已把全部页渲染进 DOM（每页一层 <div class="v2-grid" data-page="N">），
         本页只显示第 N 页，其余隐藏。翻页纯前端切换，零网络请求，
         与站点「单文件、零请求」架构一致。
         所有页都渲染，所以翻页后不会重新排序/分页错位。 */
      var pagerBtn = ev.target.closest ? ev.target.closest('.v2-pager .v2-page') : null;
      if (pagerBtn) {
        ev.preventDefault();
        var nav = pagerBtn.closest('.v2-pager');
        var sec = nav ? nav.closest('.v2-cat-sec') : null;
        if (!sec) return;
        var total = parseInt(nav.getAttribute('data-total') || '1', 10) || 1;
        var cur = parseInt(nav.getAttribute('data-cur') || '1', 10) || 1;
        var sel = pagerBtn.getAttribute('data-page');
        if (sel === 'prev') cur -= 1;
        else if (sel === 'next') cur += 1;
        else if (sel) cur = parseInt(sel, 10) || 1;
        else return;
        if (cur < 1) cur = 1;
        if (cur > total) cur = total;
        applyPage(sec, nav, cur);
        return;
      }
    }, false);

    /* 页码切换核心：显示第 n 页，隐藏其余页，重绘页码（含当前页高亮、
       首尾页码在跨页 5 页以上时折叠为「…」）。 */
    function applyPage(sec, nav, n) {
      // P1-1 (2026-10-16): stage + <template> paging. Page 1 is static in
      // .v2-grid-stage; pages 2..N are cloned from <template data-page="N">
      // on demand and cached in stage once visited (zero network).
      var stage = sec.querySelector('.v2-grid-stage');
      if (stage) {
        if (!stage.querySelector('.v2-grid[data-page="' + n + '"]')) {
          var tpl = sec.querySelector('template[data-page="' + n + '"]');
          if (tpl && tpl.content) stage.appendChild(tpl.content.cloneNode(true));
        }
        var gl = $all('.v2-grid[data-page]', stage);
        for (var i = 0; i < gl.length; i++) {
          gl[i].hidden = (parseInt(gl[i].getAttribute('data-page'), 10) !== n);
        }
      } else {
        var grids = $all('.v2-grid[data-page]', sec);
        for (var i = 0; i < grids.length; i++) {
          var p = parseInt(grids[i].getAttribute('data-page'), 10);
          if (p === n) grids[i].hidden = false;
          else grids[i].hidden = true;
        }
      }
      nav.setAttribute('data-cur', String(n));
      // 页码列表重绘
      var pagesBox = nav.querySelector('.v2-pager-pages');
      if (pagesBox) {
        var total = parseInt(nav.getAttribute('data-total') || '1', 10) || 1;
        var cat = nav.getAttribute('data-cat') || '';
        pagesBox.innerHTML = buildPagerHTML(cat, total, n);
      }
      // 翻页后把分类头滚回顶部，便于继续浏览
      var head = sec.querySelector('.v2-cat-head');
      if (head) scrollToEl(head);
    }

    function buildPagerHTML(cat, total, cur) {
      var shown = [];
      if (total <= 9) {
        for (var i = 1; i <= total; i++) shown.push(i);
      } else {
        var cand = [1, cur - 1, cur, cur + 1, total];
        for (var j = 0; j < cand.length; j++) {
          var p = cand[j];
          if (p >= 1 && p <= total && shown.indexOf(p) === -1) shown.push(p);
        }
        shown.sort(function (a, b) { return a - b; });
      }
      var html = '';
      // 上一页
      html += (cur > 1)
        ? '<a class="v2-page v2-page-edge" href="#cat-' + cat + '" data-page="prev" aria-label="上一页">&lsaquo;</a>'
        : '<span class="v2-page v2-page-edge is-disabled" aria-disabled="true">&lsaquo;</span>';
      var prev = 0;
      for (var k = 0; k < shown.length; k++) {
        var p = shown[k];
        if (prev && p - prev > 1) html += '<span class="v2-page-gap">&hellip;</span>';
        var cls = 'v2-page' + (p === cur ? ' is-cur' : '');
        html += '<a class="' + cls + '" href="#cat-' + cat + '" data-page="' + p + '"'
          + (p === cur ? ' aria-current="page"' : '') + '>' + p + '</a>';
        prev = p;
      }
      // 下一页
      html += (cur < total)
        ? '<a class="v2-page v2-page-edge" href="#cat-' + cat + '" data-page="next" aria-label="下一页">&rsaquo;</a>'
        : '<span class="v2-page v2-page-edge is-disabled" aria-disabled="true">&rsaquo;</span>';
      return html;
    }

    // 移动端抽屉：把侧边栏导航克隆一份，避免维护两套 DOM
    var drawer = document.getElementById('v2navdrawer');
    var drawerInner = document.getElementById('v2navdrawer-inner');
    var sideList = document.querySelector('.v2-side .v2-nav-list');
    if (drawer && drawerInner && sideList) {
      drawerInner.appendChild(sideList.cloneNode(true));
      drawerInner.appendChild(buildDrawerSettings());
    }
    var toggle = document.getElementById('v2navtoggle');
    if (toggle && drawer) {
      toggle.addEventListener('click', function () {
        var open = !drawer.hidden;
        drawer.hidden = open;
        toggle.setAttribute('aria-expanded', open ? 'false' : 'true');
        if (open) closeDrawer();
        else openDrawer(drawer, toggle);
      });
    }
    // 视口变化（旋转 / 地址栏收缩）后头部高度会变，需重算抽屉的定位基准
    var onResize = function () { if (drawer && !drawer.hidden) syncDrawerTop(drawer); };
    window.addEventListener('resize', onResize);
    window.addEventListener('orientationchange', onResize);
    if (window.visualViewport) window.visualViewport.addEventListener('resize', onResize);
    // ⚠️ 背景滚动已锁，抽屉是唯一的滚动上下文 → 必须提供 Esc 退出，
    // 否则键盘用户和误触场景下没有关闭途径。
    document.addEventListener('keydown', function (ev) {
      if ((ev.key === 'Escape' || ev.keyCode === 27) && drawer && !drawer.hidden) {
        closeDrawer();
      }
    }, false);
    // 点击抽屉外的空白区域也关闭（点导航项/风格面板由各自的处理逻辑负责）
    document.addEventListener('click', function (ev) {
      if (!drawer || drawer.hidden) return;
      // ⚠️ 风格面板在抽屉内部就地展开，点它不能关抽屉 ——
      //    否则用户想选风格时抽屉先被关掉，点了没反应。
      if (ev.target.closest && ev.target.closest('#v2navdrawer, #v2navtoggle')) return;
      if (ev.target.closest && ev.target.closest('.v2-style-panel')) return;
      closeDrawer();
    }, false);
  }

  /* 抽屉改为 position:fixed 后，其定位基准是「头部实际高度」。
     头部高度随断点变化（桌面 54px / 移动换行后约 105px），
     写死 CSS 值必然对不上 → 每次打开与视口变化时按实测值写入
     `--v2-drawer-top` 自定义属性。 */
  function syncDrawerTop(drawer) {
    var head = document.getElementById('v2head');
    if (!head) return;
    var h = Math.round(head.getBoundingClientRect().height);
    if (h > 0) document.documentElement.style.setProperty('--v2-drawer-top', h + 'px');
  }

  /* 打开抽屉：写定位基准 + 锁背景滚动。
     背景滚动必须锁 —— 否则在抽屉内滑到底会连带滚动背后的长列表，
     视觉上像"抽屉没动"，用户会以为滑不动。 */
  var drawerLockY = 0;
  function openDrawer(drawer, toggle) {
    syncDrawerTop(drawer);
    drawer.scrollTop = 0;
    // 分区行选中态必须在这里重算：抽屉行是一次性创建的，
    // 用户可能先切了分区再开抽屉，不同步会显示过期的 is-on。
    try { syncDrawerPaneState(); } catch (e) {}
    document.documentElement.classList.add('v2-drawer-open');
    // iOS Safari 上 html/body 的 overflow:hidden 不生效，需 position:fixed 兜底
    drawerLockY = window.pageYOffset || document.documentElement.scrollTop || 0;
    if (iOS()) {
      document.body.style.position = 'fixed';
      document.body.style.top = (-drawerLockY) + 'px';
      document.body.style.left = '0';
      document.body.style.right = '0';
    }
    try { toggle.focus({ preventScroll: true }); } catch (e) {}
  }

  function closeDrawer() {
    var d = document.getElementById('v2navdrawer');
    var t = document.getElementById('v2navtoggle');
    if (d && !d.hidden) {
      d.hidden = true;
      if (t) t.setAttribute('aria-expanded', 'false');
    }
    document.documentElement.classList.remove('v2-drawer-open');
    // 收起风格面板，避免下次打开抽屉时残留展开态
    if (window.AIHOT_STYLE_CLOSE_PANELS) {
      try { window.AIHOT_STYLE_CLOSE_PANELS(); } catch (e) {}
    }
    if (iOS()) {
      document.body.style.position = '';
      document.body.style.top = '';
      document.body.style.left = '';
      document.body.style.right = '';
      // 还原被 position:fixed 吞掉的滚动位置，否则页面"跳回顶部"
      if (drawerLockY) window.scrollTo(0, drawerLockY);
    }
  }

  function iOS() {
    return /iP(hone|ad|od)/.test(navigator.userAgent)
      || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  }

  /* 移动端抽屉底部的「设置区」：深浅色 + 主题风格 + 我的收藏。
     ⚠️ 为什么要这��：头部三个图标按钮在 430px 下 min-content 合计 214px，
     而工具区只剩 86px —— overflow:hidden 把它们整体推出视口（实测 x=406~546），
     用户看得见却点不到。移动端本就该用「抽屉收纳次要控件」的形态。
     桌面端（≥641px）该块 display:none，不影响原布局。 */
  function buildDrawerSettings() {
    var box = make('div', 'v2-drawer-settings');
    box.id = 'v2drawer-settings';
    var cap = make('p', 'v2-drawer-cap');
    cap.textContent = '外观';
    box.appendChild(cap);

    // #476 2026-11-12：原「深浅色」+「主题风格」两行合并为一行「外观」入口。
    // 交付标准「外观入口只占 1 个位置」在桌面头部与移动抽屉上都成立；
    // 点开展开的两行由 buildAppearancePanel() 提供，与头部同一份实现。
    var aBtn = make('button', 'v2-drawer-row');
    aBtn.type = 'button';
    aBtn.setAttribute('data-v2-appearance-btn', '');
    aBtn.setAttribute('aria-haspopup', 'true');
    aBtn.setAttribute('aria-expanded', 'false');
    var aIco = make('span', 'v2-drawer-ico');
    aIco.setAttribute('aria-hidden', 'true');
    aIco.textContent = '🎨';
    var aTx = make('span', 'v2-drawer-tx');
    aTx.textContent = '外观';
    var aVal = make('span', 'v2-drawer-val');
    var atm = readTheme();
    aVal.textContent = atm === 'dark' ? '深色' : atm === 'light' ? '浅色' : '跟随系统';
    aBtn.appendChild(aIco); aBtn.appendChild(aTx); aBtn.appendChild(aVal);

    // 外观面板（抽屉内改为内联展开，见 CSS .v2-drawer-settings .v2-appearance-panel）
    var aPanel = buildAppearancePanel();
    aBtn._v2aPanel = aPanel;

    // 我的收藏
    var bRow = make('a', 'v2-drawer-row');
    // 白闪修复 2026-10-16：站内链接同标签导航，不再开新标签
    bRow.href = '/web/bookmarks.html';
    var bIco = make('span', 'v2-drawer-ico');
    bIco.setAttribute('aria-hidden', 'true');
    bIco.textContent = '🔖';
    var bTx = make('span', 'v2-drawer-tx');
    bTx.textContent = '我的收藏';
    bRow.appendChild(bIco); bRow.appendChild(bTx);

    // DIY 专栏（2026-10-10 新增）
    // 为什么加：移动端分区条（.v2-seg）在窄屏是第二行横向滚动条，
    // 用户报「我的DIY专栏在手机端不显示」。实测 pane 本身正常（10 张卡、
    // 高 2263px、按钮在视口内），但抽屉里 12 个链接**全是 #cat-* 分类锚点**，
    // 一个分区入口都没有；而分区条第 1 项之外的都要横向滚动才看得到
    // → 等于没有入口。这里把**所有**一级分区全部补进抽屉。
    // ⚠️ 新增一级分区时必须同步这里，否则窄屏又变成「不可达」——
    //   分区条第 1 项之外都要横向滚动才看得到，抽屉是唯一稳定入口。
    var PANES = [
      ['server-diy', '🛠', 'DIY 专栏'],
      ['timeline', '🕘', '今日速览'],
      ['rank', '🏆', '推荐榜'],
      ['cats', '🗂', '分类浏览'],
      ['archive', '🗃', '全量归档'],
      ['more', '🧰', '工具与签到'],
      // P2-1a：stats 从主导航降级后，抽屉是它唯一的稳定入口 ——
      // 原列表里没有 stats，若直接删主导航按钮会让该页彻底不可达。
      ['stats', '📊', '站点统计'],
    ];
    var pcap = make('p', 'v2-drawer-sub');
    pcap.textContent = '内容分区';
    box.appendChild(pcap);
    PANES.forEach(function (p) {
      var r = make('button', 'v2-drawer-row v2-drawer-pane');
      r.type = 'button';
      r.setAttribute('data-v2-drawer-pane', p[0]);
      var ic = make('span', 'v2-drawer-ico');
      ic.setAttribute('aria-hidden', 'true');
      ic.textContent = p[1];
      var tx = make('span', 'v2-drawer-tx');
      tx.textContent = p[2];
      r.appendChild(ic); r.appendChild(tx);
      box.appendChild(r);
    });

    box.appendChild(aBtn);
    box.appendChild(aPanel);
    box.appendChild(bRow);
    return box;
  }

  /* 抽屉里 5 个分区行的选中态同步。
     ⚠️ 必须每次开抽屉时重算：抽屉行是 buildDrawerSettings() 一次性创建的，
     之后切分区（点 seg 按钮 / 深链 #pane）都不会更新它们的 is-on。 */
  function syncDrawerPaneState() {
    var cur = $('.v2-pane[data-pane].is-on');
    var key = cur ? cur.getAttribute('data-pane') : '';
    $all('.v2-drawer-row.v2-drawer-pane').forEach(function (r) {
      var on = r.getAttribute('data-v2-drawer-pane') === key;
      r.classList.toggle('is-on', on);
      r.setAttribute('aria-current', on ? 'true' : 'false');
    });
  }

  /* 分类区 scroll-spy：滚动时高亮侧边栏当前所在分类。
     判定用「分类头的顶边是否越过吸顶线」，与 subnav 的 scroll-spy 同思路，
     但独立实现 —— 侧边栏高亮的是一级分类，subnav 高亮的是子类分组。 */
  var catSpy = null;

  function setupCatSpy() {
    if (catSpy) { catSpy.disconnect(); catSpy = null; }
    if (!('IntersectionObserver' in window)) return;
    var panes = $all('.v2-pane[data-cat]');
    if (!panes.length) return;
    catSpy = new IntersectionObserver(function () {
      var line = headOffset() + 24;
      var panesAll = $all('.v2-pane[data-cat]');
      // 取最后一个「顶边已越过吸顶线」的分类 = 当前阅读位置
      var active = null;
      panesAll.forEach(function (p) {
        if (!p.classList.contains('is-on')) return;
        if (p.getBoundingClientRect().top <= line) active = p;
      });
      // 页面刚滚到底部时，最后一个分类可能始终未越过吸顶线 → 兜底取最后一个
      if (!active) {
        panesAll.forEach(function (p) { if (p.classList.contains('is-on')) active = p; });
      }
      if (!active) return;
      var key = active.getAttribute('data-cat');
      $all('.v2-nav-item').forEach(function (li) {
        li.classList.toggle('is-on', li.getAttribute('data-cat') === key);
      });
      $all('#v2navdrawer-inner .v2-nav-item').forEach(function (li) {
        li.classList.toggle('is-on', li.getAttribute('data-cat') === key);
      });
    }, { rootMargin: '-' + (headOffset() + 24) + 'px 0px -60% 0px', threshold: 0 });
    panes.forEach(function (p) { catSpy.observe(p); });
  }

  /* ---------- 侧栏固定：subnav 高度同步 + 滚动位置记忆 + 选中项可见 ---------- */

  /* ① 实时把 subnav 高度写进 --v2-subnav-h。
     侧栏 sticky 的 top 依赖该变量，而 subnav 是 JS 动态注入的、
     数量随分区变化，高度不是常量 —— 靠 CSS 兜底 0px 会让侧栏
     吸顶后陷进 subnav 下方被遮住一截，视觉上就是"位置跳了"。 */
  var subnavRO = null;

  function syncSubnavH() {
    // 2026-10-21：subnav 已移除，恒写 0（侧栏/抽屉 calc 兜底即 0，无副作用）
    var root = document.documentElement;
    root.style.removeProperty('--v2-subnav-h');
  }

  function initSubnavSync() {
    syncSubnavH();
    var sn = document.getElementById('v2subnav');
    if (!sn) return;
    if (typeof ResizeObserver !== 'undefined') {
      subnavRO = new ResizeObserver(function () { syncSubnavH(); });
      subnavRO.observe(sn);
    } else {
      // 退化方案：窗口尺寸变化时重算（覆盖大多数场景）
      window.addEventListener('resize', syncSubnavH);
    }
    // subnav 内容被替换（buildSubnav 重建）后也要重算
    window.addEventListener('load', syncSubnavH);
  }

  /* ③ 记忆每个一级分区的滚动位置。
     侧栏在 .v2-pane[data-pane="cats"] 内，切走时整个 pane 被 display:none，
     返回时浏览器已丢失滚动位置 → 侧栏回到文档流顶部，看起来"跳了一下"。
     做法：切走前记录 scrollY，切回时在 rAF 里还原。 */
  var paneScroll = {};

  function rememberPaneScroll(pane) {
    paneScroll[pane] = window.pageYOffset;
  }

  function restorePaneScroll(pane) {
    var y = paneScroll[pane];
    if (typeof y !== 'number' || y <= 0) return false;
    requestAnimationFrame(function () {
      window.scrollTo({ top: y, behavior: 'auto' });
    });
    return true;
  }

  /* 长列表时把侧栏内的选中项滚动到可视区域。
     侧栏自身 overflow-y:auto，分类多时选中项可能在可视区之外。 */
  function ensureNavVisible(scope) {
    var box = scope === 'drawer'
      ? document.querySelector('#v2navdrawer-inner')
      : document.querySelector('.v2-side-sticky');
    if (!box) return;
    // 容器不可见时不计算 —— 避免每次分区切换都白跑一次 reflow
    var cs = window.getComputedStyle(box);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    var target = box.querySelector('.v2-nav-sub.is-on') || box.querySelector('.v2-nav-item.is-on > .v2-nav-link');
    if (!target) return;
    var tb = target.getBoundingClientRect();
    var bb = box.getBoundingClientRect();
    // 已经完整可见则不动，避免无意义的滚动抖动
    if (tb.top >= bb.top + 4 && tb.bottom <= bb.bottom - 4) return;
    box.scrollTop += (tb.top - bb.top) - (bb.height - tb.height) / 2;
  }

  /* ---------- 排版模式：卡片 / 列表 ---------- */
  /* 状态挂在 <html data-view>，CSS 纯选择器切换 —— 不重排 DOM，
     因此不需要重新扫描卡片，分享/收藏按钮也不受影响。
     偏好存 localStorage，刷新与跨页保持。 */
  function applyView(mode, persist) {
    var m = mode === 'list' ? 'list' : 'grid';
    document.documentElement.setAttribute('data-view', m);
    $all('.v2-mode-btn').forEach(function (b) {
      var on = b.getAttribute('data-mode') === m;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    if (persist !== false) {
      try { ssSet('aihot_v2_view', m); } catch (e) {}
    }
  }

  function initView() {
    var saved = null;
    try { saved = ssGet('aihot_v2_view'); } catch (e) {}
    applyView(saved === 'list' ? 'list' : 'grid', false);
    // 事件委托：切换器可能在多个分类头里，一次监听覆盖全部
    document.addEventListener('click', function (ev) {
      var b = ev.target.closest ? ev.target.closest('.v2-mode-btn') : null;
      if (!b) return;
      ev.preventDefault();
      applyView(b.getAttribute('data-mode'), true);
    }, false);
  }

  /* ---------- 12. 宽屏站内文章链接 → 新标签页 ---------- */
  /* 2026-10-21：用户希望点文章链接在新标签打开。
     按视口宽度分流（719px 分界，与全站媒体查询一致）：
       · 宽屏（PC 桌面）→ 新标签页：不丢上下文、无移动端白底首绘。
       · 窄屏（手机）  → 同标签：保住 2026-10-16 的暗色「白闪修复」。
     回调内实时判宽度（不依赖 matchMedia 监听）→ 窗口跨越断点时无需
     摘挂监听，也不会出现「摘不掉」的残留。事件委托而非给链接加属性：
     懒加载克隆出的卡片无需重扫即可覆盖，也不动 renderers.py 静态输出。 */
  function isArticleHref(href) {
    if (!href) return false;
    if (href.charAt(0) !== '/') return false;                // 外链 / 协议相对 / 锚点
    if (href.indexOf('/web/') !== 0) return false;           // 只处理站内
    if (href.charAt(href.length - 1) === '/') return false;  // 首页 /web/
    if (href.indexOf('/web/bookmarks.html') === 0) return false;  // 功能性页面同标签
    if (!/\.html(\?|$|#)/.test(href)) return false;        // 只要 .html 文章页
    return true;
  }

  function initNewTabLinks() {
    if (window.__v2NewTabBound) return;   // 幂等
    window.__v2NewTabBound = true;
    document.addEventListener('click', function (ev) {
      // 窄屏：完全不动，保住白闪修复
      if (window.innerWidth < 720) return;
      var a = ev.target && ev.target.closest ? ev.target.closest('a') : null;
      if (!a) return;
      if (a.getAttribute('target')) return;      // 已显式声明（外链等）不干预
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
      var href = a.getAttribute('href') || '';
      // 优先认 renderers 静态标记；无标记时按站内 mp- 文章兜底
      var mark = a.getAttribute('data-v2-newtab');
      if (mark === null) {
        if (!isArticleHref(href)) return;
      } else if (mark !== '1') {
        return;
      }
      a.setAttribute('target', '_blank');        // 站内内容链接：宽屏开新标签
      a.setAttribute('rel', 'noopener noreferrer');
    }, true);   // 捕获阶段，早于其他 click 处理器
  }

  /* ---------- 归档折叠区按需加载（2026-10-31 首屏瘦身） ----------
   * 折叠列表默认关闭，此前 2147 条 <li> 内联在 index.html 里，占首页 gzip 的 37%。
   * 现在构建期写到 data/archive-more.json，首次展开才拉取并渲染。
   * 约束：只渲染一次（_loaded）、超时 10s、失败给可重试提示、展开状态不丢。
   */
  function initArchiveFold() {
    var det = document.getElementById('archive-fold');
    if (!det || det.dataset.foldBound === '1') return;
    det.dataset.foldBound = '1';
    var list = document.getElementById('archive-fold-list');
    var src = det.getAttribute('data-more-src');
    if (!list || !src) return;
    var loaded = false;

    function esc2(x) {
      return String(x == null ? '' : x).replace(/&/g, '&amp;').replace(/</g, '&lt;')
        .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }
    function render(items) {
      var frag = document.createDocumentFragment();
      items.forEach(function (it) {
        var li = document.createElement('li');
        li.className = 'v2-fold-item';
        var a = document.createElement('a');
        a.href = it.url;
        if (it.newtab) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
        if (it.chip) {
          var chip = document.createElement('span');
          chip.className = 'v2-fold-chip';
          chip.textContent = it.chip;
          a.appendChild(chip);
        }
        if (it.day) {
          var dt = document.createElement('span');
          dt.className = 'v2-fold-date';
          dt.textContent = it.day;
          a.appendChild(dt);
        }
        a.appendChild(document.createTextNode(it.title || it.url));
        li.appendChild(a);
        frag.appendChild(li);
      });
      list.innerHTML = '';
      list.appendChild(frag);
      loaded = true;
    }
    function fail(msg) {
      list.innerHTML = '<li class="v2-fold-loading">' + esc2(msg) +
        ' <button type="button" class="v2-fold-retry">重试</button></li>';
      var btn = list.querySelector('.v2-fold-retry');
      if (btn) btn.addEventListener('click', function () { det.open = true; load(); });
    }
    function load() {
      if (loaded) return;
      if (!window.fetch) { fail('当前浏览器不支持按需加载'); return; }
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 10000);
      list.innerHTML = '<li class="v2-fold-loading">加载中…</li>';
      fetch(src, { signal: ctrl ? ctrl.signal : undefined, cache: 'no-cache' })
        .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function (j) {
          clearTimeout(timer);
          var items = (j && j.items) || [];
          if (!items.length) { fail('暂无归档条目'); return; }
          render(items);
        })
        .catch(function () {
          clearTimeout(timer);
          if (det.open) fail('归档加载失败');
        });
    }
    det.addEventListener('toggle', function () { if (det.open) load(); });
  }

  function init() {
    [initTheme, initAppearance, initView, initSubnavSync, initSeg, initCats, initAnchorRouting, initCheckin, initCopyLinks, initLazyDays, initTop, initNewTabLinks, initArchiveFold]
      .forEach(function (fn) {
        try { fn(); } catch (e) { notify('初始化异常: ' + fn.name, 'error'); }
      });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* 2026-10-20 页脚导航直达：点「友情链接」切 pane 后滚到目标区块 */
(function(){
  document.addEventListener('click', function(e){
    var a = e.target && e.target.closest ? e.target.closest('[data-jump]') : null;
    if (!a) return;
    var id = a.getAttribute('data-jump');
    if (!id) return;
    setTimeout(function(){
      var el = document.getElementById(id);
      if (!el) return;
      try { el.scrollIntoView({behavior:'instant', block:'start'}); }
      catch (err) { window.scrollTo(0, el.getBoundingClientRect().top + window.pageYOffset - 56); }
    }, 420);
  }, true);
})();

