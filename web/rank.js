/*
 * rank.js — 「推荐榜」tab 切换（独立脚本，与 aihot-v2.js / share.js / bookmark.js 解耦）
 *
 * 功能概述：
 *   (1) 点击榜单 tab，切换显示对应的榜单区块。数据优先用首屏注入的
 *       window.AIHOT_RANK（零请求）；缺失时才 fetch 兜底（rank.json 四榜；
 *       F3 新增第 5 块「外部热点」独立档 /web/data/hot-external.json，见 DATA_URLS）。
 *   (2) 把当前榜单 key 写入 localStorage，下次进站自动还原上次看的榜。
 *   (3) 与站点既有的分区切换（.v2-seg-btn）协同：切到别的分区时不动榜单状态。
 *
 * 设计原则（与现有脚本一致）：
 *   - ES5 兼容（var / function），兼容微信内置 webview 旧版 JavaScriptCore。
 *   - 事件委托：document 上1 个 click 监听覆盖全部 tab（含后续懒加载的）。
 *   - 幂等注入：脚本重复引入不重复绑定（用 __aihotRankInit 标记）。
 *   - 安全铁律：榜单数据全部经 textContent 渲染，全程无 innerHTML / eval。
 *   - 不与 aihot-v2.js 抢事件：只处理 [data-rank-board] 与 [data-pane=rank]。
 *
 * 依赖契约：tools/rank_render.py 产出的 DOM（见 spec/dom-contract.md §7）
 */
