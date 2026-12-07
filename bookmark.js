/*
 * bookmark.js — 「AI 每日晨报」v2 本地收藏功能（独立脚本，与 share.js / aihot-v2.js 解耦）
 *
 * 功能概述：
 *   (1) 无需登录即可收藏文章——收藏记录存储到 localStorage，页面刷新后状态保留。
 *   (2) 每张卡片注入收藏按钮，点击切换 已收藏/未收藏 状态，按钮有明确视觉反馈。
 *   (3) 提供 window.__aihotBM 命名空间 API，登录后可调用 sync() 将本地收藏同步到服务端。
 *
 * 存储格式（localStorage key: aihot_v2_bookmarks）：
 *   [{ "url": "https://...", "title": "文章标题", "ts": 1727486000000, "synced": false }]
 *   - synced: false 表示本地新增、未同步到服务端；sync 成功后置为 true。
 *
 * 设计原则：
 *   - ES5 兼容（var / function），兼容微信内置 webview 旧版 JavaScriptCore。
 *   - 事件委托：document 上 1 个 click 监听覆盖全部卡片（含后续懒加载卡片）。
 *   - 幂等注入：脚本重复引入不重复注入按钮。
 *   - 安全铁律：标题文本仅经 textContent 渲染，全程无 innerHTML / eval。
 *   - 与 share.js 完全解耦：独立 IIFE、独立按钮类名（v2-bm vs v2-share）。
 *
 * 依赖契约：aihot-v2/spec/dom-contract.md（卡片结构 .v2-card > .v2-meta > .v2-read）
 */
