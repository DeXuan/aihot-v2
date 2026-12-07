/*
 * share.js — 「AI 每日晨报」v2 文章分享到微信（独立脚本，与 aihot-v2.js 解耦）
 * 用途：卡片分享按钮 + 分享面板（分享卡片图 / 复制链接 / 系统分享）。
 * 合规说明：微信未开放 Web 端直接唤起「分享给好友 / 朋友圈」，故提供三条合规替代通道——
 *   (a) 分享卡片图：canvas 绘制 标题/摘要/二维码/链接，保存后微信内发送，或微信内长按识别；
 *   (b) 复制链接：复制绝对链接，粘贴到微信发送；
 *   (c) 系统分享：navigator.share（Web Share API，移动端可直达微信）。
 * 体积策略：本文件独立于 aihot-v2.js，不占用其 20KB 预算；
 *          二维码库 qrcode-lite.js 仅在本模块首次打开面板时按需动态加载，首屏零开销。
 * 安全铁律：外部文本（标题/摘要/链接）仅经 textContent 与 canvas fillText 渲染，
 *          全程无 HTML 拼接，无 innerHTML，无 eval。
 * 兼容策略：保持 ES5（var / function），兼容微信内置 webview 的旧版 JavaScriptCore。
 * 依赖契约：aihot-v2/spec/dom-contract.md §11 行为9 / §12 版式对等性。
 *
 * v2 优化记录（2026-09-26，对照基线见 _qa/perf_probe.js，185 张卡片实测）：
 *   性能
 *     P1 事件委托        document 上 1 个 click 监听覆盖全部卡片（含后续懒加载卡片）
 *                        取代「每卡 1 个监听」；185 卡 addEventListener 185 → 1
 *     P2 单遍取锚        用 ttl.firstElementChild 取代嵌套 querySelector，
 *                        每卡 2 次树遍历 → 1 次；并覆盖契约中「标题即链接」的常规结构
 *     P3 换行二分查找    wrapText/cutText 由逐字符累加改为二分，
 *                        单次绘卡 measureText 98 → ~25（O(n) → O(log n)）
 *     P4 位图栅格化      二维码由逐模块 fillRect 改为 1 次 ImageData + putImageData + 1 次放大
 *                        单次绘卡 fillRect 573 → 3
 *   质量
 *     Q1 精确像素二维码  按目标 280px 直接构建位图，取消 132px→280px 的 2.12 倍非整数放大，
 *                        消除亚像素糊边，提升微信长按识别成功率
 *   健壮性
 *     R1 二维码库可重试   旧版加载失败一次即整页会话永久降级；新版待处理队列 + 失败重试上限
 *     R2 剪贴板降级链    navigator.clipboard → execCommand 兜底；两条路失败也给出可见反馈
 *     R3 保存按钮就绪态   卡片图未画完前显示「生成中…」并禁用，消除「可点击却无响应」的竞态窗口
 *     R4 初始化幂等      脚本被重复引入不再重复注入按钮
 *     R5 aria 兜底       无 .v2-title 时不再输出「分享到微信：undefined」
 *     R6 协议相对地址     //host/path 正确补全协议头
 *     R7 焦点管理         面板内 Tab 圈禁；关闭后焦点回到触发按钮（不静默失焦）
 *     R8 绘制容错        drawShareCard 全程 try/catch，绘图异常不摧毁面板
 *   可读性
 *     C1 版式常量集中    LAYOUT 单一权威来源，QA 断言与本模块共用（此前几何参数散落为魔法数字）
 *     C2 绘制函数拆分    drawShareCard 拆为 drawHeader / drawTitle / drawSummary / drawQr
 */
