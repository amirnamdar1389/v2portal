/* DigitalXSh service worker — آفلاین‌سازی اپ (v2.0.4) */
const VERSION = 'dxs-app-v2.0.4';
const CORE = [
  '/app/', '/app/app.css', '/app/app.js', '/app/i18n.js',
  '/app/offline.html', '/app/manifest.webmanifest',
  '/assets/img/app-icon.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await Promise.allSettled(CORE.map((url) => cache.add(new Request(url, { cache: 'reload' }))));
    self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k.startsWith('dxs-app-') && k !== VERSION).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // API: همیشه شبکه، در صورت خطا پاسخ پوششی
  if (url.pathname.startsWith('/api/')) {
    event.respondWith((async () => {
      try {
        return await fetch(req);
      } catch {
        return new Response(JSON.stringify({ ok: false, error: 'offline' }), {
          headers: { 'Content-Type': 'application/json' }, status: 503
        });
      }
    })());
    return;
  }

  // ناوبری: شبکه → کش → صفحهٔ آفلاین
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(req);
        const cache = await caches.open(VERSION);
        cache.put('/app/', fresh.clone());
        return fresh;
      } catch {
        return (await caches.match('/app/')) || (await caches.match('/app/offline.html')) || Response.error();
      }
    })());
    return;
  }

  // دارایی‌ها: کش اول
  event.respondWith((async () => {
    const hit = await caches.match(req);
    if (hit) return hit;
    try {
      const fresh = await fetch(req);
      if (fresh.ok) {
        const cache = await caches.open(VERSION);
        cache.put(req, fresh.clone());
      }
      return fresh;
    } catch {
      return Response.error();
    }
  })());
});
