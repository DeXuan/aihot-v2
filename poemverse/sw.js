/* 梦笔 PoemVerse · Service Worker
   v1.9 修复：导航/HTML 采用 network-first —— 部署新版能立即生效，
   不再被旧缓存（ignoreSearch 曾导致 ?nocache 也命中旧 index）锁死。 */
const PV_SW_VER = "poemverse-v1.9";
const CORE = ["./", "./index.html", "./manifest.json", "./icon.svg"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(PV_SW_VER).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== PV_SW_VER).map(k => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  /* HTML / 导航：network-first，保证更新即时可见；离线回缓存 */
  if (req.mode === "navigate" || (url.pathname.endsWith(".html") || url.pathname.endsWith("/"))) {
    e.respondWith(
      fetch(req).then(res => {
        if (res && res.ok) {
          const clone = res.clone();
          caches.open(PV_SW_VER).then(c => c.put("./index.html", clone));
        }
        return res;
      }).catch(() => caches.match("./index.html") || caches.match(req))
    );
    return;
  }

  /* 静态资源：cache-first */
  e.respondWith(
    caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res && res.ok) {
        const clone = res.clone();
        caches.open(PV_SW_VER).then(c => c.put(req, clone));
      }
      return res;
    }))
  );
});
