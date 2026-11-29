/* search.js — 全局搜索：header 内固定入口，懒加载 index，防抖 120ms，实时下拉。
 *
 * 依赖：/web/data/search-index.json（由 build_search_index.py 每日构建）
 * 交互：
 *   - 键盘 "/" 或 Cmd/Ctrl+K 聚焦
 *   - Esc 关闭
 *   - ↑↓ 选择、Enter 打开、点击列表项打开
 *   - 无结果 → 友好提示
 */
(function () {
  if (window.__v2SearchInited) return;
  window.__v2SearchInited = true;

  var $ = function (s, p) { return (p || document).querySelector(s); };
  var $$ = function (s, p) { return Array.prototype.slice.call((p || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;"); };

  var INDEX_URL = "/web/data/search-index.json";
  var state = { idx: null, loading: false, promise: null, open: false, active: 0, hits: [] };

  function loadIndex() {
    if (state.promise) return state.promise;
    state.promise = fetch(INDEX_URL)
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (j) { state.idx = j && j.items ? j.items : []; return state.idx; })
      .catch(function (e) { state.promise = null; throw e; });
    return state.promise;
  }

  function normalize(s) {
    return String(s || "")
      .toLowerCase()
      .replace(/[·\-\s\|·，。！？、；："'"'""()（）\[\]【】]/g, " ")
      .replace(/\s+/g, " ");
  }

  function tokenize(q) {
    var parts = normalize(q).split(" ").filter(function (t) { return t.length >= 1; });
    // 增强：混合 token（数字+中文直连，如「4050补贴」）拆出数字段与文字段，
    // 让标题含空格或分段存储的关键词也能被匹配到。
    var out = parts.slice();
    parts.forEach(function (t) {
      if (!/[0-9]/.test(t)) return;
      var segs = t.match(/[0-9]+|[^0-9]+/g) || [];
      if (segs.length > 1) { out = out.concat(segs); }
    });
    return out.filter(function (t) { return t.length >= 1; });
  }

  function scoreItem(item, tokens, qraw) {
    if (!tokens.length) return 0;
    var title = normalize(item.title);
    var sum = normalize(item.summary);
    var body = normalize(item.body || "");
    var tags = (item.tags || [])
      .concat(item.primary_cat ? [item.primary_cat] : [])
      .concat(item.primary_sub ? [item.primary_sub] : [])
      .map(normalize).join(" ");
    var name = normalize(item.name || "");
    var day = item.day || "";
    var qnorm = normalize(qraw);

    var s = 0;
    // 标题前缀匹配最强
    if (title.indexOf(qnorm) === 0) s += 100;
    else if (title.indexOf(qnorm) >= 0) s += 60;
    // 逐 token
    for (var i = 0; i < tokens.length; i++) {
      var t = tokens[i];
      if (title.indexOf(t) >= 0) s += 40;
      if (tags.indexOf(t) >= 0) s += 25;
      if (name.indexOf(t) >= 0) s += 20;
      if (day.indexOf(t) >= 0) s += 10;
      if (body.indexOf(t) >= 0) s += 6;
      if (sum.indexOf(t) >= 0) s += 5;
    }
    return s;
  }

  function search(q, limit) {
    if (!state.idx) return [];
    limit = limit || 20;
    var tokens = tokenize(q);
    if (!tokens.length) return [];
    var scored = [];
    for (var i = 0; i < state.idx.length; i++) {
      var sc = scoreItem(state.idx[i], tokens, q);
      if (sc > 0) scored.push({ item: state.idx[i], score: sc });
    }
    scored.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      // 同分：新的日期在前
      var da = a.item.day || "", db = b.item.day || "";
      if (db !== da) return db < da ? 1 : -1;
      return 0;
    });
    return scored.slice(0, limit);
  }

  function hl(text, qraw) {
    if (!text) return "";
    var out = esc(text);
    if (!qraw) return out;
    // 简单高亮：把所有出现的 qraw 用 <mark> 包起来（大小写不敏感）
    var toks = tokenize(qraw);
    if (!toks.length) return out;
    var combined = toks.filter(function (t) { return t.length >= 1; });
    try {
      var pat = "(" + combined.map(function (t) {
        return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      }).join("|") + ")";
      out = out.replace(new RegExp(pat, "gi"), "<mark>$1</mark>");
    } catch (e) { /* ignore */ }
    return out;
  }

  function buildUI() {
    var headTools = document.querySelector(".v2-head-tools");
    if (!headTools) return;
    // 找一个合适插入点：更新时间在左、书签/主题/风格在右。
    // 我们把搜索塞到更新时间右侧。
    var upd = document.getElementById("v2upd");

    var wrap = document.createElement("div");
    wrap.className = "v2-search";
    wrap.innerHTML =
      '<button class="v2-search-btn" id="v2searchbtn" type="button" aria-label="站内搜索" ' +
      'aria-haspopup="listbox" aria-expanded="false" title="站内搜索（快捷键 / 或 Ctrl+K）">' +
      '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/></svg>' +
      '<span class="v2-search-hint">搜索</span>' +
      '</button>' +
      '<div class="v2-search-panel" id="v2searchpanel" hidden role="dialog" aria-label="站内搜索">' +
        '<div class="v2-search-head">' +
          '<input class="v2-search-input" id="v2searchinput" type="search" placeholder="搜索文章标题、正文、标签…" ' +
          'aria-label="搜索关键词" autocomplete="off" spellcheck="false" />' +
          '<span class="v2-search-kbd" title="快捷键">Ctrl+K</span>' +
          '<button class="v2-search-close" id="v2searchclose" type="button" aria-label="关闭">✕</button>' +
        '</div>' +
        '<ul class="v2-search-list" id="v2searchlist" role="listbox"></ul>' +
        '<div class="v2-search-foot" id="v2searchfoot"></div>' +
      '</div>';

    if (upd && upd.parentNode) {
      upd.parentNode.insertBefore(wrap, upd.nextSibling);
    } else {
      headTools.insertBefore(wrap, headTools.firstChild);
    }

    return {
      wrap: wrap,
      btn: document.getElementById("v2searchbtn"),
      panel: document.getElementById("v2searchpanel"),
      input: document.getElementById("v2searchinput"),
      close: document.getElementById("v2searchclose"),
      list: document.getElementById("v2searchlist"),
      foot: document.getElementById("v2searchfoot"),
    };
  }

  var ui = buildUI();
  if (!ui) return;

  function openPanel() {
    state.open = true;
    ui.panel.hidden = false;
    ui.btn.setAttribute("aria-expanded", "true");
    setTimeout(function () { ui.input.focus(); ui.input.select(); }, 0);
  }
  function closePanel() {
    state.open = false;
    ui.panel.hidden = true;
    ui.btn.setAttribute("aria-expanded", "false");
    ui.input.value = "";
    ui.list.innerHTML = "";
    ui.foot.innerHTML = "";
  }

  ui.btn.addEventListener("click", function () {
    if (state.open) closePanel(); else openPanel();
  });
  ui.close.addEventListener("click", closePanel);

  document.addEventListener("click", function (e) {
    if (!state.open) return;
    if (ui.wrap.contains(e.target)) return;
    closePanel();
  });

  document.addEventListener("keydown", function (e) {
    var key = e.key;
    // Ctrl/Cmd + K 或 "/" 打开
    if ((e.ctrlKey || e.metaKey) && (key === "k" || key === "K")) {
      e.preventDefault();
      openPanel();
      return;
    }
    if (key === "/" && !state.open && document.activeElement &&
        ["INPUT", "TEXTAREA"].indexOf(document.activeElement.tagName) < 0) {
      e.preventDefault();
      openPanel();
      return;
    }
    if (key === "Escape" && state.open) { closePanel(); return; }
  });

  var timer = null;
  ui.input.addEventListener("input", function () {
    clearTimeout(timer);
    var q = ui.input.value.trim();
    if (!q) {
      ui.list.innerHTML = "";
      ui.foot.innerHTML = '<span class="v2-search-tip">输入关键词搜索（支持标题 / 正文 / 标签 / 日期）</span>';
      return;
    }
    timer = setTimeout(function () { runSearch(q); }, 120);
  });

  ui.input.addEventListener("keydown", function (e) {
    var items = state.hits;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!items.length) return;
      state.active = (state.active + 1) % items.length;
      renderList();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!items.length) return;
      state.active = (state.active - 1 + items.length) % items.length;
      renderList();
    } else if (e.key === "Enter") {
      if (items.length) {
        e.preventDefault();
        var item = items[state.active < 0 ? 0 : state.active];
        if (item && item.item) location.href = item.item.url;
      }
    }
  });

  function runSearch(q) {
    if (!state.idx) {
      ui.foot.innerHTML = '<span class="v2-search-tip">加载中…</span>';
      ui.list.innerHTML = "";
      loadIndex()
        .then(function () { renderSearch(q); })
        .catch(function () {
          ui.foot.innerHTML = '<span class="v2-search-empty">索引加载失败，请稍后重试。</span>';
          ui.list.innerHTML = "";
        });
      return;
    }
    renderSearch(q);
  }

  function renderSearch(q) {
    var hits = search(q, 20);
    state.hits = hits;
    state.active = hits.length ? 0 : -1;
    ui.foot.innerHTML = "";
    if (!hits.length) {
      ui.list.innerHTML = "";
      ui.foot.innerHTML =
        '<li class="v2-search-empty" role="presentation">' +
        '  <span>没找到「<b>' + esc(q) + '</b>」相关文章</span>' +
        '  <span class="v2-search-empty-hint">试试：AI · Codex · 基金 · 国庆 · Hermes</span>' +
        '</li>';
      return;
    }
    ui.foot.innerHTML = '<span class="v2-search-tip">共 ' + hits.length + ' 条 · ↑↓ 选择 · Enter 打开 · Esc 关闭</span>';
    renderList();
  }

  function renderList() {
    var hits = state.hits;
    var qraw = ui.input.value.trim();
    if (!hits.length) { ui.list.innerHTML = ""; return; }
    var html = "";
    for (var i = 0; i < hits.length; i++) {
      var item = hits[i].item;
      var cat = (item.tags && item.tags.length) ? item.tags[0] : (item.day || "");
      var isOn = i === state.active ? " is-active" : "";
      html += '<li class="v2-search-item' + isOn + '" role="option" aria-selected="' + (i === state.active) + '" data-idx="' + i + '">' +
        '<span class="v2-search-item-cat">' + esc(cat) + '</span>' +
        '<a class="v2-search-item-body" href="' + esc(item.url) + '">' +
          '<h4 class="v2-search-item-title">' + hl(item.title, qraw) + '</h4>' +
          (item.summary ? '<p class="v2-search-item-sum">' + hl(item.summary.slice(0, 100), qraw) + '</p>' : '') +
        '</a>' +
        (item.day ? '<span class="v2-search-item-day">' + esc(item.day) + '</span>' : '') +
      '</li>';
    }
    ui.list.innerHTML = html;
  }

  ui.list.addEventListener("click", function (e) {
    var li = e.target.closest ? e.target.closest(".v2-search-item") : null;
    if (!li) return;
    var idx = parseInt(li.getAttribute("data-idx"), 10);
    if (idx >= 0 && state.hits[idx]) location.href = state.hits[idx].item.url;
  });

  // 预加载：hover 按钮 200ms 后拉索引
  ui.btn.addEventListener("mouseenter", function () {
    if (!state.idx && !state.loading) {
      state.loading = true;
      loadIndex().then(function () { state.loading = false; }).catch(function () { state.loading = false; });
    }
  });

  if (window.requestIdleCallback) {
    requestIdleCallback(function () { loadIndex().catch(function () {}); });
  } else {
    setTimeout(function () { loadIndex().catch(function () {}); }, 1500);
  }
})();
