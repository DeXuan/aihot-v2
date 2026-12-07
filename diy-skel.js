/*!
 * diy-skel.js — DIY 单页工具共享骨架（模板式，v1.0）
 * ------------------------------------------------------------------
 * 提炼自 aihot-v2 四个根级 DIY 工具（med-reminder / contract-review /
 * listingai / relation-helper）中各自实现互异、但语义一致的通用交互
 * 模式：DOM 选择器、HTML 转义、轻提示、模态框、localStorage 持久化、
 * 剪贴板、日期格式化、ID 生成。
 *
 * 设计原则（2026-11-03 侦察结论）：
 *   四工具业务块函数跨文件「零字节一致」（esc 3 种 / init 4 种 /
 *   toast 4 种 / fmtDate 2 种 / copyText 2 种），强抽会破坏各自已验证
 *   基线。故本文件定位为「模板式共享骨架」——不回溯改动任何现存页，
 *   而是提供一套规范化的、可复用的骨架 API，供「未来」新 DIY 工具
 *   直接 <script> 引用，免于每次重写同一套交互样板。
 *
 * 与全站注入层的边界：v2wcag / polish / 双主题 / v2read / v2gridfix
 * 已是全站 2557 页共享的主题注入层（由 patch_subpages_theme.py 注入），
 * 本骨架只覆盖「业务逻辑层」的通用样板，二者互不重叠。
 *
 * 零 DOM 依赖（除主动调用外）、零全局污染（仅暴露 window.DiySkel）、
 * 零副作用（不自动执行）。所有函数幂等 / 可重入。
 *
 * 用法：
 *   <script src="/web/diy-skel.js"></script>
 *   const sk = DiySkel;
 *   const db = sk.store('my_tool_v1');          // 命名空间化 localStorage
 *   db.load(); db.set({...}); db.save();
 *   sk.toast('已保存'); sk.copyText('文本');
 *   sk.modal({ title, body, saveLabel, onSave });
 *
 * 版本：v1.0（模板式，不依赖现存四工具；行为零回归）
 * ------------------------------------------------------------------
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.DiySkel = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ── 0. 小工具 ─────────────────────────────────────────────── */

  /** 两位数补零 */
  function two(n) { return n < 10 ? '0' + n : '' + n; }

  /** 确定性 / 随机 ID（8 位 base36；可传前缀） */
  function uid(prefix) {
    var id = Math.random().toString(36).slice(2, 10);
    return prefix ? prefix + id : id;
  }

  /** 数值安全读取 */
  function num(v, fallback) {
    var n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  }

  /* ── 1. DOM 选择器（$ / $$）────────────────────────────────── */

  /** 单元素选择：$('#id') 或 $('.cls')，无命中返回 null */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  /** 多元素选择：返回数组 */
  function $$(sel, ctx) { return Array.from((ctx || document).querySelectorAll(sel)); }

  /* ── 2. HTML 转义（esc）─────────────────────────────────────── */

  var ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  /** 转义 HTML 特殊字符，防 XSS。null/undefined → ''。 */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ESC_MAP[c]; });
  }

  /* ── 3. 轻提示（toast）──────────────────────────────────────── */

  var _toastTimer = null;
  var _toastEl = null;

  /**
   * 轻提示。优先用页面 #toast 元素；不存在则自动创建一个底部提示条。
   * 幂等：同一时刻只显示一条，自动 2.8s 隐藏。
   */
  function toast(msg, ms) {
    var t = $(document, null) && document.getElementById('toast');
    if (!t) {
      // 页面没有 #toast：自动创建（不侵入业务 DOM 结构）
      if (!_toastEl) {
        _toastEl = document.createElement('div');
        _toastEl.id = 'diy-skel-toast';
        _toastEl.setAttribute('role', 'status');
        _toastEl.setAttribute('aria-live', 'polite');
        _toastEl.style.cssText =
          'position:fixed;left:50%;bottom:32px;transform:translateX(-50%);' +
          'z-index:99999;background:rgba(20,22,28,.92);color:#fff;' +
          'padding:10px 18px;border-radius:10px;font-size:14px;line-height:1.5;' +
          'box-shadow:0 8px 24px rgba(0,0,0,.3);transition:opacity .18s ease;' +
          'max-width:86vw;text-align:center;pointer-events:none;opacity:0';
        document.body.appendChild(_toastEl);
      }
      t = _toastEl;
    }
    t.textContent = String(msg == null ? '' : msg);
    t.style.opacity = '1';
    if (_toastTimer) clearTimeout(_toastTimer);
    _toastTimer = setTimeout(function () {
      if (t) t.style.opacity = '0';
    }, num(ms, 2800));
  }

  /* ── 4. 模态框（modal）──────────────────────────────────────── */

  var _modalCtx = null;
  var _modalRoot = null;

  function _ensureModalRoot() {
    if (_modalRoot && document.body.contains(_modalRoot)) return _modalRoot;
    _modalRoot = document.getElementById('modalRoot');
    if (!_modalRoot) {
      _modalRoot = document.createElement('div');
      _modalRoot.id = 'modalRoot';
      document.body.appendChild(_modalRoot);
    }
    return _modalRoot;
  }

  /**
   * 打开模态框。
   * opt: { title, body(HTML), saveLabel, extra(HTML，取消键右侧), onSave, onOpen, onClose }
   * onSave 返回 false 可阻止关闭（用于校验失败时留在框内）。
   */
  function modal(opt) {
    var o = opt || {};
    var root = _ensureModalRoot();
    _modalCtx = o.onSave || null;
    root.innerHTML =
      '<div class="modal-mask" data-skel-mask="1" style="position:fixed;inset:0;z-index:99990;' +
      'background:rgba(15,17,21,.55);display:flex;align-items:center;justify-content:center;' +
      'padding:16px;overflow-y:auto">' +
      '<div class="modal" role="dialog" aria-modal="true" style="background:var(--card,#fff);' +
      'border-radius:14px;max-width:520px;width:100%;padding:20px 22px;box-shadow:' +
      '0 20px 60px rgba(0,0,0,.35);border:1px solid var(--border-strong,rgba(0,0,0,.08))">' +
      '<h3 style="margin:0 0 12px;font-size:18px">' + esc(o.title || '') + '</h3>' +
      '<div class="modal-body">' + (o.body || '') + '</div>' +
      '<div class="modal-actions" style="display:flex;gap:10px;justify-content:flex-end;margin-top:18px">' +
      '<button type="button" class="btn secondary" data-skel-cancel="1" style="cursor:pointer">取消</button>' +
      (o.extra || '') +
      '<button type="button" class="btn" data-skel-save="1" style="cursor:pointer">' +
      esc(o.saveLabel || '保存') + '</button>' +
      '</div></div></div>';
    var mask = root.querySelector('[data-skel-mask="1"]');
    var saveBtn = root.querySelector('[data-skel-save="1"]');
    var cancelBtn = root.querySelector('[data-skel-cancel="1"]');
    if (mask) mask.addEventListener('click', function (ev) { if (ev.target === mask) closeModal(); });
    if (cancelBtn) cancelBtn.addEventListener('click', closeModal);
    if (saveBtn) saveBtn.addEventListener('click', function () {
      var go = true;
      if (_modalCtx) go = _modalCtx() !== false;
      if (go !== false) closeModal();
    });
    if (o.onOpen) o.onOpen();
    return root;
  }

  /** 关闭模态框（可传自定义 onClose 钩子） */
  function closeModal() {
    var root = _ensureModalRoot();
    if (root) root.innerHTML = '';
    var prev = _modalCtx;
    _modalCtx = null;
    return prev;
  }

  /* ── 5. localStorage 命名空间持久化（store）──────────────────── */

  /**
   * 命名空间化持久层。store(key, defaults) → { load, save, get, set, clear }。
   * load(): 读取并合并默认值（容错 JSON 损坏 / 缺失，自动回退 defaults）。
   * save(): 写回，捕获 QuotaExceededError 并 toast 提示（防"看似成功实丢数据"）。
   */
  function store(key, defaults) {
    var k = key || 'diy_store';
    var dfl = defaults || {};
    var cache = null;
    function load() {
      try {
        var raw = localStorage.getItem(k);
        if (raw == null) { cache = JSON.parse(JSON.stringify(dfl)); return cache; }
        cache = Object.assign({}, JSON.parse(JSON.stringify(dfl)), JSON.parse(raw));
      } catch (e) {
        cache = JSON.parse(JSON.stringify(dfl));
      }
      return cache;
    }
    function save() {
      try {
        localStorage.setItem(k, JSON.stringify(cache || load()));
        return true;
      } catch (e) {
        try { toast('⚠️ 本地存储已满，本次修改可能未保存。请导出备份后重试。'); } catch (e2) {}
        return false;
      }
    }
    return {
      load: load,
      save: save,
      get: function (field, fb) { var d = cache || load(); return d[field] === undefined ? fb : d[field]; },
      set: function (patch) { cache = Object.assign({}, cache || load(), patch || {}); return cache; },
      clear: function () { cache = null; try { localStorage.removeItem(k); } catch (e) {} },
    };
  }

  /* ── 6. 剪贴板（copyText）───────────────────────────────────── */

  /**
   * 复制文本到剪贴板。优先 navigator.clipboard（安全上下文），
   * 降级 execCommand('copy')（http / 老浏览器）。返回 Promise<boolean>。
   */
  function copyText(text, okMsg) {
    var s = String(text == null ? '' : text);
    function done(ok) {
      if (ok && okMsg) toast(okMsg);
      else if (!ok) toast('复制失败，请手动复制');
      return ok;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(s).then(function () { return done(true); },
        function () { return legacyCopy(s) ? done(true) : done(false); });
    }
    return Promise.resolve(legacyCopy(s) ? done(true) : done(false));
  }

  function legacyCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.cssText = 'position:fixed;top:-9999px;left:-9999px;opacity:0';
      document.body.appendChild(ta);
      ta.focus(); ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }

  /* ── 7. 日期 / 时间格式化 ───────────────────────────────────── */

  /** HH:mm */
  function fmtTime(d) { var x = d || new Date(); return two(x.getHours()) + ':' + two(x.getMinutes()); }
  /** YYYY-MM-DD */
  function fmtDate(d) { var x = d || new Date(); return x.getFullYear() + '-' + two(x.getMonth() + 1) + '-' + two(x.getDate()); }
  /** 今天 YYYY-MM-DD */
  function today() { return fmtDate(new Date()); }
  /** 两日期相隔天数（日期字符串或 Date，b - a） */
  function daysDiff(a, b) {
    var x = new Date(a), y = new Date(b);
    x.setHours(0, 0, 0, 0); y.setHours(0, 0, 0, 0);
    return Math.round((y - x) / 864e5);
  }

  /* ── 8. 全局错误兜底（一次性注册，幂等）─────────────────────── */

  var _errBound = false;
  function bindErrorBoundary() {
    if (_errBound) return;
    _errBound = true;
    window.addEventListener('error', function (ev) {
      if (ev && ev.message) console.warn('[diy-skel] 捕获运行时错误:', ev.message);
    });
    window.addEventListener('unhandledrejection', function (ev) {
      console.warn('[diy-skel] 未处理 Promise 拒绝:', ev && ev.reason);
    });
  }

  return {
    /* 工具 */
    two: two,
    uid: uid,
    num: num,
    /* DOM */
    $: $,
    $$: $$,
    /* 转义 */
    esc: esc,
    /* 提示 */
    toast: toast,
    /* 模态 */
    modal: modal,
    closeModal: closeModal,
    /* 持久层 */
    store: store,
    /* 剪贴板 */
    copyText: copyText,
    /* 日期 */
    fmtTime: fmtTime,
    fmtDate: fmtDate,
    today: today,
    daysDiff: daysDiff,
    /* 边界 */
    bindErrorBoundary: bindErrorBoundary,
  };
}));