/*
 * style-switch.js — 主题风格切换器（data-style 四选一）
 *
 * 为什么独立成文件
 * ----------------
 * 首页（aihot-v2.js）与书架页（bookmarks.html）都需要同一套「读→应用→持久化→面板」逻辑。
 * 若在两处各写一份，必然重演 2026-10-09 的坑：书架页曾用 aihot_v2_theme 而主站用
 * aihot_theme_v3，用户在书架页切主题回首页就被覆盖，**设置静默丢失**。
 * 风格逻辑同理 → 收敛为唯一实现，两页都只负责放一个按钮。

 * 契约
 * ----
 * 1) 存储键固定 `aihot_style_v1`，值与 tools/gen_theme_layer.py 的 STYLE_ORDER 一致；
 *    非法值一律回落 'tech'（与 :root 基础令牌相同，不会闪）。
 * 2) 页面只需提供入口：`<button ... data-v2-style-btn>`，面板由本脚本运行时创建。
 * 3) ⚠️ 多实例铁律（见 spec/dom-contract.md §7）：一律 $all + data-*，
 *    禁止 getElementById / querySelector 单选 —— 页面出现第二份入口时，
 *    单选只会绑到 DOM 中第一次出现的那个，用户点的那份永远无反应、且零报错。
 * 4) 与 data-theme（明暗）正交：本脚本不碰 data-theme。
 * 5) 防闪烁由各页 head 内的 THEME_BOOT 负责（首屏前写好 data-style），
 *    本脚本只负责交互与二次应用。
 */
