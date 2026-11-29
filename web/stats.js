/* stats.js — 站点统计 tab 懒加载 + SVG 渲染（2026-10-13）
   纯原生，无外部依赖。SVG 手写图表，深色/浅色主题跟随 CSS 变量。
   🔴 2026-10-13：原读 --primary/--text/--border（站点未定义）→ 恒走深色兜底，
   浅色模式下白字不可见。改为读 stats.css 的 --stats-* 别名层（源自 --v2-*）。
*/
(function () {
  "use strict";

  var _loaded = false;
  var _data = null;

  // 颜色：直接读 CSS 变量，跟随主题
  function cssVar(name, fallback) {
    try {
      var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (e) { return fallback; }
  }

  function el(id) { return document.getElementById(id); }

  function esc(s) {
    if (s == null) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtNum(n) {
    if (n == null) return "0";
    n = Number(n) || 0;
    if (n >= 10000) return (n / 10000).toFixed(1) + "w";
    if (n >= 1000) return (n / 1000).toFixed(1) + "k";
    return String(n);
  }

  // ---- KPI 卡 ----
  function renderKpi(s, top) {
    if (!s) return;
    var html = "";
    var kpis = [
      { v: fmtNum(s.total_pv), l: "累计阅读" },
      { v: s.total_articles, l: "有阅读的文章" },
      { v: s.total_days, l: "有数据天数" },
      { v: fmtNum(top && top[0] ? top[0].pv : 0), l: "榜首 PV" },
    ];
    kpis.forEach(function (k) {
      html += '<div class="kpi-card"><div class="kpi-value">' + esc(k.v) + '</div><div class="kpi-label">' + esc(k.l) + '</div></div>';
    });
    el("statsKpi").innerHTML = html;
  }

  // ---- 30 天折线（SVG）----
  /* ---- 【v23-trend】PV 趋势：日 / 周 / 月 粒度切换 ---- */
  var _trendGran = "day";

  function bucketKey(day, gran) {
    if (gran === "month") return day.slice(0, 7);            // YYYY-MM
    // ISO 周（周一为始）：周四所在周为该周代表（简化的 ISO 周算法）
    var dt = new Date(day + "T00:00:00");
    var dayNum = (dt.getDay() + 6) % 7;                       // 周一=0
    dt.setDate(dt.getDate() - dayNum + 3);                    // 移到周四
    var yearStart = new Date(dt.getFullYear(), 0, 1);
    var week = Math.ceil(((dt - yearStart) / 86400000 + 1) / 7);
    return dt.getFullYear() + "-W" + (week < 10 ? "0" + week : week);
  }

  function aggregate(daily, gran) {
    if (gran === "day") return daily.map(function (d) { return { key: d.day, pv: d.pv, from: d.day }; });
    var order = [], map = {};
    daily.forEach(function (d) {
      var k = bucketKey(d.day, gran);
      if (!map[k]) { map[k] = { key: k, pv: 0, from: d.day, n: 0 }; order.push(k); }
      var b = map[k];
      b.pv += d.pv; b.n += 1;
      if (d.day < b.from) b.from = d.day;                      // 记录桶内最早一天
    });
    return order.map(function (k) { return map[k]; });
  }

  function renderTrendChart(daily) {
    var chart = el("statsDailyChart");
    if (!daily || !daily.length) { chart.innerHTML = '<div class="stats-empty">暂无数据</div>'; return; }
    var data = aggregate(daily, _trendGran);
    // 日粒度只画最近 30 天；周/月全量
    if (_trendGran === "day") data = data.slice(-30);
    var max = 0;
    data.forEach(function (d) { if (d.pv > max) max = d.pv; });
    if (max === 0) max = 1;

    var W = 900, H = 220, padL = 44, padR = 16, padT = 16, padB = 32;
    var innerW = W - padL - padR, innerH = H - padT - padB;
    var color = cssVar("--stats-primary", "#1d4ed8");
    var gridColor = cssVar("--stats-line", "rgba(0,0,0,.08)");
    var textColor = cssVar("--stats-text2", "#5b6472");

    var labelTitle = _trendGran === "day" ? "近30天" : _trendGran === "week" ? "周" : "月";
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="PV 趋势（按' + labelTitle + '）">';

    if (_trendGran === "day") {
      for (var i = 0; i <= 4; i++) {
        var y = padT + innerH * (1 - i / 4);
        var val = Math.round(max * i / 4);
        svg += '<line x1="' + padL + '" y1="' + y + '" x2="' + (W - padR) + '" y2="' + y + '" stroke="' + gridColor + '" stroke-width="0.5" stroke-dasharray="3 4" opacity="0.6"/>';
        svg += '<text x="' + (padL - 8) + '" y="' + (y + 4) + '" text-anchor="end" fill="' + textColor + '" font-size="12">' + fmtNum(val) + '</text>';
      }
      var pts = [];
      var n = data.length;
      for (var j = 0; j < n; j++) {
        var x = padL + (n === 1 ? 0 : innerW * j / (n - 1));
        var py = padT + innerH * (1 - data[j].pv / max);
        pts.push([x, py, data[j]]);
      }
      var dStr = pts.map(function (p, i2) { return (i2 === 0 ? "M" : "L") + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ");
      var area = dStr + " L" + (pts[n - 1][0]).toFixed(1) + "," + (padT + innerH) + " L" + pts[0][0].toFixed(1) + "," + (padT + innerH) + " Z";
      svg += '<path d="' + area + '" fill="' + color + '" opacity="0.15"/>';
      svg += '<path d="' + dStr + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>';
      pts.forEach(function (p) {
        svg += '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="3" fill="' + color + '"><title>' + p[2].day + ": " + p[2].pv + ' PV</title></circle>';
      });
      var step = Math.max(1, Math.floor(n / 8));
      for (var k = 0; k < n; k += step) {
        svg += '<text x="' + pts[k][0].toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" fill="' + textColor + '" font-size="12">' + data[k].key.slice(5) + '</text>';
      }
      if (n > 0) {
        svg += '<text x="' + pts[n - 1][0].toFixed(1) + '" y="' + (H - 8) + '" text-anchor="end" fill="' + textColor + '" font-size="12">' + data[n - 1].key.slice(5) + '</text>';
      }
    } else {
      /* 周/月：柱状图 */
      var bw = innerW / data.length;
      var barW = Math.min(48, bw * 0.62);
      for (var i3 = 0; i3 <= 4; i3++) {
        var y3 = padT + innerH * (1 - i3 / 4);
        var val3 = Math.round(max * i3 / 4);
        svg += '<line x1="' + padL + '" y1="' + y3 + '" x2="' + (W - padR) + '" y2="' + y3 + '" stroke="' + gridColor + '" stroke-width="0.5" stroke-dasharray="3 4" opacity="0.6"/>';
        svg += '<text x="' + (padL - 8) + '" y="' + (y3 + 4) + '" text-anchor="end" fill="' + textColor + '" font-size="12">' + fmtNum(val3) + '</text>';
      }
      data.forEach(function (d, i4) {
        var h = innerH * (d.pv / max);
        var x = padL + bw * i4 + (bw - barW) / 2;
        var y = padT + innerH - h;
        svg += '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + Math.max(1, h).toFixed(1) + '" rx="3" fill="' + color + '" opacity="0.75"><title>' + d.key + "（" + d.n + " 天）: " + d.pv + ' PV</title></rect>';
        svg += '<text x="' + (x + barW / 2).toFixed(1) + '" y="' + (y - 6) + '" text-anchor="middle" fill="' + textColor + '" font-size="11">' + fmtNum(d.pv) + '</text>';
        var lbl = _trendGran === "week" ? d.key.replace(/-W/, "\nW") : d.key;
        svg += '<text x="' + (x + barW / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" fill="' + textColor + '" font-size="11">' + (_trendGran === "week" ? d.key.slice(5) : d.key.slice(2)) + '</text>';
      });
    }
    svg += '</svg>';
    chart.innerHTML = svg;
  }

  /* 粒度按钮注入 + 重绘入口 */
  var _trendBtnsBound = false;
  function renderTrend(daily) {
    var head = el("statsDailyChart");
    if (!head) return;
    var section = head.closest(".stats-section") || head.parentElement;
    if (!_trendBtnsBound && section) {
      var h3 = section.querySelector("h3");
      if (h3) {
        var wrap = document.createElement("span");
        wrap.style.cssText = "float:right;display:inline-flex;gap:4px;";
        [["day", "日"], ["week", "周"], ["month", "月"]].forEach(function (pair) {
          var b = document.createElement("button");
          b.type = "button";
          b.textContent = pair[1];
          b.dataset.gran = pair[0];
          b.style.cssText = "font-size:12px;padding:2px 10px;border-radius:6px;border:1px solid var(--stats-line,rgba(255,255,255,.15));background:transparent;color:inherit;cursor:pointer;";
          b.addEventListener("click", function () {
            _trendGran = pair[0];
            Array.prototype.forEach.call(wrap.children, function (x) {
              x.style.background = x.dataset.gran === _trendGran ? "var(--stats-primary,#1d4ed8)" : "transparent";
              x.style.color = x.dataset.gran === _trendGran ? "#fff" : "inherit";
            });
            renderTrendChart(_data ? _data.daily : null);
          });
          wrap.appendChild(b);
        });
        h3.appendChild(wrap);
        _trendBtnsBound = true;
        // 初始高亮「日」
        var first = wrap.children[0];
        first.style.background = "var(--stats-primary,#1d4ed8)";
        first.style.color = "#fff";
      }
    }
    renderTrendChart(daily);
  }


  // ---- 分类横条图 ----
  function renderCatChart(cats) {
    var chart = el("statsCatChart");
    if (!cats || !cats.length) { chart.innerHTML = '<div class="stats-empty">暂无数据</div>'; return; }
    var max = 0;
    cats.forEach(function (c) { if (c.pv > max) max = c.pv; });
    if (max === 0) max = 1;
    var textColor = cssVar("--stats-text", "#14181d");
    var textColor2 = cssVar("--stats-text2", "#5b6472");
    var trackBg = cssVar("--stats-track", "rgba(0,0,0,.07)");
    var html = '<div style="display:grid;gap:8px;padding:4px 0;">';
    cats.forEach(function (c) {
      var pct = (c.pv / max) * 100;
      html += '<div style="display:grid;grid-template-columns:100px 1fr 90px;align-items:center;gap:12px;">';
      html += '<span style="font-size:12px;color:' + textColor2 + ';">' + esc(c.key) + '</span>';
      html += '<div style="position:relative;height:14px;background:' + trackBg + ';border-radius:7px;overflow:hidden;">';
      html += '<div class="cat-' + esc(c.key) + '" style="height:100%;width:' + pct.toFixed(2) + '%;background:var(--cat-c,#6366f1);opacity:0.8;border-radius:7px;transition:width 0.4s ease;"></div>';
      html += '</div>';
      html += '<span style="font-size:12px;color:' + textColor + ';text-align:right;font-variant-numeric:tabular-nums;">' + fmtNum(c.pv) + ' <span style="color:' + textColor2 + ';font-weight:400;">(' + c.articles + ')</span></span>';
      html += '</div>';
    });
    html += '</div>';
    chart.innerHTML = html;
  }

  // ---- TOP 50 列表 ----
  function renderTopList(top) {
    var list = el("statsTopList");
    if (!top || !top.length) { list.innerHTML = '<div class="stats-empty">暂无数据</div>'; return; }
    var html = "";
    top.forEach(function (t, i) {
      var rankCls = i < 3 ? " stats-rank top3" : " stats-rank";
      html += '<div class="stats-top-row">';
      html += '<span class="' + rankCls.replace(/\s+/g, " ") + '">' + (i + 1) + '</span>';
      html += '<span class="stats-title-cell"><a href="' + esc(t.url) + '" target="_blank" rel="noopener noreferrer">' + esc(t.title) + '</a></span>';
      html += '<span class="stats-pv-cell">' + fmtNum(t.pv) + '</span>';
      html += '<span class="stats-cat-cell">' + esc(t.cat) + '</span>';
      html += '</div>';
    });
    list.innerHTML = html;
  }

  // ---- 加载数据 ----
  function load() {
    if (_loaded) return;
    _loaded = true;
    el("statsKpi").innerHTML = '<div class="stats-loading">加载中…</div>';
    fetch("/web/data/stats.json")
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) {
        _data = d;
        el("statsUpdated").textContent = "更新于 " + (d.summary && d.summary.built_at || "—");
        /* 【v22.2】榜首 PV 取自 d.top[0].pv（summary 里没有 top 字段，旧取值恒 0） */
        renderKpi(d.summary, d.top);
        renderTrend(d.daily);
        renderCatChart(d.by_cat);
        renderTopList(d.top);
      })
      .catch(function (e) {
        el("statsKpi").innerHTML = '<div class="stats-empty">加载失败：' + esc(e.message) + '（<a href="/web/data/stats.json" style="color:inherit;">点此直接下载 JSON</a>）</div>';
      });
  }

  // ---- 触发监听 ----
  function bindTab() {
    var seg = document.getElementById("v2seg");
    if (seg) {
      seg.addEventListener("click", function (e) {
        var btn = e.target.closest('[data-pane="stats"]');
        if (btn && !_loaded) load();
      });
    }
    /* 【v22-stats】stats 已从主导航降级：深链 #pane=stats / 抽屉入口
     * 不经过 seg 按钮 → 原 bindTab 永远不触发，面板永久"加载中"。
     * 现在用 MutationObserver 监听 pane 显示（v2.js setPane 会 toggle
     * is-on），可见即懒加载；并主动检查当前 hash（直接深链进入）。 */
    var pane = el("stats-pane");
    if (pane && "MutationObserver" in window) {
      new MutationObserver(function () {
        if (pane.classList.contains("is-on") && !_loaded) load();
      }).observe(pane, { attributes: true, attributeFilter: ["class"] });
    }
    /* 【v22.1】hash 容错：允许尾部 query（#pane=stats?v=...） */
    if (/^#pane=stats(?:[?#]|$)/.test(location.hash || "")) load();
    window.addEventListener("hashchange", function () {
      if (/^#pane=stats(?:[?#]|$)/.test(location.hash || "") && !_loaded) load();
    });
  }

  // 页面加载完成后绑 tab；tab 内容本身懒加载
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindTab);
  } else {
    bindTab();
  }
})();