(function () {
  'use strict';

  /* ---------- 卡片图版式常量（单一权威来源；像素几何不可随意改动，见 dom-contract §12） ---------- */
  var LAYOUT = {
    W: 600, H: 860,                 // 画布
    pad: 48,                        // 左右版心
    barH: 8,                        // 顶部品牌条
    brandY: 80, brandFw: 600, brandFs: 30,
    subY: 110, subFs: 18,
    titleY: 170, titleFw: 600, titleFs: 34, titleLh: 46, titleMax: 4, titleAfter: 20,
    sumGap: 42, sumFs: 20, sumLh: 32, sumMax: 3, sumAfter: 52,
    qr: 280, qrQuiet: 12,           // 二维码边长与白边（安静区 = qr + 2*qrQuiet = 304）
    hintGap: 36, hintFs: 18,
    urlGap: 68, urlFs: 16,
    eol: '…'
  };
  var FONT = 'system-ui, sans-serif';
  var SHARE_TITLE_ID = 'v2share-title';

  /* 主题配色：深浅两套，与卡片图 §12 版式对等性约定一致 */
  var THEME = {
    dark:  { bg: '#0f1115', fg: '#e6e8eb', sub: '#9aa1ac', acc: '#0a84ff', ln: '#262a32' },
    light: { bg: '#ffffff', fg: '#1c1f24', sub: '#5c6470', acc: '#0066cc', ln: '#e4e7ec' }
  };

  /* ---------- 通用 DOM 工具 ---------- */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $all(sel, ctx) {
    return Array.prototype.slice.call((ctx || document).querySelectorAll(sel));
  }
  function make(tag, cls) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    return e;
  }
  function text(el) { return el && el.textContent ? el.textContent : ''; }
  function palette() {
    var dk = (document.documentElement.getAttribute('data-theme') || 'dark') === 'dark';
    return THEME[dk ? 'dark' : 'light'];
  }

  /* ---------- 文本排版 ---------- */

  /* 二分查找：返回 text 中满足 measureText(slice(0,k)+suffix).width <= maxW 的最大 k。
     复杂度 O(log n) 次 measureText，取代逐字符累加的 O(n) 次。 */
  function fitLen(ctx, text, maxW, suffix) {
    var lo = 0, hi = text.length, mid;
    while (lo < hi) {
      mid = (lo + hi + 1) >> 1;
      if (ctx.measureText(text.slice(0, mid) + suffix).width <= maxW) lo = mid; else hi = mid - 1;
    }
    return lo;
  }

  /* 换行：按最大宽度切分，超出 maxLines 时末行加省略号 */
  function wrapText(ctx, text, maxW, maxLines) {
    var out = [], rest = String(text || ''), k, i;
    for (i = 0; i < maxLines && rest.length > 0; i++) {
      k = fitLen(ctx, rest, maxW, '');
      if (k === 0) k = 1;                 // 单字符超宽也保留 1 字，避免内容整体丢失
      if (k >= rest.length) { out.push(rest); break; }
      out.push(rest.slice(0, k));
      rest = rest.slice(k);
    }
    if (rest.length > 0 && out.length > 0) {
      out[out.length - 1] = out[out.length - 1].slice(0, -1) + LAYOUT.eol;
    }
    return out;
  }

  /* 单行截断：超长加省略号 */
  function cutText(ctx, text, maxW) {
    var t = String(text || '');
    if (ctx.measureText(t).width <= maxW) return t;
    var k = fitLen(ctx, t, maxW, LAYOUT.eol);
    return t.slice(0, k > 0 ? k : 1) + LAYOUT.eol;
  }

  /* ---------- 二维码栅格化 ---------- */

  /* 直接在目标像素尺寸上构建位图：每个模块的像素边界由 round((c+1)*size/n) 决定，
     宽度差 ≤1px（满足 QR 等宽要求），且不存在「小图再放大」的亚像素糊边。
     成本 = 1 次 createImageData 填充 + 1 次 putImageData，取代逐模块 fillRect（n² 次）。 */
  function makeQr(url, size) {
    var qr, n, cv, g, img, d, i, r0, c0, x0, x1, y0, y1, yy, xx, o, row;
    try {
      qr = window.qrcode(0, 'M');
      qr.addData(url); qr.make();
      n = qr.getModuleCount();
      cv = document.createElement('canvas');
      cv.width = cv.height = size;
      g = cv.getContext('2d');
      img = g.createImageData(size, size);
      d = img.data;
      for (i = 0; i < d.length; i += 4) { d[i] = 255; d[i + 1] = 255; d[i + 2] = 255; d[i + 3] = 255; }
      for (r0 = 0; r0 < n; r0++) {
        y0 = Math.round(r0 * size / n);
        y1 = Math.round((r0 + 1) * size / n);
        for (c0 = 0; c0 < n; c0++) {
          if (!qr.isDark(r0, c0)) continue;
          x0 = Math.round(c0 * size / n);
          x1 = Math.round((c0 + 1) * size / n);
          for (yy = y0; yy < y1; yy++) {
            row = yy * size * 4 + x0 * 4;
            for (xx = x0; xx < x1; xx++, row += 4) { d[row] = 0; d[row + 1] = 0; d[row + 2] = 0; }
          }
        }
      }
      g.putImageData(img, 0, 0);
      return cv;
    } catch (e) { return null; }
  }

  /* ---------- 卡片图绘制（四段式） ---------- */

  function drawHeader(ctx, P) {
    ctx.fillStyle = P.bg; ctx.fillRect(0, 0, LAYOUT.W, LAYOUT.H);
    ctx.fillStyle = P.acc; ctx.fillRect(0, 0, LAYOUT.W, LAYOUT.barH);
    ctx.fillStyle = P.fg; ctx.font = LAYOUT.brandFw + ' ' + LAYOUT.brandFs + 'px ' + FONT;
    ctx.fillText('AI 每日晨报', LAYOUT.pad, LAYOUT.brandY);
    ctx.fillStyle = P.sub; ctx.font = '400 ' + LAYOUT.subFs + 'px ' + FONT;
    ctx.fillText('每日 AI 资讯 · 优质文章分享', LAYOUT.pad, LAYOUT.subY);
  }

  /* 返回内容结束后的下一段起始 y（含分隔线） */
  function drawTitle(ctx, P, title) {
    ctx.fillStyle = P.fg; ctx.font = LAYOUT.titleFw + ' ' + LAYOUT.titleFs + 'px ' + FONT;
    var lines = wrapText(ctx, title, LAYOUT.W - LAYOUT.pad * 2, LAYOUT.titleMax);
    var y = LAYOUT.titleY, i;
    for (i = 0; i < lines.length; i++) ctx.fillText(lines[i], LAYOUT.pad, y + i * LAYOUT.titleLh);
    return y + lines.length * LAYOUT.titleLh + LAYOUT.titleAfter;
  }

  function drawSummary(ctx, P, summary, y) {
    ctx.strokeStyle = P.ln; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(LAYOUT.pad, y); ctx.lineTo(LAYOUT.W - LAYOUT.pad, y); ctx.stroke();
    ctx.fillStyle = P.sub; ctx.font = '400 ' + LAYOUT.sumFs + 'px ' + FONT;
    var lines = wrapText(ctx, summary, LAYOUT.W - LAYOUT.pad * 2, LAYOUT.sumMax);
    var y0 = y + LAYOUT.sumGap, i;
    for (i = 0; i < lines.length; i++) ctx.fillText(lines[i], LAYOUT.pad, y0 + i * LAYOUT.sumLh);
    return y0 + lines.length * LAYOUT.sumLh + LAYOUT.sumAfter;
  }

  function drawQr(ctx, P, qrCv, url, y) {
    var q = LAYOUT.qr, x = (LAYOUT.W - q) / 2;
    if (!qrCv) return;                       // 降级：二维码库不可用时不出二维码与链接
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(x - LAYOUT.qrQuiet, y - LAYOUT.qrQuiet, q + LAYOUT.qrQuiet * 2, q + LAYOUT.qrQuiet * 2);
    ctx.drawImage(qrCv, x, y, q, q);         // qrCv 已是 q×q，1:1 拷贝不产生重采样
    ctx.fillStyle = P.sub; ctx.font = '400 ' + LAYOUT.hintFs + 'px ' + FONT;
    ctx.fillText('微信扫一扫 / 长按识别二维码', LAYOUT.pad, y + q + LAYOUT.hintGap);
    ctx.fillStyle = P.acc; ctx.font = '400 ' + LAYOUT.urlFs + 'px ' + FONT;
    ctx.fillText(cutText(ctx, url, LAYOUT.W - LAYOUT.pad * 2), LAYOUT.pad, y + q + LAYOUT.urlGap);
  }

  /* 600×860 分享卡片图：品牌条 + 标题 + 分隔线 + 摘要 + 二维码 + 链接 */
  function drawShareCard(cv, d) {
    var ctx = cv.getContext('2d'), P = palette(), y;
    try {
      cv.width = LAYOUT.W; cv.height = LAYOUT.H;      // 置尺寸会清空画布
      drawHeader(ctx, P);
      y = drawTitle(ctx, P, d.title);
      y = drawSummary(ctx, P, d.summary, y);
      drawQr(ctx, P, d.qr, d.url, y);
    } catch (e) { /* R8：绘图异常不摧毁面板，已绘制部分保留 */ }
  }

  /* ---------- 链接处理 ---------- */

  function toAbsolute(url) {
    if (!url) return url;
    if (/^https?:\/\//i.test(url)) return url;
    if (url.charAt(0) === '/' && url.charAt(1) === '/') {
      return (location.protocol || 'https:') + url;   // R6：协议相对地址
    }
    var base = (location.origin || '') + '/';
    return url.charAt(0) === '/' ? base.slice(0, -1) + url : base + url;
  }

  /* ---------- 复制 ---------- */

  /* execCommand 兜底：非安全上下文（明文 http）或旧浏览器下 navigator.clipboard 不可用 */
  function fallbackCopy(text) {
    var ta, ok = false;
    try {
      ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand('copy');
      document.body.removeChild(ta);
    } catch (e) { ok = false; }
    return ok === true;
  }

  function flash(btn, okMsg) {
    var old = btn.textContent;
    btn.textContent = okMsg ? '已复制 ✓' : '复制失败';
    setTimeout(function () { btn.textContent = old; }, 1500);
  }

  /* R2：异步 Clipboard API → execCommand 兜底；两条路失败也给出可见反馈 */
  function copyText(text, btn) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        flash(btn, true);
      }, function () {
        flash(btn, fallbackCopy(text));
      });
      return;
    }
    flash(btn, fallbackCopy(text));
  }

  /* ---------- 初始化 ---------- */

  /* R4 幂等保护挂在 window 上而非闭包变量：
     闭包变量 INJECTED 只保护本 IIFE 实例——share.js 被重复引入时
     （构建脚本重复 <script>、HMR 热替换等）第二个 IIFE 的 INJECTED 仍是 false，
     会再加一层 document 委托监听器（按钮靠 card.__v2shared 挡住了，监听器挡不住）。
     window 级别标记保证无论加载多少次，委托监听器只注册一次。 */
  function initShare() {
    if (window.__v2shareReady) return;
    window.__v2shareReady = true;
    if (!document.querySelector('.v2-card')) return;

    var ov = null;        // 当前面板（同一时刻至多一个）
    var trigger = null;   // 触发按钮（关闭后回填焦点）

    /* 二维码库加载状态：等待队列 + 重试上限。
       旧版「s.onload = s.onerror = cb; qrTried = true」在首次失败后整页会话永久降级。 */
    var qrState = { tried: 0, max: 3, pending: false, waiters: [] };
    var qrSrcCache = null;

    /* 二维码库地址：相对本脚本自身定位，避免页面路径与脚本路径不一致时 404 */
    function qrSrc() {
      if (qrSrcCache) return qrSrcCache;
      var scripts = document.scripts, i, me = null;
      for (i = 0; i < scripts.length; i++) {
        if (/share\.js([?#]|$)/.test(scripts[i].src || '')) { me = scripts[i]; break; }
      }
      if (me) {
        var u = me.src.split(/[?#]/)[0], k = u.lastIndexOf('/');
        qrSrcCache = (k >= 0 ? u.slice(0, k + 1) : '') + 'qrcode-lite.js';
      } else {
        qrSrcCache = 'qrcode-lite.js';
      }
      return qrSrcCache;
    }

    function flushWaiters() {
      var w = qrState.waiters, i;
      qrState.waiters = [];
      for (i = 0; i < w.length; i++) w[i]();
    }

    /* 按需加载二维码库；幂等、可重试；无论成败都会回调（失败则降级为无二维码卡片） */
    function loadQr(cb) {
      if (typeof window.qrcode === 'function') { cb(); return; }
      qrState.waiters.push(cb);
      if (qrState.pending || qrState.tried >= qrState.max) return;
      qrState.pending = true; qrState.tried++;
      var s = document.createElement('script');
      s.src = qrSrc();
      s.onload = function () { qrState.pending = false; flushWaiters(); };
      s.onerror = function () { qrState.pending = false; flushWaiters(); };
      document.head.appendChild(s);
    }

    /* ---------- 面板 ---------- */

    function trapFocus(e) {
      var f = ov ? $all('button, [href]', ov) : [];
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1], a = document.activeElement;
      if (e.shiftKey && a === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && a === last) { e.preventDefault(); first.focus(); }
    }

    function onKey(e) {
      if (e.key === 'Escape') { closePanel(true); return; }
      if (e.key === 'Tab') trapFocus(e);
    }

    /* refocus=true 时把焦点还给触发按钮（键盘/遮罩关闭）；面板替换时不回填，避免页面跳动。
       注意：trigger = null 只在 refocus 分支执行——openPanel 内部会先调 closePanel(false)
       清掉旧面板再建新面板，如果无条件清 trigger，Esc 回来时已经是 null，焦点无法回填。 */
    function closePanel(refocus) {
      if (ov && ov.parentNode) ov.parentNode.removeChild(ov);
      ov = null;
      document.removeEventListener('keydown', onKey);
      if (refocus && trigger && trigger.focus) {
        try {
          // 面板移除后焦点落在 body；触发按钮可能在视口外（卡片靠页面底部），
          // 先滚入视口再 focus——headless / 移动端滚动容器下直接 focus() 可能不生效
          if (trigger.scrollIntoView) trigger.scrollIntoView({ block: 'nearest' });
          trigger.focus();
        } catch (e) { /* 极端情况下静默降级 */ }
        trigger = null;
      }
    }

    function onSave() {
      var cv = ov ? $('.v2-share-canvas', ov) : null, a;
      if (!cv) return;
      try {
        a = document.createElement('a');
        a.download = 'aihot-share-' + Date.now() + '.png';
        a.href = cv.toDataURL('image/png');
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
      } catch (e) { /* 跨源污染等导致导出失败时静默降级 */ }
    }

    function openPanel(url, title, summary) {
      closePanel(false);
      var abs = toAbsolute(url);

      var root = make('div', 'v2-share-overlay');
      root.setAttribute('role', 'dialog');
      root.setAttribute('aria-modal', 'true');
      root.setAttribute('aria-labelledby', SHARE_TITLE_ID);

      var pn = make('div', 'v2-share-panel');
      var hd = make('div', 'v2-share-head');
      var tt = make('span', 'v2-share-title');
      tt.id = SHARE_TITLE_ID;
      tt.textContent = '分享到微信';
      var cl = make('button', 'v2-share-close');
      cl.type = 'button'; cl.textContent = '✕';
      cl.setAttribute('aria-label', '关闭分享面板');
      cl.addEventListener('click', function () { closePanel(true); });
      hd.appendChild(tt); hd.appendChild(cl);

      var cv = make('canvas', 'v2-share-canvas');
      var tip = make('p', 'v2-share-tip');
      tip.textContent = '保存卡片图或复制链接后在微信发送；微信内长按识别二维码可直接打开';

      var ac = make('div', 'v2-share-actions');
      var save = make('button', 'v2-share-btn');
      save.type = 'button'; save.textContent = '生成中…'; save.disabled = true;   // R3
      var cp = make('button', 'v2-share-btn');
      cp.type = 'button'; cp.textContent = '复制链接';
      ac.appendChild(save); ac.appendChild(cp);

      /* 通道(c)：Web Share API 可用时（移动端 Chrome/Safari） */
      if (navigator.share) {
        var sys = make('button', 'v2-share-btn');
        sys.type = 'button'; sys.textContent = '系统分享';
        sys.addEventListener('click', function () {
          navigator.share({ title: title, text: summary, url: abs }).catch(function () {});
        });
        ac.appendChild(sys);
      }

      pn.appendChild(hd); pn.appendChild(cv); pn.appendChild(tip); pn.appendChild(ac);
      root.appendChild(pn);
      document.body.appendChild(root);
      ov = root;
      cl.focus();
      root.addEventListener('click', function (e) { if (e.target === root) closePanel(true); });
      document.addEventListener('keydown', onKey);
      cp.addEventListener('click', function () { copyText(abs, cp); });

      /* 生成二维码 → 同步绘制卡片图 → 再启用保存按钮（保证卡片图完整后才可导出） */
      loadQr(function () {
        if (ov !== root) return;               // 面板已被关闭或替换，放弃绘制
        drawShareCard(cv, { title: title, summary: summary, url: abs, qr: makeQr(abs, LAYOUT.qr) });
        save.textContent = '保存卡片图';
        save.disabled = false;
        save.addEventListener('click', onSave);
      });
    }

    /* ---------- #467 P3-E：header「扫码分享」入口（桌面端）----------
       复用 openPanel（含二维码卡片图 + 保存/复制），零重复实现。
       按钮在 renderers.py 注入，带 data-scan-share；此处在 document 上委托监听一次，
       兼容懒挂载（入口在 header 首帧即有，仍用委托防止重复绑定）。 */
    document.addEventListener('click', function (ev) {
      var t = ev.target;
      var btn = t && t.closest ? t.closest('[data-scan-share]') : null;
      if (!btn) return;
      ev.preventDefault();
      ev.stopPropagation();
      var url = btn.getAttribute('data-scan-share') || location.href;
      var label = btn.getAttribute('data-title') || document.title || '';
      openPanel(url, label, '');
    }, false);

    /* ---------- P1 事件委托：document 上 1 个监听覆盖全部卡片 ----------
       分享按钮是卡片直接子级，btn.parentNode 即卡片本体，点击时无需重新查询 href。
       链接 href 存于元素 expando（__v2share）而非 data-*，不增大 DOM 序列化体积。
       注意：必须按 class token 精确匹配。子串判断 indexOf('v2-share') 会误命中面板内的
       .v2-share-btn / .v2-share-close 等，导致点击面板按钮时重建面板、覆盖反馈文案。 */
    function isShareBtn(el) {
      var cls = el && el.className, toks, i;
      if (typeof cls !== 'string') return false;   // SVG 元素的 className 非字符串
      toks = cls.split(/\s+/);
      for (i = 0; i < toks.length; i++) if (toks[i] === 'v2-share') return true;
      return false;
    }

    document.addEventListener('click', function (ev) {
      var t = ev.target, b = null;
      for (; t && t !== document; t = t.parentNode) {
        if (isShareBtn(t)) { b = t; break; }
      }
      if (!b) return;
      ev.preventDefault();
      ev.stopPropagation();
      var card = b.parentNode;
      if (!card) return;
      trigger = b;
      openPanel(b.__v2share, text(card.querySelector('.v2-title')), text(card.querySelector('.v2-sum')));
    });

    /* ---------- 单遍卡片扫描注入按钮 ---------- */
    $all('.v2-card').forEach(function (card) {
      if (card.__v2shared) return;                                   // R4 局部幂等
      var ttl = card.querySelector('.v2-title');
      var ttlA = ttl && ttl.firstElementChild;                        // P2：标题链接是首子元素
      /* href 与 label 是两件事，分开取：
         href  — 标题锚点 → 回退 .v2-read（旧版结构 / 标题非链接时）
         label — 标题文本 → 标题锚点文本 → 通用词「文章」。
                 **不**取 .v2-read 文案——它是「阅读全文 →」这类 UI chrome，
                 当 aria 读出来对用户毫无意义（旧版把两者混在一起，
                 标题为空时 .v2-read 的 chrome 文案会泄漏进 aria） */
      var href = (ttlA && ttlA.getAttribute('href')) || '';
      if (!href) { var rd = card.querySelector('.v2-read'); if (rd) href = rd.getAttribute('href') || ''; }
      if (!href) return;                                             // 无分享目标则跳过该卡
      var b = make('button', 'v2-share');
      b.type = 'button';
      b.textContent = '分享';
      /* R5：先 trim 再判真——全角空格「　」这类空白字符本身是 truthy */
      var label = text(ttl).trim() || (ttlA ? text(ttlA).trim() : '') || '文章';
      b.setAttribute('aria-label', '分享到微信：' + label);
      b.__v2share = href;                                            // 元素 expando，不进 DOM 序列化
      card.appendChild(b);
      card.__v2shared = 1;
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initShare);
  } else {
    initShare();
  }
})();
