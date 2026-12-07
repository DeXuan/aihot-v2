/**
 * Offline shell.
 *
 * Loom's promise is "your notes never leave this device"; the app itself should
 * also work without a network. The strategy is deliberately simple and safe for
 * a hashed-asset Vite build:
 *
 *  - `npm run build` stamps this file's `VERSION` (see the build script) so a new
 *    deploy invalidates the old cache;
 *  - navigation requests are network-first with a cache fallback, so a fresh
 *    deploy is picked up immediately but the app still opens offline;
 *  - hashed assets are cache-first (immutable by construction);
 *  - the API/semantic worker chunk is just another hashed asset.
 *
 * No user data is ever cached or uploaded: the cache holds only the shell.
 */
const VERSION = 'loom-mwn6o8s6';
const SHELL = `${VERSION}-shell`;

/**
 * Files that must exist for the app to boot offline. The trailing placeholder is
 * replaced at build time with the hashed asset list, because those names are
 * unknowable before the bundle exists — and a shell without its JS cannot boot
 * offline.
 */
const ASSET_LIST = ["./assets/AIPanel-t0UMLxgR.js","./assets/browser-dCISOrnY.js","./assets/CommandPalette-Dr-EfJSR.js","./assets/GraphView-CMlM4lV1.js","./assets/index-CDpJOf7O.css","./assets/index-Q96aEYqZ.js","./assets/PulseView-DBtmuuh6.js","./assets/semantic.worker-et4NjNVU.js","./assets/SettingsModal-DVG0LoxW.js","./assets/ShortcutSheet-BLybESM3.js","./assets/Sidebar-DQw8FsX0.js"];
const PRECACHE = ['./', './index.html', './manifest.webmanifest', ...ASSET_LIST];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(SHELL)
      .then((cache) =>
        // addAll is atomic: one 404 would abort the whole install, so add
        // entries individually and tolerate misses (e.g. a dev-only asset)
        Promise.all(PRECACHE.map((u) => cache.add(u).catch(() => undefined))),
      )
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // never touch cross-origin (AI endpoints)

  // Navigations must always yield a document, so they get an explicit fallback.
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(SHELL).then((c) => c.put('./index.html', copy)).catch(() => {});
          }
          return res;
        })
        // ignoreVary: the stored copy was fetched without the page's request
        // headers, and a Vary mismatch would otherwise look like a cache miss
        .catch(
          async () =>
            (await caches.match('./index.html', { ignoreVary: true })) ||
            (await caches.match('./', { ignoreVary: true })) ||
            Response.error(),
        ),
    );
    return;
  }

  // Everything else same-origin: cache-first, network as a fill-in.
  event.respondWith(
    caches.match(req, { ignoreVary: true }).then((hit) => {
      if (hit) return hit;
      return fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(SHELL).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => new Response('', { status: 504, statusText: 'offline' }));
    }),
  );
});
