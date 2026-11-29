/* topic-filter.js — #478 P1-1 第 4 项：按主题筛选（多值 topics 维度的真实消费方）
 *
 * 为什么要独立成文件，而不是塞进 search.js
 * ------------------------------------------------------------------
 * search.js 已有明确的单一职责（关键词检索 + 按 primary_cat 筛选），内部状态
 * state.cat / state.hits / renderSearch 与「按主题筛选」的语义正交：
 *   - 搜索的筛选维度是 primary_cat（单值、互斥）
 *   - 主题的筛选维度是 topics[]（多值、可叠加）
 * 混进同一个面板会让「当前是搜词还是筛主题」变得不可判定（两种筛选同时生效
 * 时结果口径无法向用户解释）。故独立实现，共用同一份 search-index.json。
 *
 * 数据契约
 * ------------------------------------------------------------------
 * 唯一数据源 = /web/data/search-index.json 的 items[].topics（由
 * build_search_index.py → topics.py 的 topics_of() 生成，标题单源判定）。
 * 本模块**不重新推导主题**，只做筛选与渲染 —— 这样卡片 chip、专题页收录、
 * 本筛选项三者口径必然一致。
 *
 * 交互
 * ------------------------------------------------------------------
 * - 入口 1：卡片上的 <button data-topic="key">（renderers.render_topic_chips 输出）
 * - 入口 2：分类浏览 pane 顶部的「按主题浏览」chip 行（renderers._render_topic_nav）
 * - 多选：点第二个主题 = 交集（AND）。这样「AI + 健康」才是「AI 里讲健康的」，
 *   而不是把两个主题的所有文章堆一起（并集会让 1480 篇 AI 淹没一切）。
 * - 深链：#topic=ai-tools,health → 可分享、可刷新、可回退
 * - 面板内可再按 primary_cat 二次筛选（复用搜索面板的分类 chip 思路）
 */