(function () {
  'use strict';

  if (window.__aihotRankInit) { return; }
  window.__aihotRankInit = true;

  /* ---------- 常量 ---------- */
  var STORE_KEY = 'aihot_rank_board';
  var DATA_URL = '/web/data/rank.json';
  // F3 2026-11-30：第 5 块「外部热点」数据独立成档（rank.json 仍是四榜，F5 契约不变）。
  // hot-external.json 顶层是 fetch 契约 {sources[], board}，榜单投影在 .board。
  var DATA_URLS = { 'hot-external': '/web/data/hot-external.json' };
  var FETCH_TIMEOUT = 5000;

  /* ---------- 工具 ---------- */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $all(sel, ctx) {
    var nodes = (ctx || document).querySelectorAll(sel);
    var arr = [];
    for (var i = 0; i < nodes.length; i++) { arr.push(nodes[i]); }
    return arr;
  }
  function make(tag, cls) {
    var el = document.createElement(tag);
    if (cls) { el.className = cls; }
    return el;
  }
  function store(key, val) {
    try {
      if (val === undefined) { return localStorage.getItem(key); }
      localStorage.setItem(key, val);
    } catch (e) { /* 隐私模式/配额满：静默降级，不影响功能 */ }
    return null;
  }

  /* ---------- 内存态 ---------- */
  var cache = null;          // {boardKey: payload}
  var inflight = false;      // 防止并发重复 fetch

  function loadEmbedded() {
    if (cache) { return cache; }
    var d = window.AIHOT_RANK;
    if (d && typeof d === 'object') {
      cache = d;
      return cache;
    }
    cache = {};
    return cache;
  }

  /* ---------- 兜底拉取 ---------- */
  // F3：按榜单 key 路由兜底端点，并归一化进 cache。
  //   rank.json           → j 即 {boardKey: payload}
  //   hot-external.json   → 顶层 fetch 契约 {sources[], board}，取 j.board 作 payload
  function dataUrlFor(key) { return DATA_URLS[key] || DATA_URL; }
  function absorb(key, j) {
    if (!j || typeof j !== 'object') { return false; }
    if (DATA_URLS[key]) {
      var board = j.board;
      if (!board || typeof board !== 'object') { return false; }
      if (!cache || typeof cache !== 'object') { cache = {}; }
      cache[key] = board;
      return true;
    }
    cache = j;
    return !!cache[key];
  }

  function ensureBoard(key) {
    var c = loadEmbedded();
    if (c[key]) { return; }
    if (inflight || !window.fetch || !window.XMLHttpRequest) { return; }
    inflight = true;
    var done = function () { inflight = false; };
    var url = dataUrlFor(key);
    // 用 fetch + AbortController（若可用）做超时，避免悬挂请求占满连接
    if (window.AbortController && window.fetch) {
      var ctrl = new AbortController();
      var timer = setTimeout(function () { ctrl.abort(); }, FETCH_TIMEOUT);
      fetch(url, { signal: ctrl.signal, cache: 'no-cache' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) {
          clearTimeout(timer); done();
          if (absorb(key, j) && cache[key]) { mount(key); }
        })
        .catch(function () { clearTimeout(timer); done(); });
      return;
    }
    // 老浏览器兜底：XHR + timeout
    try {
      var x = new XMLHttpRequest();
      x.open('GET', url, true);
      x.timeout = FETCH_TIMEOUT;
      x.onload = function () {
        done();
        if (x.status >= 200 && x.status < 300) {
          try {
            var j = JSON.parse(x.responseText);
            if (absorb(key, j) && cache[key]) { mount(key); }
          } catch (e) { /* JSON 坏 → 保持现状 */ }
        }
      };
      x.onerror = done;
      x.ontimeout = done;
      x.send();
    } catch (e) { done(); }
  }

  /* ---------- 渲染（纯 textContent，无 innerHTML） ---------- */
  function fmtDay(day) {
    if (!day || day.length < 10) { return ''; }
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(day);
    if (!m) { return ''; }
    return m[2] + '-' + m[3];
  }

  function fmtScore(s) {
    var n = parseFloat(s);
    if (isNaN(n)) { n = 0; }
    return (Math.abs(n - Math.round(n)) < 0.05)
      ? String(Math.round(n)) : (n.toFixed(1));
  }

  function buildList(payload) {
    var ol = make('ol', 'v2-rank-list');
    var items = (payload && payload.items) || [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i] || {};
      var rank = i + 1;

      var li = make('li', 'v2-rank-item');
      li.setAttribute('data-rank', String(rank));

      var no = make('span', 'v2-rank-no');
      no.setAttribute('aria-label', '第 ' + rank + ' 名');
      no.appendChild(document.createTextNode(String(rank)));
      li.appendChild(no);

      var body = make('div', 'v2-rank-body');

      var h3 = make('h3', 'v2-title');
      var titleText = it.title || '（无标题）';
      if (it.url) {
        var a = document.createElement('a');
        a.href = it.url;
        // 白闪修复 2026-10-16：内链同标签导航；仅外链开新标签
        if (/^(?:https?:)?\/\//.test(it.url) && it.url.indexOf('恭喜发财888.cn') < 0) {
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
        }
        a.appendChild(document.createTextNode(titleText));
        h3.appendChild(a);
      } else {
        h3.appendChild(document.createTextNode(titleText));
      }
      body.appendChild(h3);

      if (it.summary) {
        var p = make('p', 'v2-sum');
        p.appendChild(document.createTextNode(it.summary));
        body.appendChild(p);
      }

      var bits = [];
      if (it.cat) {
        var chip = make('span', 'v2-chip');
        if (rank <= 3) { chip.setAttribute('data-sem', rank === 2 ? 'data' : 'time'); }
        chip.appendChild(document.createTextNode(it.cat));
        bits.push(chip);
      }
      if (it.source) {
        var src = make('span', 'v2-src');
        src.appendChild(document.createTextNode(it.source));
        bits.push(src);
      }
      var dd = fmtDay(it.day);
      if (dd) {
        var dt = make('span', 'v2-c-date');
        dt.appendChild(document.createTextNode(dd));
        bits.push(dt);
      }
      if (bits.length) {
        var meta = make('div', 'v2-rank-meta');
        for (var b = 0; b < bits.length; b++) { meta.appendChild(bits[b]); }
        body.appendChild(meta);
      }
      li.appendChild(body);

      var st = fmtScore(it.score);
      var sc = make('div', 'v2-rank-score');
      sc.setAttribute('title', '推荐分数 ' + st);
      var bEl = make('b');
      bEl.appendChild(document.createTextNode(st));
      sc.appendChild(bEl);
      var sEl = make('span');
      sEl.appendChild(document.createTextNode('分'));
      sc.appendChild(sEl);
      li.appendChild(sc);

      ol.appendChild(li);
    }
    return ol;
  }

  /* ---------- 挂载（首屏没服务端HTML 时才走这里） ---------- */
  function mount(key) {
    var wrap = $('.v2-rank-wrap');
    if (!wrap) { return; }
    var payload = (loadEmbedded())[key];
    if (!payload) { return; }
    // 服务端已经渲染过该榜 → 不重复挂载（否则出现两份 DOM，MEMORY 签到契约踩过）
    if ($('#rank-' + key)) { return; }
    var sec = make('section', 'v2-block v2-rank-block');
    sec.id = 'rank-' + key;
    sec.setAttribute('data-rank-board', key);

    var head = make('div', 'v2-block-head');
    var h2 = make('h2', 'v2-h2');
    h2.appendChild(document.createTextNode(payload.title || key));
    head.appendChild(h2);
    if (payload.subtitle) {
      var cnt = make('span', 'v2-cnt');
      cnt.appendChild(document.createTextNode(payload.subtitle));
      head.appendChild(cnt);
    }
    sec.appendChild(head);
    if (payload.note) {
      var note = make('p', 'v2-rank-note');
      note.appendChild(document.createTextNode(payload.note));
      sec.appendChild(note);
    }
    sec.appendChild(buildList(payload));
    wrap.appendChild(sec);
  }

  /* ---------- tab 切换 ---------- */
  function show(key, skipStore) {
    var secs = $all('.v2-rank-block');
    if (!secs.length) { ensureBoard(key); return; }

    var target = null;
    for (var i = 0; i < secs.length; i++) {
      var k = secs[i].getAttribute('data-rank-board');
      if (k === key) { target = secs[i]; break; }
    }
    if (!target) {
      // 该榜未在首屏：先兜底拉数据，失败则退回第一个可用榜
      ensureBoard(key);
      return;
    }

    for (var j = 0; j < secs.length; j++) {
      secs[j].hidden = (secs[j] !== target);
    }
    var tabs = $all('[data-rank-board]');
    for (var t = 0; t < tabs.length; t++) {
      if (tabs[t].className.indexOf('v2-rank-tab') < 0) { continue; }
      var on = (tabs[t].getAttribute('data-rank-board') === key);
      if (on) {
        tabs[t].className = 'v2-rank-tab is-on';
        tabs[t].setAttribute('aria-selected', 'true');
      } else {
        tabs[t].className = 'v2-rank-tab';
        tabs[t].setAttribute('aria-selected', 'false');
      }
    }
    if (!skipStore) { store(STORE_KEY, key); }
  }

  function currentKey() {
    var on = $('.v2-rank-tab.is-on');
    if (on) { return on.getAttribute('data-rank-board'); }
    var visible = $all('.v2-rank-block');
    for (var i = 0; i < visible.length; i++) {
      if (!visible[i].hidden) { return visible[i].getAttribute('data-rank-board'); }
    }
    var secs = $all('.v2-rank-block');
    return secs.length ? secs[0].getAttribute('data-rank-board') : '';
  }

  /* ---------- 分区联动 ---------- */
  function syncPane() {
    var pane = $('.v2-pane[data-pane="rank"]');
    if (!pane || pane.hidden) { return; }
    var k = currentKey();
    if (!k) {
      // 首次进入：还原上次看的榜
      var saved = store(STORE_KEY);
      if (saved && $('#rank-' + saved)) { show(saved); }
    }
  }

  /* ---------- 事件委托（document 级，覆盖懒加载的 tab） ---------- */
  document.addEventListener('click', function (ev) {
    var el = ev.target;
    if (!el || !el.getAttribute) { return; }

    // 榜单 tab
    if (el.getAttribute('data-rank-board') && el.className.indexOf('v2-rank-tab') >= 0) {
      var key = el.getAttribute('data-rank-board');
      if (key) { show(key); }
      return;
    }

    // 顶部一级分区切到「推荐榜」时做一次状态还原
    var pane = el.getAttribute && el.getAttribute('data-pane');
    if (pane === 'rank' && el.className.indexOf('v2-seg-btn') >= 0) {
      setTimeout(syncPane, 0);
    }
  }, false);

  /* ---------- 启动 ---------- */
  function init() {
    // 把首屏未显示的榜先hide，首个榜作为默认
    var secs = $all('.v2-rank-block');
    if (secs.length > 1) {
      for (var i = 1; i < secs.length; i++) { secs[i].hidden = true; }
    }
    loadEmbedded();

    // 延迟还原：等 aihot-v2.js 的分区切换就绪
    setTimeout(syncPane, 60);

    // 监听 hash 变化（用户从别处深链到 #rank-xxx）
    window.addEventListener('hashchange', function () {
      var m = /^#rank-(.+)$/.exec(location.hash || '');
      if (m) { show(m[1]); }
    }, false);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, false);
  } else {
    init();
  }

  window.__aihotRank = { show: show, current: currentKey, reload: function () { cache = null; } };
})();