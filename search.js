/* search.js — 全局搜索：header 内固定入口，懒加载 index，防抖 120ms，实时下拉。
 *
 * 依赖（【v24-f2】双层索引，Pagefind 式分层）：
 *   - 首选 L1：/web/data/search-titles.json（标题级 u/t/src/c/cs/d，约为全量 1/3 体积）
 *   - 兜底  ：/web/data/search-index.json（全量，L1 404/网络失败时自动回退）
 *   - 两者共用同一套压缩键映射（mapItem，与 index_items.py 三方一致）；
 *     L1 缺失的 s/b/g/tp/rc 字段映射为空值，打分函数对空值已有守卫。
 *   - 命中行为 = 直接跳转文章页（L2 = 文章本身，零新增详情端点）；
 *     列表里的摘要/正文匹配在全量兜底下仍可用，L1 下检索面为标题/日期/来源。
 * 交互：
 *   - 键盘 "/" 或 Cmd/Ctrl+K 聚焦
 *   - Esc 关闭
 *   - ↑↓ 选择、Enter 打开、点击列表项打开
 *   - 无结果 → 友好提示 + 热门词可点重搜
 *   - 空态 → 最近搜索（localStorage，最多 8 条，可单条删/一键清空）+ 热门搜索
 */
(function () {
  if (window.__v2SearchInited) return;
  window.__v2SearchInited = true;

  var $ = function (s, p) { return (p || document).querySelector(s); };
  var $$ = function (s, p) { return Array.prototype.slice.call((p || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;"); };

  /* 【v24-f2】L1 优先、全量兜底：search-titles.json 404（旧构建未生成）或
   * 网络失败时回退 search-index.json，搜索能力不因 L1 缺失而降级。 */
  var INDEX_URLS = ["/web/data/search-titles.json", "/web/data/search-index.json"];
  var RECENT_KEY = "aihot_search_recent_v1";
  var RECENT_MAX = 8;
  // 热门词：与索引内容强相关的高频检索方向，改动需同步 E2E 判据
  var HOT_WORDS = ["AI", "Codex", "基金", "国庆", "Hermes"];
  var state = { idx: null, ready: false, loading: false, promise: null, open: false, active: 0, hits: [], allHits: [], cat: "", lastQuery: "" };

  // 分类中文名（索引里的 primary_cat 是英文 key）
  var CAT_LABEL = {
    tools: "工具", insight: "洞察", research: "研究",
    industry: "行业", news: "新闻", shopping: "购物", travel: "旅行"
  };
  function catLabel(k) { return CAT_LABEL[k] || (k ? k : "其他"); }

  /* ---------- 最近搜索（localStorage 持久，失败静默降级） ---------- */
  function recentGet() {
    try {
      var a = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
      return Array.isArray(a) ? a.filter(function (x) { return typeof x === "string" && x; }).slice(0, RECENT_MAX) : [];
    } catch (e) { return []; }
  }
  function recentSet(arr) {
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(arr.slice(0, RECENT_MAX))); } catch (e) {}
  }
  function recentPush(q) {
    q = String(q == null ? "" : q).trim();
    if (!q) return;
    var arr = recentGet().filter(function (x) { return x !== q; });
    arr.unshift(q);
    recentSet(arr);
  }
  function recentDel(q) {
    recentSet(recentGet().filter(function (x) { return x !== q; }));
  }
  function recentClear() {
    try { localStorage.removeItem(RECENT_KEY); } catch (e) {}
  }

  function fetchJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  /* 【v24-f2】压缩键 → 全名映射（必须与 index_items.py / 契约文档保持一致；
   * L1 缺失的字段一律回退空值，scoreItem 对空 summary/body/tags 已有守卫） */
  function mapItem(x) {
    return {
      url: x.u, title: x.t, summary: x.s || "", body: x.b || "",
      tags: x.g || [], source: x.src || "", topics: x.tp || [],
      day: x.d || "", primary_cat: x.c || "", primary_sub: x.cs || "",
      related_cats: x.rc || [],
      name: (x.u || "").replace(/\.html$/, ""),
    };
  }

  function loadIndex() {
    if (state.promise) return state.promise;
    state.promise = fetchJson(INDEX_URLS[0])
      .catch(function () { return fetchJson(INDEX_URLS[1]); })
      .then(function (j) {
        var items = (j && j.i) || [];
        state.idx = items.map(mapItem);
        state.ready = true;
        state.loading = false;
        // 就绪后立即把挂起的查询跑掉（若用户已输入）
        if (state.lastQuery) { renderSearch(state.lastQuery); }
        return state.idx;
      })
      .catch(function (e) {
        state.promise = null;
        state.loading = false;
        throw e;
      });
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
          '<input class="v2-search-input" id="v2searchinput" type="search" placeholder="搜索标题、日期…" ' +
          'aria-label="搜索关键词" autocomplete="off" spellcheck="false" />' +
          '<span class="v2-search-kbd" title="快捷键">Ctrl+K</span>' +
          '<button class="v2-search-close" id="v2searchclose" type="button" aria-label="关闭">✕</button>' +
        '</div>' +
        '<div class="v2-search-cats" id="v2searchcats" hidden role="group" aria-label="按分类筛选"></div>' +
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
      cats: document.getElementById("v2searchcats"),
    };
  }

  var ui = buildUI();
  if (!ui) return;

  function openPanel() {
    state.open = true;
    ui.panel.hidden = false;
    ui.btn.setAttribute("aria-expanded", "true");
    // 打开即为「加载中」状态，供读屏与视觉提示
    setBusy(!state.ready);
    if (!state.ready && !state.loading) {
      state.loading = true;
      loadIndex().then(function () {
        setBusy(false);
      }).catch(function () {
        setBusy(false);
        if (ui.input.value.trim()) {
          ui.foot.innerHTML = '<span class="v2-search-empty">索引加载失败，请稍后重试。</span>';
          ui.list.innerHTML = "";
        }
      });
    }
    // 空态先渲染「最近搜索 + 热门搜索」，让面板一打开就有可用入口
    if (!ui.input.value.trim()) renderIdle();
    setTimeout(function () { ui.input.focus(); ui.input.select(); }, 0);
  }
  function setBusy(b) {
    ui.panel.setAttribute("aria-busy", b ? "true" : "false");
    ui.input.setAttribute("aria-busy", b ? "true" : "false");
    ui.input.placeholder = b ? "索引加载中，稍候即可搜索…" : "搜索标题、日期…";
  }
  function closePanel() {
    state.open = false;
    ui.panel.hidden = true;
    ui.btn.setAttribute("aria-expanded", "false");
    ui.input.value = "";
    state.lastQuery = "";
    state.cat = "";
    state.allHits = [];
    if (ui.cats) { ui.cats.innerHTML = ""; ui.cats.hidden = true; }
    ui.list.innerHTML = "";
    ui.foot.innerHTML = "";
    setBusy(!state.ready);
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
      state.hits = [];
      state.allHits = [];
      state.active = -1;
      state.cat = "";
      if (ui.cats) { ui.cats.innerHTML = ""; ui.cats.hidden = true; }
      renderIdle();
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
    state.lastQuery = q;
    if (!state.idx) {
      ui.panel.setAttribute("aria-busy", "true");
      ui.foot.innerHTML = '<span class="v2-search-tip v2-search-loading"><i class="v2-search-spin"></i>索引加载中，请稍候…</span>';
      ui.list.innerHTML = "";
      loadIndex()
        .then(function () {
          ui.panel.setAttribute("aria-busy", "false");
          renderSearch(q);
        })
        .catch(function () {
          ui.panel.setAttribute("aria-busy", "false");
          ui.foot.innerHTML = '<span class="v2-search-empty">索引加载失败，请稍后重试。</span>';
          ui.list.innerHTML = "";
        });
      return;
    }
    renderSearch(q);
  }

  function renderSearch(q) {
    // 取全量命中（上限 500）用于分类统计；列表仍只渲染前 20 条
    var all = search(q, 500);
    state.allHits = all;
    var hits = state.cat
      ? all.filter(function (h) { return ((h.item && h.item.primary_cat) || "") === state.cat; })
      : all;
    state.hits = hits.slice(0, 20);
    state.active = state.hits.length ? 0 : -1;
    ui.foot.innerHTML = "";
    renderCatBar(all);
    if (!all.length) {
      ui.list.innerHTML = "";
      ui.foot.innerHTML =
        '<div class="v2-search-empty" role="presentation">' +
        '  <span>没找到「<b>' + esc(q) + '</b>」相关文章</span>' +
        '  <div class="v2-search-chips v2-search-empty-hint">' + chipsHtml(HOT_WORDS, 'is-hot') + '</div>' +
        '</div>';
      return;
    }
    // 仅记录「有结果」的查询，避免垃圾词污染最近搜索
    recentPush(q);
    if (!hits.length) {
      // 当前分类下无命中：保留分类栏，提示换个分类
      ui.list.innerHTML = "";
      ui.foot.innerHTML = '<span class="v2-search-tip">「' + esc(catLabel(state.cat)) +
        '」分类下没有「' + esc(q) + '」的结果，点上方「全部」或其他分类试试</span>';
      return;
    }
    var tip = state.cat
      ? '共 ' + hits.length + ' 条 · 已筛选「' + catLabel(state.cat) + '」 · Esc 关闭'
      : '共 ' + all.length + ' 条' + (all.length > 20 ? '（显示前 20）' : '') +
        ' · ↑↓ 选择 · Enter 打开 · Esc 关闭';
    ui.foot.innerHTML = '<span class="v2-search-tip">' + tip + '</span>';
    renderList();
  }

  /* ---------- 分类筛选栏：全部 + 各分类命中数（按数量降序）---------- */
  function renderCatBar(all) {
    if (!ui.cats) return;
    if (!all || !all.length) { ui.cats.innerHTML = ""; ui.cats.hidden = true; return; }
    var cnt = {}, order = [];
    for (var i = 0; i < all.length; i++) {
      var c = (all[i].item && all[i].item.primary_cat) || "";
      if (cnt[c] == null) { cnt[c] = 0; order.push(c); }
      cnt[c]++;
    }
    order.sort(function (a, b) { return cnt[b] - cnt[a]; });
    var html = '<button class="v2-cat-chip' + (state.cat ? "" : " is-on") +
      '" type="button" data-cat="" aria-pressed="' + (!state.cat) + '">全部 <i>' + all.length + '</i></button>';
    for (var j = 0; j < order.length; j++) {
      var k = order[j];
      if (!k) continue;
      html += '<button class="v2-cat-chip' + (state.cat === k ? " is-on" : "") +
        '" type="button" data-cat="' + esc(k) + '" aria-pressed="' + (state.cat === k) + '">' +
        esc(catLabel(k)) + ' <i>' + cnt[k] + '</i></button>';
    }
    ui.cats.innerHTML = html;
    ui.cats.hidden = false;
  }

  /* ---------- 空态：最近搜索 + 热门搜索 ---------- */
  function chipsHtml(words, extraCls) {
    var html = "";
    for (var i = 0; i < words.length; i++) {
      html += '<button class="v2-search-chip' + (extraCls ? " " + extraCls : "") +
        '" type="button" data-q="' + esc(words[i]) + '">' + esc(words[i]) + '</button>';
    }
    return html;
  }
  function renderIdle() {
    ui.list.innerHTML = "";
    var rec = recentGet();
    var html = "";
    if (rec.length) {
      html += '<div class="v2-search-recent" id="v2searchrecent">' +
        '<div class="v2-search-recent-hd"><span>最近搜索</span>' +
        '<button class="v2-search-recent-clear" id="v2searchrecentclear" type="button" title="清空最近搜索">清空</button></div>' +
        '<div class="v2-search-chips">';
      for (var i = 0; i < rec.length; i++) {
        html += '<span class="v2-search-chip" data-q="' + esc(rec[i]) + '" role="button" tabindex="0">' +
          '<span class="v2-search-chip-t">' + esc(rec[i]) + '</span>' +
          '<i class="v2-search-chip-x" data-del="' + esc(rec[i]) + '" role="button" tabindex="0" ' +
          'aria-label="删除记录 ' + esc(rec[i]) + '" title="删除">✕</i></span>';
      }
      html += '</div></div>';
    }
    html += '<div class="v2-search-hot">' +
      '<span class="v2-search-hot-label">' + (rec.length ? "热门搜索" : "试试搜索（支持标题 / 拼音 / 日期）") + '</span>' +
      '<div class="v2-search-chips">' + chipsHtml(HOT_WORDS, "is-hot") + '</div></div>';
    ui.foot.innerHTML = html;
  }
  function useQuery(q) {
    if (!q) return;
    ui.input.value = q;
    ui.input.focus();
    runSearch(q);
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

  /* 分类筛选：点 chip 切分类，当前查询重渲染 */
  if (ui.cats) {
    ui.cats.addEventListener("click", function (e) {
      if (!e.target.closest) return;
      var b = e.target.closest("[data-cat]");
      if (!b) return;
      e.preventDefault();
      e.stopPropagation();
      state.cat = b.getAttribute("data-cat") || "";
      var q = ui.input.value.trim();
      if (q) { renderSearch(q); ui.input.focus(); }
      else { state.cat = ""; renderIdle(); }
    });
  }

  /* 空态 chips 交互：点词复用查询 / 点 ✕ 删单条 / 点清空清全部 */
  ui.foot.addEventListener("click", function (e) {
    if (!e.target.closest) return;
    var del = e.target.closest("[data-del]");
    if (del) {
      e.preventDefault(); e.stopPropagation();
      recentDel(del.getAttribute("data-del"));
      renderIdle();
      ui.input.focus();
      return;
    }
    var clr = e.target.closest("#v2searchrecentclear");
    if (clr) {
      e.preventDefault(); e.stopPropagation();
      recentClear();
      renderIdle();
      ui.input.focus();
      return;
    }
    var chip = e.target.closest("[data-q]");
    if (chip) {
      e.preventDefault(); e.stopPropagation();
      useQuery(chip.getAttribute("data-q"));
    }
  });
  ui.foot.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    var t = e.target;
    if (!t || !t.closest) return;
    var del = t.closest("[data-del]");
    if (del) {
      e.preventDefault();
      recentDel(del.getAttribute("data-del"));
      renderIdle();
      return;
    }
    var clr = t.closest("#v2searchrecentclear");
    if (clr) { e.preventDefault(); recentClear(); renderIdle(); return; }
    var chip = t.closest("[data-q]");
    if (chip) { e.preventDefault(); useQuery(chip.getAttribute("data-q")); }
  });

  // 预加载：hover 按钮 200ms 后拉索引
  ui.btn.addEventListener("mouseenter", function () {
    if (!state.idx && !state.loading) {
      state.loading = true;
      loadIndex().then(function () { state.loading = false; }).catch(function () { state.loading = false; });
    }
  });

  // 首访性能优化（2026-10-17）：索引 1.19MB gzip，首访空闲预取 = 必拉大文件
  // → 改为仅在用户悬停搜索按钮时预取（上方 mouseenter 逻辑），首访零索引请求。
})();