(function () {
  if (window.__v2TopicFilterInited) return;
  window.__v2TopicFilterInited = true;

  var INDEX_URL = "/web/data/search-index.json";
  var MAX_RENDER = 60;          // 面板内最多渲染条数（一次点开的注意力上限）

  var $ = function (s, p) { return (p || document).querySelector(s); };
  var $all = function (s, p) {
    return Array.prototype.slice.call((p || document).querySelectorAll(s));
  };
  var esc = function (s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  };

  var state = {
    idx: null, ready: false, loading: false, promise: null,
    open: false,
    picked: [],           // 已选主题 key（保持点击顺序，便于展示）
    sub: "",              // 面板内 primary_cat 二次筛选
    labels: {},           // key -> 短名（从 DOM 的 chip 上采集，避免前端硬编码第二份）
  };

  /* ---------- 短名采集：以服务端渲染的 chip 为准，前端不写第二份中文名 ---------- */
  function harvestLabels() {
    // 卡片 chip 与导航 chip 都带 data-topic，文本即短名
    $all("[data-topic]").forEach(function (el) {
      var k = el.getAttribute("data-topic");
      if (!k || state.labels[k]) return;
      var txt = (el.textContent || "").trim();
      if (txt) state.labels[k] = txt;
    });
  }

  function loadIndex() {
    if (state.promise) return state.promise;
    state.loading = true;
    state.promise = fetch(INDEX_URL)
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (j) {
        /* 【v23-index】压缩键映射回全名（下游零改动） */
        var items = (j && j.i) || [];
        state.idx = items.map(function (x) {
          return {
            url: x.u, title: x.t, topics: x.tp, day: x.d,
            primary_cat: x.c, related_cats: x.rc,
          };
        });
        state.ready = true;
        state.loading = false;
        return state.idx;
      })
      .catch(function (e) {
        state.promise = null;
        state.loading = false;
        throw e;
      });
    return state.promise;
  }

  /* ---------- 面板 DOM（懒创建：只有用户第一次点主题 chip 才建） ---------- */
  var ui = null;
  function ensurePanel() {
    if (ui) return ui;
    var wrap = document.createElement("div");
    wrap.className = "v2-tfilter";
    wrap.innerHTML =
      '<div class="v2-tfilter-mask" data-tfclose="1"></div>' +
      '<div class="v2-tfilter-panel" role="dialog" aria-modal="true" ' +
        'aria-label="按主题筛选文章">' +
        '<div class="v2-tfilter-head">' +
          '<div class="v2-tfilter-picked" id="v2tfpicked"></div>' +
          '<button class="v2-tfilter-x" type="button" data-tfclose="1" aria-label="关闭">✕</button>' +
        '</div>' +
        '<div class="v2-tfilter-cats" id="v2tfcats" hidden></div>' +
        '<ul class="v2-tfilter-list" id="v2tflist"></ul>' +
        '<div class="v2-tfilter-foot" id="v2tffoot"></div>' +
      '</div>';
    document.body.appendChild(wrap);
    ui = {
      wrap: wrap,
      panel: $(".v2-tfilter-panel", wrap),
      picked: $("#v2tfpicked", wrap),
      cats: $("#v2tfcats", wrap),
      list: $("#v2tflist", wrap),
      foot: $("#v2tffoot", wrap)
    };
    return ui;
  }

  /* ---------- 核心：按 topics 交集筛选 ---------- */
  function filterItems() {
    if (!state.idx) return [];
    var want = state.picked;
    var out = [];
    for (var i = 0; i < state.idx.length; i++) {
      var it = state.idx[i];
      var tp = it.topics || [];
      if (!tp.length) continue;
      var ok = true;
      for (var j = 0; j < want.length; j++) {
        if (tp.indexOf(want[j]) < 0) { ok = false; break; }
      }
      if (!ok) continue;
      if (state.sub && (it.primary_cat || "") !== state.sub) continue;
      out.push(it);
    }
    // 日期倒序（新在前），同日按标题稳定排序，避免刷新顺序跳动
    out.sort(function (a, b) {
      var da = a.day || "", db = b.day || "";
      if (da !== db) return db < da ? -1 : 1;
      var ta = a.title || "", tb = b.title || "";
      return ta < tb ? -1 : (ta > tb ? 1 : 0);
    });
    return out;
  }

  function catLabel(k) {
    var LAB = {
      tools: "工具", insight: "洞察", research: "研究",
      industry: "行业", news: "新闻", shopping: "购物", travel: "旅行"
    };
    return LAB[k] || (k ? k : "其他");
  }

  function render() {
    var e = ensurePanel();
    var hits = filterItems();

    /* 已选主题（可逐个摘除；清空则关闭面板） */
    var ph = "";
    for (var i = 0; i < state.picked.length; i++) {
      var k = state.picked[i];
      ph += '<button class="v2-tfilter-tag" type="button" data-tfremove="' + esc(k) + '" ' +
        'aria-label="移除主题：' + esc(state.labels[k] || k) + '">' +
        esc(state.labels[k] || k) + ' <i>✕</i></button>';
      if (i < state.picked.length - 1) ph += '<span class="v2-tfilter-and">且</span>';
    }
    if (!ph) ph = '<span class="v2-tfilter-hint">未选择主题</span>';
    e.picked.innerHTML = ph;

    /* 面板内 primary_cat 二次筛选：只在命中集里出现过的分类才显示 */
    if (hits.length) {
      var cnt = {}, order = [];
      for (var m = 0; m < hits.length; m++) {
        var c = hits[m].primary_cat || "";
        if (cnt[c] == null) { cnt[c] = 0; order.push(c); }
        cnt[c]++;
      }
      order.sort(function (a, b) { return cnt[b] - cnt[a]; });
      var ch = '<button class="v2-cat-chip' + (state.sub ? "" : " is-on") +
        '" type="button" data-tfsub="" aria-pressed="' + (!state.sub) + '">全部 <i>' +
        hits.length + '</i></button>';
      for (var n = 0; n < order.length; n++) {
        var kk = order[n];
        if (!kk) continue;
        ch += '<button class="v2-cat-chip' + (state.sub === kk ? " is-on" : "") +
          '" type="button" data-tfsub="' + esc(kk) + '" aria-pressed="' +
          (state.sub === kk) + '">' + esc(catLabel(kk)) + ' <i>' + cnt[kk] + '</i></button>';
      }
      e.cats.innerHTML = ch;
      e.cats.hidden = false;
    } else {
      e.cats.innerHTML = "";
      e.cats.hidden = true;
    }

    /* 列表 */
    if (!hits.length) {
      e.list.innerHTML = "";
      e.foot.innerHTML = '<span class="v2-tfilter-empty">该主题组合下暂无文章' +
        (state.sub ? '（当前还叠加了「' + esc(catLabel(state.sub)) + '」筛选）' : '') + '</span>';
      return;
    }
    var shown = hits.slice(0, MAX_RENDER);
    var html = "";
    for (var p = 0; p < shown.length; p++) {
      var it = shown[p];
      html += '<li class="v2-tfilter-item">' +
        '<a href="' + esc(it.url) + '">' + esc(it.title) + '</a>' +
        (it.day ? '<span class="v2-tfilter-day">' + esc(it.day) + '</span>' : '') +
        '</li>';
    }
    e.list.innerHTML = html;
    e.foot.innerHTML = '<span class="v2-tfilter-tip">共 ' + hits.length + ' 篇' +
      (hits.length > MAX_RENDER ? '（显示前 ' + MAX_RENDER + ' 篇）' : '') + '</span>';
  }

  /* ---------- 深链同步：#topic=a,b ---------- */
  function readHash() {
    var h = location.hash || "";
    var m = h.match(/[#&]topic=([^&]+)/);
    if (!m) return null;
    try { return decodeURIComponent(m[1]).split(",").filter(Boolean); }
    catch (e) { return null; }
  }
  function writeHash() {
    if (!history.replaceState) return;
    var base = location.hash.replace(/[#&]topic=[^&]*/g, "").replace(/^#$/, "");
    var add = state.picked.length ? (base ? "&" : "#") + "topic=" +
      encodeURIComponent(state.picked.join(",")) : "";
    var nh = (base + add) || "";
    if (nh === location.hash) return;
    history.replaceState(null, "", nh ? nh : location.pathname + location.search);
  }

  function open(picked) {
    state.picked = picked || [];
    state.sub = "";
    state.open = true;
    var e = ensurePanel();
    e.wrap.classList.add("is-on");
    document.documentElement.classList.add("v2-tfilter-lock");
    render();
    writeHash();
    if (!state.ready && !state.loading) {
      e.foot.innerHTML = '<span class="v2-tfilter-tip">索引加载中…</span>';
      loadIndex().then(function () {
        render();
      }).catch(function () {
        e.list.innerHTML = "";
        e.foot.innerHTML = '<span class="v2-tfilter-empty">索引加载失败，请稍后重试</span>';
      });
    }
  }

  function close() {
    state.open = false;
    if (ui) ui.wrap.classList.remove("is-on");
    document.documentElement.classList.remove("v2-tfilter-lock");
    state.picked = [];
    state.sub = "";
    writeHash();
  }

  /* ---------- 事件：document 级委托（铁律：多实例入口禁 getElementById 绑定） ---------- */
  document.addEventListener("click", function (ev) {
    if (!ev.target.closest) return;

    /* 关闭 */
    var cl = ev.target.closest("[data-tfclose]");
    if (cl) { ev.preventDefault(); close(); return; }

    /* 移除已选主题 */
    var rm = ev.target.closest("[data-tfremove]");
    if (rm) {
      ev.preventDefault();
      var rk = rm.getAttribute("data-tfremove");
      state.picked = state.picked.filter(function (x) { return x !== rk; });
      if (!state.picked.length) { close(); return; }
      state.sub = "";
      render(); writeHash();
      return;
    }

    /* 面板内 primary_cat 二次筛选 */
    var sb = ev.target.closest("[data-tfsub]");
    if (sb && state.open) {
      ev.preventDefault();
      state.sub = sb.getAttribute("data-tfsub") || "";
      render();
      return;
    }

    /* 入口：卡片 chip / 导航 chip —— 点一个主题 = 从它开始筛；已有选择则追加（AND） */
    var tp = ev.target.closest("[data-topic]");
    if (tp) {
      ev.preventDefault();
      var key = tp.getAttribute("data-topic");
      if (!key) return;
      // 面板打开时点 chip → 切换该主题的加入/移除
      if (state.open) {
        if (state.picked.indexOf(key) >= 0) {
          state.picked = state.picked.filter(function (x) { return x !== key; });
          if (!state.picked.length) { close(); return; }
        } else {
          state.picked = state.picked.concat([key]);
        }
        state.sub = "";
        render(); writeHash();
      } else {
        open([key]);
      }
    }
  }, false);

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" && state.open) { close(); }
  });

  /* 深链进入：DOM 就绪后按 hash 自动打开 */
  function bootHash() {
    var picked = readHash();
    if (!picked || !picked.length) return;
    harvestLabels();
    open(picked);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      harvestLabels();
      bootHash();
    });
  } else {
    harvestLabels();
    bootHash();
  }

  // 供其他模块（如搜索面板「主题」入口）调用
  window.v2TopicFilter = { open: open, close: close, isOpen: function () { return state.open; } };
})();