(function () {
  'use strict';

  /* ---------- 常量 ---------- */
  var STORAGE_KEY = 'aihot_v2_bookmarks';
  var MAX_ITEMS = 500;  // 防止 localStorage 膨胀

  /* ---------- 工具函数 ---------- */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $all(sel, ctx) {
    var nodes = (ctx || document).querySelectorAll(sel);
    var arr = [];
    for (var i = 0; i < nodes.length; i++) arr.push(nodes[i]);
    return arr;
  }
  function text(el) { return el ? el.textContent : ''; }
  function make(tag, cls) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    return el;
  }

  /* ---------- SVG 图标（inline，避免外部依赖） ---------- */
  var ICON_EMPTY = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>';
  var ICON_FILLED = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>';

  /* ---------- 存储层 ---------- */
  function loadStore() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      var data = JSON.parse(raw);
      return Array.isArray(data) ? data : [];
    } catch (e) {
      return [];
    }
  }

  function saveStore(arr) {
    try {
      if (arr.length > MAX_ITEMS) arr = arr.slice(-MAX_ITEMS);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(arr));
    } catch (e) {
      /* localStorage 不可用（隐私模式 / 配额满）——静默降级，不影响浏览 */
    }
  }

  function findBookmark(url) {
    var store = loadStore();
    for (var i = 0; i < store.length; i++) {
      if (store[i].url === url) return store[i];
    }
    return null;
  }

  function toggleBookmark(url, title) {
    var store = loadStore();
    var existing = null;
    for (var i = 0; i < store.length; i++) {
      if (store[i].url === url) { existing = store[i]; break; }
    }
    var now = Date.now();
    if (existing) {
      /* 取消收藏：移除 */
      store.splice(i, 1);
      saveStore(store);
      return { action: 'removed', url: url };
    } else {
      /* 添加收藏 */
      store.push({
        url: url,
        title: title || '未命名文章',
        ts: now,
        synced: false
      });
      saveStore(store);
      return { action: 'added', url: url, ts: now };
    }
  }

  /* ---------- 按钮状态更新 ---------- */
  function updateBtnState(btn, isBookmarked) {
    if (isBookmarked) {
      btn.classList.add('is-bookmarked');
      btn.innerHTML = ICON_FILLED;
      btn.setAttribute('aria-label', '已收藏（点击取消）');
      btn.setAttribute('aria-pressed', 'true');
    } else {
      btn.classList.remove('is-bookmarked');
      btn.innerHTML = ICON_EMPTY;
      btn.setAttribute('aria-label', '收藏文章');
      btn.setAttribute('aria-pressed', 'false');
    }
  }

  /* ---------- Toast 提示 ---------- */
  function showToast(msg) {
    /* 复用 share.js 的 toast 系统（若存在） */
    if (window.__v2toast) {
      window.__v2toast(msg);
      return;
    }
    /* 降级：console 提示 */
    if (typeof console !== 'undefined' && console.log) {
      console.log('[收藏]', msg);
    }
  }

  /* ---------- 卡片扫描 & 按钮注入 ---------- */
  function initBookmark() {
    $all('.v2-card').forEach(function (card) {
      if (card.__v2bm) return;  // 幂等保护

      /* 提取文章 URL 和标题 */
      var ttl = card.querySelector('.v2-title');
      var ttlA = ttl && ttl.firstElementChild;
      var href = (ttlA && ttlA.getAttribute('href')) || '';
      if (!href) {
        var rd = card.querySelector('.v2-read');
        if (rd) href = rd.getAttribute('href') || '';
      }
      if (!href) return;  // 无链接目标则跳过

      var label = text(ttl).trim() || (ttlA ? text(ttlA).trim() : '') || '文章';

      /* 创建收藏按钮 */
      var btn = make('button', 'v2-bm');
      btn.type = 'button';
      btn.setAttribute('aria-label', '收藏文章');
      btn.setAttribute('aria-pressed', 'false');
      btn.__v2bmUrl = href;

      /* 设置初始状态 */
      var isBm = !!findBookmark(href);
      updateBtnState(btn, isBm);

      /* 插入到 .v2-meta 区域，放在 .v2-read 前面 */
      var meta = card.querySelector('.v2-meta');
      if (meta) {
        var read = meta.querySelector('.v2-read');
        if (read) {
          meta.insertBefore(btn, read);
        } else {
          meta.appendChild(btn);
        }
      } else {
        /* 无 meta 区域时，追加到卡片末尾 */
        card.appendChild(btn);
      }

      card.__v2bm = 1;
    });
  }

  /* ---------- 事件委托 ---------- */
  function isBmBtn(el) {
    var cls = el && el.className;
    if (typeof cls !== 'string') return false;  // SVG 元素
    var toks = cls.split(/\s+/);
    for (var i = 0; i < toks.length; i++) {
      if (toks[i] === 'v2-bm') return true;
    }
    return false;
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target, b = null;
    for (; t && t !== document; t = t.parentNode) {
      if (isBmBtn(t)) { b = t; break; }
    }
    if (!b) return;

    ev.preventDefault();
    ev.stopPropagation();

    var url = b.__v2bmUrl;
    if (!url) return;

    /* 提取标题 */
    var card = b.closest('.v2-card') || b.parentNode;
    var ttl = card.querySelector('.v2-title');
    var label = text(ttl).trim() || '文章';

    /* 切换收藏状态 */
    var result = toggleBookmark(url, label);
    var isBm = result.action === 'added';
    updateBtnState(b, isBm);

    /* 视觉反馈 */
    showToast(isBm ? '已收藏 ✓' : '已取消收藏');

    /* 触发全局事件，供其他模块监听 */
    try {
      var event = new CustomEvent('aihot:bookmark', {
        detail: {
          url: url,
          title: label,
          action: result.action,
          bookmarked: isBm
        }
      });
      document.dispatchEvent(event);
    } catch (e) { /* CustomEvent 不可用时静默降级 */ }
  });

  /* ---------- 公开 API ---------- */

  /* ---------- F4: 已读 / 稍后读 标记（可选字段，向后兼容旧数据） ---------- */
  function setFlag(url, patch) {
    var store = loadStore();
    for (var i = 0; i < store.length; i++) {
      if (store[i].url === url) {
        for (var k in patch) {
          if (patch[k] === null) { delete store[i][k]; } else { store[i][k] = patch[k]; }
        }
        saveStore(store);
        return store[i];
      }
    }
    return null;
  }
  function getFlag(url, key) {
    var store = loadStore();
    for (var i = 0; i < store.length; i++) {
      if (store[i].url === url) return store[i][key];
    }
    return undefined;
  }

  window.__aihotBM = {
    setFlag: setFlag,
    getFlag: getFlag,
    /** 获取全部本地收藏列表 */
    getBookmarks: function () {
      return loadStore();
    },
    /** 检查某 URL 是否已收藏 */
    isBookmarked: function (url) {
      return !!findBookmark(url);
    },
    /** 切换收藏状态 */
    toggle: function (url, title) {
      return toggleBookmark(url, title);
    },
    /** 获取未同步的收藏（登录后可用于同步到服务端） */
    getSyncQueue: function () {
      var store = loadStore();
      var queue = [];
      for (var i = 0; i < store.length; i++) {
        if (!store[i].synced) queue.push(store[i]);
      }
      return queue;
    },
    /** 标记收藏已同步到服务端 */
    markSynced: function (urls) {
      var store = loadStore();
      if (!urls) urls = [];
      var urlSet = {};
      for (var i = 0; i < urls.length; i++) urlSet[urls[i]] = true;
      for (var j = 0; j < store.length; j++) {
        if (urlSet[store[j].url]) store[j].synced = true;
      }
      saveStore(store);
    },
    /* 手动同步到服务端
     *  用法：__aihotBM.sync(function(err, result) { ... })
     *
     * ⚠️ 现状说明（2026-10-09 核实）：本接口**服务端未实现**。
     *   实测 POST /api/bookmarks/sync → 404（nginx 静态 404，从未解析请求体）；
     *   9006 端口 nginx 配置里没有任何 location /api/，数据库也无 bookmark 表。
     *   本站是纯静态站 + 无账号体系，因此「云端同步」功能实际不可用，
     *   保留此方法仅为将来接入真实后端时留出接口。
     *   调用方应处理 err 分支 —— 目前会收到「云端同步未启用」的明确提示。*/
    sync: function (callback) {
      var queue = this.getSyncQueue();
      if (queue.length === 0) {
        callback && callback(null, { synced: 0, message: '无需同步' });
        return;
      }
      var xhr = new XMLHttpRequest();
      /* ⚠️ 超时是必需的，不是可选优化：
         无 ontimeout 时，若服务端/反向代理挂起（不返回也不断开），
         readyState 永远停在 3<4，onreadystatechange 不会以成功态触发，
         也不会走 onerror → 调用方的按钮会**永久停在"同步中…"且 disabled**，
         用户只能刷新页面。加超时把"无限等待"变成"15 秒后明确失败"。
         浏览器对 XHR 的默认超时是 0（=永不超时），故必须显式设置。 */
      var TIMEOUT_MS = 15000;
      var settled = false;   // 幂等：确保 callback 只被调用一次
      function done(err, data) {
        if (settled) return;
        settled = true;
        callback && callback(err, data);
      }
      xhr.open('POST', '/api/bookmarks/sync', true);
      xhr.setRequestHeader('Content-Type', 'application/json');
      xhr.timeout = TIMEOUT_MS;
      xhr.ontimeout = function () {
        done('同步超时（' + (TIMEOUT_MS / 1000) + '秒无响应），请检查网络后重试');
      };
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4 || settled) return;
        if (xhr.status >= 200 && xhr.status < 300) {
          /*⚠️ 假成功陷阱（已修）：
             原实现在此直接 markSynced(urls) + 报"已同步 N 条"，
             把「客户端状态」与「服务端事实」解耦了。
             一旦有人加一个 return 200 的空壳 location（或反代兜底），
             UI 会立刻谎报同步成功，而数据从未落库 —— 静默数据丢失，
             比直接报错危险得多。

             现在必须**服务端回执确认**才标记：
               1) 响应体是可解析的 JSON
               2) ok === true
               3) 返回的 synced 数量与提交数一致
             任一不满足即视为失败，收藏保持"本地"状态。*/
          var ack = null;
          try { ack = JSON.parse(xhr.responseText || '{}'); } catch (e) { ack = null; }
          if (!ack || typeof ack !== 'object' || ack.ok !== true) {
            done('服务端未确认同步（返回内容不合法），收藏已保持本地状态');
            return;
          }
          if (typeof ack.synced === 'number' && ack.synced !== queue.length) {
            done('服务端仅确认 ' + ack.synced + '/' + queue.length + ' 条，其余保持本地');
            return;
          }
          var urls = [];
          for (var i = 0; i < queue.length; i++) urls.push(queue[i].url);
          window.__aihotBM.markSynced(urls);
          done(null, {
            synced: queue.length,
            message: ack.message || ('已同步 ' + queue.length + ' 条收藏')
          });
        } else {
          // 404 单独提示：让用户知道是"功能未启用"而非"网络故障"
          if (xhr.status === 404) {
            done('云端同步未启用（服务端无此接口），收藏仅保存在本浏览器');
          } else if (xhr.status === 413) {
            done('收藏数据过大，服务端拒绝接收');
          } else {
            done('同步失败: HTTP ' + xhr.status);
          }
        }
      };
      xhr.onerror = function () {
        done('网络错误');
      };
      // send 本身也可能抛（无效URL/已中止/安全策略拦截），不能让异常冒泡
      // 把按钮永久卡在 disabled 状态
      try {
        xhr.send(JSON.stringify({ bookmarks: queue }));
      } catch (e) {
        done('同步请求无法发送: ' + (e && e.message ? e.message : '未知错误'));
      }
    },
    /** 清除全部本地收藏 */
    clearAll: function () {
      saveStore([]);
      /* 重置所有按钮状态 */
      $all('.v2-bm').forEach(function (btn) {
        updateBtnState(btn, false);
      });
      showToast('已清除全部收藏');
    }
  };

  /* ---------- 页面加载完成后初始化 ---------- */
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initBookmark);
  } else {
    initBookmark();
  }
})();
