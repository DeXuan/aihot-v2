/* AI 每日晨报 · Service Worker
 * 版本号由构建后的 aihot-v2-fixups.py 按 index.html 的 ?v= 戳写入（占位符 202610140000）。
 * 策略：
 *   - 导航请求：network-first（保证每日新内容），失败回落缓存首页 → 断网可用
 *   - 静态资源：stale-while-revalidate（首屏秒开 + 后台静默更新）
 *   - 版本变化时 install→activate 自动清空旧缓存
 */
const SW_VER = '202612080905';
const CACHE = 'aihot-v2-' + SW_VER;
const MAX_ENTRIES = 80;
const ASSETS = [
  '/web/index.html',
  '/web/aihot-v2.css',
  '/web/aihot-v2.js',
  '/web/share.js',
  '/web/qrcode-lite.js',
  '/web/manifest.json',
  '/web/apple-touch-icon.png',
  // #454 2026-10-17：补全首屏实际引用的模块资源（SWR 预缓存，二访秒开）
  '/web/style-switch.js',
  '/web/bookmark.js',
  // #465 2026-10-18：功能 CSS 合并为 v2-extras.css（stats+rank+search）
  '/web/v2-extras.css',
  '/web/search.js',
  '/web/stats.js',
  '/web/rank.js'
];
const STATIC_RE = /\.(css|js|json|png|ico|svg|woff2?|xml)$/i;

const OFFLINE_HTML =
  '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>离线 · AI 每日晨报</title>' +
  '<style>html,body{margin:0;height:100%;background:#101418;color:#e8ecf1;' +
  'font:15px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;' +
  'display:flex;align-items:center;justify-content:center;text-align:center}' +
  'h1{font-size:19px;font-weight:600;margin:0 0 10px}p{margin:0;color:#9aa4b2;font-size:13px}' +
  'a{color:#3b82f6;text-decoration:none}</style>' +
  '<div><h1>当前处于离线状态</h1><p>已缓存的内容仍可访问，联网后自动刷新。</p>' +
  '<p style="margin-top:14px"><a href="/web/">重新加载</a></p></div>';

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => Promise.all(ASSETS.map((u) =>
        fetch(u, { cache: 'reload' })
          .then((r) => (r && r.ok ? c.put(u, r) : null))
          .catch(() => null))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

/** 缓存裁剪：超出上限时按插入顺序淘汰最早的静态条目（不动 /web/index.html）。 */
async function trim(cache) {
  try {
    const keys = await cache.keys();
    if (keys.length <= MAX_ENTRIES) return;
    for (const req of keys.slice(0, keys.length - MAX_ENTRIES)) {
      if (new URL(req.url).pathname === '/web/index.html') continue;
      await cache.delete(req);
    }
  } catch (err) { /* 裁剪失败不影响主流程 */ }
}

/** 导航：网络优先，失败回落缓存首页，再失败给离线页。 */
async function navigate(req) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(req);
    if (res && res.ok) cache.put('/web/index.html', res.clone());
    return res;
  } catch (err) {
    const hit = (await cache.match('/web/index.html')) || (await cache.match('/web/'));
    if (hit) return hit;
    return new Response(OFFLINE_HTML, {
      status: 200,
      headers: { 'Content-Type': 'text/html; charset=utf-8' }
    });
  }
}

/** 静态资源：stale-while-revalidate（缓存命中即刻返回 + 后台刷新）。 */
async function swr(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  const net = fetch(req)
    .then((res) => {
      if (res && res.ok) {
        cache.put(req, res.clone()).then(() => trim(cache));
      }
      return res;
    })
    .catch(() => null);
  if (hit) return hit;
  const res = await net;
  if (res) return res;
  // 版本查询串变化导致精确未命中时，退回不带查询串的预缓存副本（离线场景）
  const bare = await cache.match(new URL(req.url).pathname);
  if (bare) return bare;
  throw new Error('offline-miss');
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  let url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname === '/web/sw.js') return; // SW 脚本自身不进缓存，保证可更新

  // 推荐榜数据不进SW 缓存：rank.json 每天随构建变（0/9/18 点），
  // 但 .json 命中 STATIC_RE 会走 stale-while-revalidate，
  // 预缓存的副本会被当成新鲜数据直接返回 → 用户看到隔日榜单且无任何提示。
  // 这里显式旁路，交由 network 直取（rank.js 只在首屏数据缺失时才请求它）。
  if (url.pathname === '/web/data/rank.json') return;
  // search-index.json 每日随构建变（1.1MB）：同 rank.json 显式旁路，
  // 防 SW 缓存旧索引导致二访用户搜不到当日新文（2026-10-16）
  if (url.pathname === '/web/data/search-index.json') return;
  // 【v24-f2】L1 标题索引同全量索引：每日随构建变，显式旁路防 SW 返回旧索引
  if (url.pathname === '/web/data/search-titles.json') return;

  if (req.mode === 'navigate') { e.respondWith(navigate(req)); return; }
  if (STATIC_RE.test(url.pathname)) {
    e.respondWith(swr(req).catch(() => caches.match('/web/index.html').then((r) =>
      r || new Response('', { status: 504, statusText: 'offline' }))));
  }
});
