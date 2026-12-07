/* 涌现 · 活体算法博物馆 · Service Worker
   策略：静态资产 cache-first（图标/manifest 不变）；HTML 导航 network-first（永远取最新版，离线回缓存） */
const CACHE = 'emergence-v10';
const ASSETS = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting())
  );
});
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
function cachePut(req, res) {
  if (res.ok && new URL(req.url).origin === location.origin) {
    const cp = res.clone();
    caches.open(CACHE).then(c => c.put(req, cp)).catch(() => {});
  }
}
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const req = e.request;
  const isNav = req.mode === 'navigate' || (req.headers.get('accept') || '').includes('text/html');
  if (isNav) {
    // 网络优先：先拿新版并回写缓存，失败才用缓存（离线）
    e.respondWith(
      fetch(req).then(res => { cachePut(req, res); return res; })
        .catch(() => caches.match('./index.html', { ignoreSearch: true })
          .then(hit => hit || caches.match('./')))
    );
    return;
  }
  // 静态资产：缓存优先
  e.respondWith(
    caches.match(req, { ignoreSearch: true }).then(hit => {
      if (hit) return hit;
      return fetch(req).then(res => { cachePut(req, res); return res; })
        .catch(() => caches.match('./index.html'));
    })
  );
});