(function () {
  'use strict';

  var KEY = 'aihot_style_v1';
  var LIST = [
    { k: 'tech', n: '科技渐变', d: '蓝紫渐变 · 玻璃质感', sw: 'linear-gradient(135deg,#2563eb,#7c3aed)' },
    { k: 'minimal', n: '极简黑白', d: '近单色 · 直角 · 大留白', sw: 'linear-gradient(135deg,#f4f5f7,#8b929d)' },
    { k: 'warm', n: '暖阳纸感', d: '米纸底 · 衬线标题', sw: 'linear-gradient(135deg,#f0a860,#c25e3a)' },
    { k: 'pro', n: '暗夜专业', d: '深蓝黑 · 紧凑密度', sw: 'linear-gradient(135deg,#1f2a44,#4fd1c5)' }
  ];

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
  function valid(v) {
    for (var i = 0; i < LIST.length; i++) { if (LIST[i].k === v) return true; }
    return false;
  }
  function read() {
    var v = lsGet(KEY);
    return valid(v) ? v : 'tech';
  }
  function nameOf(k) {
    for (var i = 0; i < LIST.length; i++) { if (LIST[i].k === k) return LIST[i].n; }
    return '科技渐变';
  }

  function apply(k) {
    document.documentElement.setAttribute('data-style', k);
    var nm = nameOf(k);
    $all('[data-style-opt]').forEach(function (o) {
      var on = o.getAttribute('data-style-opt') === k;
      o.classList.toggle('is-on', on);
      o.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    // 供「单按钮循环式」入口（子页 / 工具栏）显示当前风格
    $all('[data-v2-style-label]').forEach(function (el) { el.textContent = nm; });
    $all('[data-v2-style-btn]').forEach(function (b) {
      b.setAttribute('title', '主题风格（当前：' + nm + '）');
      b.setAttribute('aria-label', '切换主题风格，当前' + nm);
    });
  }

  function closePanels() {
    $all('.v2-style-panel').forEach(function (p) { p.hidden = true; });
    $all('[data-v2-style-btn]').forEach(function (b) {
      b.setAttribute('aria-expanded', 'false');
    });
  }

  // 供外部（aihot-v2.js 关闭抽屉时）收起面板，避免下次打开残留展开态
  window.AIHOT_STYLE_CLOSE_PANELS = closePanels;

  function buildPanel(host) {
    var p = make('div', 'v2-style-panel');
    p.setAttribute('role', 'menu');
    p.setAttribute('aria-label', '主题风格');
    p.hidden = true;
    var hd = make('p', 'v2-style-hd');
    hd.textContent = '主题风格';
    p.appendChild(hd);
    LIST.forEach(function (s) {
      var o = make('button', 'v2-style-opt');
      o.type = 'button';
      o.setAttribute('role', 'menuitemradio');
      o.setAttribute('data-style-opt', s.k);
      o.setAttribute('aria-checked', 'false');
      var sw = make('span', 'v2-style-sw');
      sw.setAttribute('aria-hidden', 'true');
      sw.style.background = s.sw;
      var tx = make('span', 'v2-style-tx');
      var nm = make('b'); nm.textContent = s.n;
      var ds = make('i'); ds.textContent = s.d;
      tx.appendChild(nm); tx.appendChild(ds);
      var ck = make('span', 'v2-style-ck');
      ck.setAttribute('aria-hidden', 'true');
      ck.textContent = '✓';
      o.appendChild(sw); o.appendChild(tx); o.appendChild(ck);
      // ⚠️ 这里**不要**再给选项绑 click —— init() 已用 document 级事件委托
      // 统一处理 [data-style-opt]。两处都绑会让一次点击切换两次
      // （表现为"点了没反应"或来回跳），且日志里完全看不出原因。
      p.appendChild(o);
    });
    (host.parentNode || document.body).appendChild(p);
    return p;
  }

  var uid = 0;
  function panelOf(btn) {
    if (!btn._v2sKey) btn._v2sKey = 'sp' + (++uid);
    if (!btn._v2sPanel) btn._v2sPanel = buildPanel(btn);
    return btn._v2sPanel;
  }

  function init() {
    // ⚠️ 顺序要求：必须先读一次持久值，再建面板，最后 apply ——
    // apply() 负责给 [data-style-opt] 打 is-on，面板尚未建出来时打不上，
    // 首次点开面板会「一个都没选中」，用户看不出当前风格（实测 T3d 捕获）。
    var cur = read();

    // ⚠️ 全部走**事件委托**，不用逐个 addEventListener。
    // 移动端抽屉里的入口由 aihot-v2.js 的 initSeg() 在本脚本 init() 之后才创建，
    // 此刻 $all 只能拿到头部那一个；抽屉是移动端唯一可见入口，
    // 逐个绑定会漏掉它 —— 表现为「手机上看得到、点了没反应」，且零报错静默失效。
    document.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      // ① 面板内的风格选项
      var opt = t.closest('[data-style-opt]');
      if (opt) {
        ev.preventDefault();
        var k = opt.getAttribute('data-style-opt');
        if (!valid(k)) return;
        lsSet(KEY, k);
        apply(k);
        closePanels();
        if (window.AIHOT_V2_NOTIFY) {
          try { window.AIHOT_V2_NOTIFY('已切换到「' + nameOf(k) + '」风格', 'success'); } catch (e) {}
        }
        return;
      }
      // ② 点在面板本体上：不关闭（否则刚展开就被自己关掉）
      if (t.closest('.v2-style-panel')) return;
      // ③ 入口按钮：切换展开
      var btn = t.closest('[data-v2-style-btn]');
      if (btn) {
        ev.preventDefault();
        ev.stopPropagation();
        var open = btn.getAttribute('aria-expanded') === 'true';
        closePanels();
        if (!open) {
          var pn = panelOf(btn);
          // 懒建的面板是在 apply() 之后才挂进 DOM 的，此时选项还没有 is-on。
          // 必须补打一次，否则首次展开面板「一个都没选中」。
          apply(read());
          pn.hidden = false;
          btn.setAttribute('aria-expanded', 'true');
        }
        return;
      }
      // ④ 点外部：关闭
      closePanels();
    }, false);

    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' || ev.keyCode === 27) closePanels();
    }, false);
    // 多标签页同步：另一页改了风格，本页跟着变
    window.addEventListener('storage', function (ev) {
      if (ev.key === KEY) apply(read());
    });

    apply(cur);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
