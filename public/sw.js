/* DigitalXSh service worker — offline shell + smart caching (v1.1.0) */
const VERSION = 'dxs-v1.4.0';
const SHELL = [
  '/',
  '/index.html',
  '/offline.html',
  '/assets/css/main.css?v=1.2.0',
  '/assets/js/config.js?v=1.2.0',
  '/assets/js/i18n.js?v=1.2.0',
  '/assets/js/i18n-extra.js?v=1.2.0',
  '/assets/js/i18n-langs.js?v=1.2.0',
  '/assets/js/i18n-v12.js?v=1.2.0',
  '/assets/js/i18n-v14.js?v=1.4.0',
  '/assets/data/pages.json',
  '/assets/css/pages.css?v=1.2.0',
  '/assets/js/prices.js?v=1.4.0',
  '/assets/js/app.js?v=1.4.0',
  '/assets/data/seo.json',
  '/assets/img/favicon.svg',
  '/assets/img/icon-192.png',
  '/assets/img/qr-bot.svg',
  '/manifest.webmanifest'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(VERSION)
      .then((cache) => cache.addAll(SHELL).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin') || url.pathname === '/healthz') return;

  // HTML: network first, fall back to cache, then to the offline page
  if (request.mode === 'navigate' || (request.headers.get('accept') || '').includes('text/html')) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(VERSION).then((c) => c.put(request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match(request).then((hit) => hit || caches.match('/index.html').then((shell) => shell || caches.match('/offline.html')))
        )
    );
    return;
  }

  // Static assets: cache first, then network (and store)
  event.respondWith(
    caches.match(request).then((hit) => {
      if (hit) return hit;
      return fetch(request)
        .then((res) => {
          if (res.ok && res.type === 'basic') {
            const copy = res.clone();
            caches.open(VERSION).then((c) => c.put(request, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match('/offline.html'));
    })
  );
});
