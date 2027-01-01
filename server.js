#!/usr/bin/env node
/**
 * DigitalXSh — production HTTP server
 * ---------------------------------------------------------------
 * Zero dependencies (only Node.js core modules), which makes it
 * light, fast and immune to `npm install` failures on a fresh VPS.
 *
 * Highlights
 *  - Binds on IPv6 `::` dual-stack  => IPv4 *and* IPv6 work
 *    (one of the most common causes of Cloudflare error 521 is an
 *    origin that only answers on IPv4 while Cloudflare connects
 *    over IPv6).
 *  - Brotli / gzip compression with an in-memory cache.
 *  - ETag + Cache-Control (immutable for hashed assets).
 *  - Real client IP resolution behind Cloudflare / Nginx.
 *  - /healthz for uptime monitors and Cloudflare health checks.
 *  - Tiny JSON API: /api/health, /api/config, /api/lead.
 *  - Graceful shutdown, keep-alive tuning, request timeouts.
 *
 * Environment variables (all optional):
 *  PORT           default 3000
 *  HOST           default "::"  (dual-stack)
 *  NODE_ENV       production | development
 *  SITE_ORIGIN    e.g. https://digitalxsh.com  (used in sitemap)
 *  TRUST_PROXY    default true (Cloudflare / Nginx)
 */

'use strict';

const http = require('node:http');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const zlib = require('node:zlib');
const crypto = require('node:crypto');
const os = require('node:os');

const VERSION = '2.2.0';
const STARTED_AT = Date.now();

const PORT = Number(process.env.PORT || 3000);
const BOT_PORT = Number(process.env.BOT_PORT || 3010);
const HOST = process.env.HOST || '::';
const ROOT = path.resolve(__dirname);
const PUBLIC_DIR = path.join(ROOT, 'public');
const DATA_DIR = path.join(ROOT, 'data');
const SITE_ORIGIN = (process.env.SITE_ORIGIN || '').replace(/\/+$/, '');
const IS_PROD = process.env.NODE_ENV !== 'development';
const TRUST_PROXY = String(process.env.TRUST_PROXY ?? 'true') !== 'false';

/* ------------------------------------------------------------------ */
/*  helpers                                                           */
/* ------------------------------------------------------------------ */

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.gif': 'image/gif',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.mp4': 'video/mp4',
  '.map': 'application/json; charset=utf-8'
};

const COMPRESSIBLE = new Set([
  'text/html', 'text/css', 'text/javascript', 'application/json',
  'application/manifest+json', 'image/svg+xml', 'application/xml',
  'text/plain'
]);

const LANGS = new Set(['fa', 'en', 'ar', 'ko', 'zh']);
const LANG_LIST = ['fa', 'en', 'ar', 'ko', 'zh'];

const log = (...args) => {
  const ts = new Date().toISOString().replace('T', ' ').slice(0, 19);
  console.log(`[${ts}]`, ...args);
};

function clientIp(req) {
  if (TRUST_PROXY) {
    const cf = req.headers['cf-connecting-ip'];
    if (cf) return String(cf).trim();
    const xff = req.headers['x-forwarded-for'];
    if (xff) return String(xff).split(',')[0].trim();
    const real = req.headers['x-real-ip'];
    if (real) return String(real).trim();
  }
  return (req.socket.remoteAddress || '').replace(/^::ffff:/, '');
}

/** Very small in-memory rate limiter (sliding window per IP+bucket). */
const buckets = new Map();
function rateLimit(key, limit, windowMs) {
  const now = Date.now();
  const entry = buckets.get(key);
  if (!entry || now - entry.start > windowMs) {
    buckets.set(key, { start: now, count: 1 });
    return true;
  }
  entry.count += 1;
  return entry.count <= limit;
}
setInterval(() => {
  const now = Date.now();
  for (const [k, v] of buckets) if (now - v.start > 10 * 60_000) buckets.delete(k);
}, 5 * 60_000).unref();

/* Compression cache: key = file path + mtime + encoding */
const compressCache = new Map();
const MAX_CACHE_BYTES = 24 * 1024 * 1024;
let cacheBytes = 0;

function pickEncoding(req) {
  const accept = String(req.headers['accept-encoding'] || '');
  if (/\bbr\b/.test(accept)) return 'br';
  if (/\bgzip\b/.test(accept)) return 'gzip';
  return null;
}

function compress(buffer, encoding, cacheKey) {
  const hit = compressCache.get(cacheKey);
  if (hit) return hit;
  const out = encoding === 'br'
    ? zlib.brotliCompressSync(buffer, {
        params: {
          [zlib.constants.BROTLI_PARAM_QUALITY]: 10,
          [zlib.constants.BROTLI_PARAM_SIZE_HINT]: buffer.length
        }
      })
    : zlib.gzipSync(buffer, { level: 7 });
  if (cacheBytes + out.length < MAX_CACHE_BYTES) {
    compressCache.set(cacheKey, out);
    cacheBytes += out.length;
  }
  return out;
}

function securityHeaders(res) {
  // NOTE: no X-Frame-Options / frame-ancestors on purpose — the site must be
  // embeddable (previews, dashboards). Clickjacking is mitigated by the
  // absence of any state-changing GET endpoint.
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
  res.setHeader('X-XSS-Protection', '0');
  res.setHeader('Permissions-Policy', 'geolocation=(), microphone=(), camera=(), payment=()');
  res.setHeader(
    'Content-Security-Policy',
    [
      "default-src 'self'",
      "img-src 'self' data: blob:",
      "style-src 'self' 'unsafe-inline'",
      "script-src 'self' 'unsafe-inline'",
      "font-src 'self' data:",
      "connect-src 'self'",
      "manifest-src 'self'",
      "worker-src 'self'",
      "base-uri 'self'",
      "form-action 'self'",
      "object-src 'none'"
    ].join('; ')
  );
  res.setHeader('Strict-Transport-Security', 'max-age=31536000; includeSubDomains');
}

function sendJson(res, status, payload, req) {
  const body = Buffer.from(JSON.stringify(payload));
  const encoding = req && body.length > 512 ? pickEncoding(req) : null;
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': body.length,
    'Cache-Control': 'no-store'
  });
  res.end(req && req.method === 'HEAD' ? undefined : body);
}

function sendText(res, status, text, type = 'text/plain; charset=utf-8') {
  const body = Buffer.from(text);
  res.writeHead(status, {
    'Content-Type': type,
    'Content-Length': body.length,
    'Cache-Control': 'no-cache'
  });
  res.end(body);
}

const HTML_404 = `<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>۴۰۴ — صفحه پیدا نشد | DigitalXSh</title>
<style>
  :root{color-scheme:dark}
  body{margin:0;min-height:100vh;display:grid;place-items:center;background:#05060c;color:#eaf1ff;
       font-family:system-ui,-apple-system,"Segoe UI",sans-serif;text-align:center;padding:24px}
  .card{max-width:520px;padding:44px 32px;border-radius:26px;background:rgba(255,255,255,.04);
        border:1px solid rgba(255,255,255,.09);backdrop-filter:blur(14px)}
  h1{font-size:clamp(38px,11vw,68px);margin:0 0 8px;
     background:linear-gradient(120deg,#4dc3ff,#a78bfa 55%,#f5c451);
     -webkit-background-clip:text;background-clip:text;color:transparent}
  p{color:#9fb0cc;line-height:1.9;margin:0 0 26px}
  a{display:inline-block;padding:14px 28px;border-radius:999px;text-decoration:none;font-weight:700;
    color:#04121f;background:linear-gradient(135deg,#4dc3ff,#5aa8ff 60%,#a78bfa)}
</style>
<div class="card"><h1>404</h1><p>این صفحه پیدا نشد.<br>This page could not be found.<br>الصفحة غير موجودة.</p>
<a href="/">بازگشت به خانه · Back home · العودة</a></div></html>`;

/* ------------------------------------------------------------------ */
/*  static file serving                                               */
/* ------------------------------------------------------------------ */

async function serveStatic(req, res, urlPath) {
  // Resolve + jail inside PUBLIC_DIR
  const decoded = decodeURIComponent(urlPath);
  if (decoded.includes('\0')) return sendText(res, 400, 'Bad request');

  let rel = decoded.replace(/^\/+/, '');
  if (rel === '' || rel.endsWith('/')) rel += 'index.html';

  const filePath = path.normalize(path.join(PUBLIC_DIR, rel));
  if (!filePath.startsWith(PUBLIC_DIR + path.sep)) return sendText(res, 403, 'Forbidden');

  let stat;
  try {
    stat = await fsp.stat(filePath);
  } catch {
    return false; // caller decides (404 / SPA fallback)
  }
  if (stat.isDirectory()) return false;

  const ext = path.extname(filePath).toLowerCase();
  const type = MIME[ext] || 'application/octet-stream';
  const etag = `W/"${stat.size.toString(16)}-${Math.floor(stat.mtimeMs).toString(16)}"`;

  // Cache policy
  let cacheControl = 'public, max-age=0, must-revalidate';
  if (/\.(woff2?|png|jpe?g|webp|avif|svg|ico|gif|mp4)$/.test(ext)) {
    cacheControl = 'public, max-age=31536000, immutable';
  } else if (/\.(css|js|mjs)$/.test(ext)) {
    cacheControl = 'public, max-age=604800';
  } else if (ext === '.html') {
    cacheControl = 'public, max-age=0, must-revalidate';
  } else if (/\.(txt|xml|webmanifest)$/.test(ext)) {
    cacheControl = 'public, max-age=3600';
  }

  const headers = {
    'Content-Type': type,
    'Cache-Control': cacheControl,
    ETag: etag,
    'Last-Modified': new Date(stat.mtimeMs).toUTCString(),
    Vary: 'Accept-Encoding'
  };

  if (req.headers['if-none-match'] === etag) {
    res.writeHead(304, headers);
    return res.end(), true;
  }

  let body = await fsp.readFile(filePath);
  const baseType = type.split(';')[0];
  const encoding = COMPRESSIBLE.has(baseType) && body.length > 1024 ? pickEncoding(req) : null;

  if (encoding) {
    body = compress(body, encoding, `${filePath}:${stat.mtimeMs}:${encoding}`);
    headers['Content-Encoding'] = encoding;
  }
  headers['Content-Length'] = body.length;

  res.writeHead(200, headers);
  if (req.method === 'HEAD') return res.end(), true;
  res.end(body);
  return true;
}

/* ------------------------------------------------------------------ */
/*  API                                                               */
/* ------------------------------------------------------------------ */

async function appendLead(payload) {
  await fsp.mkdir(DATA_DIR, { recursive: true });
  const line = JSON.stringify(payload) + '\n';
  await fsp.appendFile(path.join(DATA_DIR, 'leads.jsonl'), line, 'utf8');
}

function readBody(req, limit = 16 * 1024) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on('data', (c) => {
      size += c.length;
      if (size > limit) {
        reject(new Error('payload_too_large'));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

const clean = (v, max = 400) => String(v ?? '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max);

/* ─────────────────────────── live prices (v1.4.0) ───────────────────────────
   Server-side proxy so the browser never talks to third-party APIs (no CORS
   problems, no keys in the frontend). Cached for 5 minutes, and an outage falls
   back to the last good snapshot instead of showing zeros. */
const PRICE_TTL_MS = 5 * 60_000;
let priceCache = { at: 0, data: null };

async function fetchJson(url, init = {}) {
  const res = await fetch(url, {
    ...init,
    signal: AbortSignal.timeout(6000),
    headers: { 'user-agent': `DigitalXSh/${VERSION}`, accept: 'application/json', ...(init.headers || {}) }
  });
  if (!res.ok) throw new Error(`http_${res.status}`);
  return res.json();
}

async function livePrices(force = false) {
  if (!force && priceCache.data && Date.now() - priceCache.at < PRICE_TTL_MS) {
    return { ...priceCache.data, cached: true, age: Math.round((Date.now() - priceCache.at) / 1000) };
  }
  const prev = priceCache.data || {};
  const got = { usd: 0, ton: 0, source: [] };

  try {
    const j = await fetchJson('https://api.wallex.ir/v1/markets');
    const v = Number(j?.result?.USDTTMN?.stats?.lastPrice) || 0;
    if (v > 1000) { got.usd = v; got.source.push('wallex'); }
  } catch {}
  if (!got.usd) {
    try {
      const j = await fetchJson('https://api.nobitex.ir/v2/orderbook/USDTIRT');
      let v = Number(j?.lastTradePrice || j?.lastUpdate?.price || 0);
      if (v > 1_000_000) v /= 10;
      if (v > 1000) { got.usd = v; got.source.push('nobitex'); }
    } catch {}
  }
  try {
    const j = await fetchJson('https://api.binance.com/api/v3/ticker/price?symbol=TONUSDT');
    const v = Number(j?.price) || 0;
    if (v > 0) { got.ton = v; got.source.push('binance'); }
  } catch {}
  if (!got.ton) {
    try {
      const j = await fetchJson('https://api.coingecko.com/api/v3/simple/price?ids=the-open-network&vs_currencies=usd');
      const v = Number(j?.['the-open-network']?.usd) || 0;
      if (v > 0) { got.ton = v; got.source.push('coingecko'); }
    } catch {}
  }

  const envUsd = Number(process.env.USD_TOMAN || 0);
  const envTon = Number(process.env.TON_USD || 0);
  const usd = got.usd || envUsd || Number(prev.usd_toman || 0);
  const ton = got.ton || envTon || Number(prev.ton_usd || 0);
  if ((!got.usd && envUsd) || (!got.ton && envTon)) got.source.push('env');
  const tonMarkup = Number(process.env.TON_MARKUP_PERCENT || 3);
  const starsUsd = Number(process.env.STARS_USD || 0.0175);
  const starsMarkup = Number(process.env.STARS_MARKUP_PERCENT || 12);
  const ok = Boolean(usd && ton);
  const data = {
    ok,
    usd_toman: Math.round(usd),
    ton_usd: Number(ton.toFixed(4)),
    ton_toman: usd && ton ? Math.round(ton * usd * (1 + tonMarkup / 100)) : Number(prev.ton_toman || 0),
    stars_toman: usd ? Math.ceil((starsUsd * usd * (1 + starsMarkup / 100)) / 1000) * 1000 : Number(prev.stars_toman || 0),
    stars_usd: starsUsd,
    source: got.source.join('+') || prev.source || 'cache',
    updated_at: new Date().toISOString(),
    stale: false,
    version: VERSION
  };
  if (ok) {
    priceCache = { at: Date.now(), data };
    return data;
  }
  if (prev.ok) {
    return { ...prev, stale: true, age: Math.round((Date.now() - priceCache.at) / 1000) };
  }
  return { ...data, ok: false, error: 'prices_unavailable' };
}

async function handleApi(req, res, pathname) {
  const method = req.method;

  if (pathname === '/api/health' || pathname === '/healthz') {
    const mem = process.memoryUsage();
    return sendJson(res, 200, {
      status: 'ok',
      service: 'digitalxsh',
      version: VERSION,
      langs: LANG_LIST,
      pages: Object.keys((await contentPages()).pages || {}),
      uptime: Math.round((Date.now() - STARTED_AT) / 1000),
      now: new Date().toISOString(),
      pid: process.pid,
      node: process.version,
      memoryMb: Math.round(mem.rss / 1048576),
      ipv6: true,
      bot: { panel: '/bot', service: process.env.SERVICE_NAME || 'digitalxsh-bot' }
    }, req);
  }

  if (pathname === '/api/prices' && (method === 'GET' || method === 'HEAD')) {
    if (!rateLimit(`prices:${clientIp(req)}`, 90, 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    try {
      const force = new URL(req.url, 'http://local').searchParams.get('refresh') === '1';
      const data = await livePrices(force);
      res.setHeader('Cache-Control', 'public, max-age=60');
      return sendJson(res, 200, data, req);
    } catch (err) {
      return sendJson(res, 200, { ok: false, error: 'prices_unavailable', detail: clean(err.message, 120) }, req);
    }
  }

  if (pathname === '/api/config' && (method === 'GET' || method === 'HEAD')) {
    try {
      const cfg = await fsp.readFile(path.join(PUBLIC_DIR, 'assets/js/config.js'), 'utf8');
      return sendJson(res, 200, { ok: true, version: VERSION, configFile: '/assets/js/config.js', raw: cfg.length }, req);
    } catch {
      return sendJson(res, 500, { ok: false }, req);
    }
  }

  if (pathname === '/api/lead') {
    if (method !== 'POST') return sendJson(res, 405, { ok: false, error: 'method_not_allowed' }, req);
    if (!rateLimit(`lead:${clientIp(req)}`, 8, 10 * 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    let data;
    try {
      data = JSON.parse((await readBody(req)) || '{}');
    } catch {
      return sendJson(res, 400, { ok: false, error: 'invalid_json' }, req);
    }
    const record = {
      ts: new Date().toISOString(),
      ip: clientIp(req),
      ua: clean(req.headers['user-agent'], 220),
      ref: clean(req.headers.referer, 220),
      lang: clean(data.lang, 8),
      service: clean(data.service, 60),
      plan: clean(data.plan, 60),
      qty: Math.max(1, Math.min(999, Number(data.qty) || 1)),
      phone: clean(data.phone, 40),
      note: clean(data.note, 600)
    };
    try {
      await appendLead(record);
    } catch (err) {
      log('lead write failed:', err.message);
      return sendJson(res, 500, { ok: false, error: 'storage_failed' }, req);
    }
    return sendJson(res, 200, { ok: true, id: crypto.randomUUID() }, req);
  }

  return sendJson(res, 404, { ok: false, error: 'not_found' }, req);
}

/* ------------------------------------------------------------------ */
/*  router                                                            */
/* ------------------------------------------------------------------ */

const server = http.createServer(async (req, res) => {
  const started = process.hrtime.bigint();
  securityHeaders(res);
  res.setHeader('Server', 'DigitalXSh');

  let pathname = '/';
  try {
    const url = new URL(req.url, 'http://localhost');
    pathname = url.pathname;
  } catch {
    return sendText(res, 400, 'Bad request');
  }

  // Normalise duplicate slashes
  if (pathname.length > 1) pathname = pathname.replace(/\/{2,}/g, '/').replace(/\/$/, '') || '/';

  res.on('finish', () => {
    const ms = Number(process.hrtime.bigint() - started) / 1e6;
    if (IS_PROD) {
      log(`${req.method} ${pathname} ${res.statusCode} ${ms.toFixed(1)}ms ${clientIp(req)}`);
    } else if (!pathname.startsWith('/assets')) {
      log(`${req.method} ${pathname} ${res.statusCode} ${ms.toFixed(1)}ms`);
    }
  });

  try {
    // ---- v1.7.0 AbanGateway: buyer return + server-to-server webhook ----
    if (pathname === '/api/pay/aban') {
      return await handleAbanHook(req, res);
    }
    // ---- v2.2.0 ParsPal / Vandar: buyer return (GET) + server callback (POST) ----
    if (pathname === '/api/pay/parspal' || pathname === '/api/pay/vandar') {
      return await handleHostedPay(req, res, pathname.endsWith('parspal') ? 'parspal' : 'vandar');
    }
    if (pathname === '/track') {
      res.setHeader('Cache-Control', 'no-store');
      res.setHeader('X-Robots-Tag', 'noindex, nofollow');
      return await serveStatic(req, res, '/track.html');
    }
    if (pathname === '/pay/result') {
      res.setHeader('Cache-Control', 'no-store');
      res.setHeader('X-Robots-Tag', 'noindex, nofollow');
      return await serveStatic(req, res, '/pay.html');
    }

    // ---- v2.0.0 app shell: /app و همهٔ مسیرهای داخلی آن ----
    // نکته: سرور اسلش پایانی را حذف می‌کند، پس /app/ هم به همین شاخه می‌رسد.
    if (pathname === '/app' || pathname.startsWith('/app/')) {
      res.setHeader('Link', '</app/manifest.webmanifest>; rel=manifest, </app/app.css>; rel=preload; as=style');
      if (pathname !== '/app' && (await serveStatic(req, res, pathname))) return;
      if (pathname === '/app' || !/\.[a-z0-9]{2,5}$/i.test(pathname)) {
        res.setHeader('Cache-Control', 'no-cache, must-revalidate');
        return await serveStatic(req, res, '/app/index.html');
      }
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      return res.end('not found');
    }
    if (pathname === '/blog') {
      res.setHeader('Cache-Control', 'public, max-age=600');
      return await serveStatic(req, res, '/blog/index.html');
    }

    // ---- API ----
    if (pathname.startsWith('/api/shop/')) {
      return await handleShop(req, res, pathname);
    }
    if (pathname.startsWith('/api/') || pathname === '/healthz') {
      return await handleApi(req, res, pathname);
    }

    // ---- v1.5.0 storefront account area (Persian glass UI) ----
    if (pathname === '/account' || pathname === '/login' || pathname === '/cart' || pathname === '/orders') {
      res.setHeader('Cache-Control', 'no-store');
      return await serveStatic(req, res, '/account.html');
    }
    if (pathname === '/manage' || pathname === '/manage/') {
      res.setHeader('Cache-Control', 'no-store');
      res.setHeader('X-Robots-Tag', 'noindex, nofollow');
      return await serveStatic(req, res, '/manage.html');
    }

    // ---- Telegram bot panel: proxy to the Python service (127.0.0.1:BOT_PORT) ----
    if (pathname === '/bot' || pathname.startsWith('/bot/')) {
      return proxyBot(req, res);
    }

    // ---- dynamic sitemap / rss ----
    if (pathname === '/sitemap.xml') return await sendSitemap(req, res);
    if (pathname === '/rss.xml' || pathname === '/feed.xml') return await sendRss(req, res);

    // ---- tiny admin panel for leads (token protected) ----
    if (pathname === '/admin' || pathname.startsWith('/admin/')) {
      const url = new URL(req.url, 'http://localhost');
      return await handleAdmin(req, res, pathname, url);
    }

    // ---- per-service SEO landing pages: /fa/premium, /en/stars … ----
    const langSlug = pathname.match(/^\/(fa|en|ar|ko|zh)\/([a-z][a-z0-9-]*)$/);
    if (langSlug) {
      if (await serveContentPage(req, res, langSlug[1], langSlug[2])) return;
      if (await serveServicePage(req, res, langSlug[1], langSlug[2])) return;
    }

    // ---- language-prefixed home (client handles translations) ----
    const langMatch = pathname.match(/^\/(fa|en|ar|ko|zh)$/);
    if (langMatch && LANGS.has(langMatch[1])) {
      res.setHeader('Content-Language', langMatch[1]);
      if (await serveIndexWithTitle(req, res)) return;
      res.setHeader('Cache-Control', 'public, max-age=0, must-revalidate');
      return await serveStatic(req, res, '/index.html');
    }

    if (pathname === '/' || pathname === '/index.html') {
      if (await serveIndexWithTitle(req, res)) return;
      return await serveStatic(req, res, '/index.html');
    }

    // ---- static ----
    if (await serveStatic(req, res, pathname)) return;

    // ---- /premium → /fa/premium (canonical service page) ----
    const bare = pathname.match(/^\/([a-z][a-z0-9-]*)$/);
    if (bare && (req.method === 'GET' || req.method === 'HEAD')) {
      if ((await isService(bare[1])) || (await isContentPage(bare[1]))) {
        res.writeHead(301, { Location: `/fa/${bare[1]}`, 'Cache-Control': 'public, max-age=3600' });
        return res.end();
      }
    }

    // ---- 404 ----
    if (req.method === 'GET' || req.method === 'HEAD') {
      // SPA-ish fallback for unknown clean paths → keep 404 status for SEO
      res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(HTML_404);
      return;
    }
    return sendText(res, 405, 'Method Not Allowed');
  } catch (err) {
    log('ERROR', req.method, pathname, err && err.stack ? err.stack : err);
    if (!res.headersSent) sendText(res, 500, 'Internal Server Error');
    else res.end();
  }
});

server.keepAliveTimeout = 65_000;
server.headersTimeout = 70_000;
server.requestTimeout = 30_000;
server.timeout = 120_000;

server.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    log(`✖ Port ${PORT} is already in use. Set PORT=<other> and restart.`);
  } else if (err.code === 'EACCES') {
    log(`✖ No permission to bind port ${PORT}. Use a port > 1024 or run as root.`);
  } else {
    log('✖ Server error:', err.message);
  }
  process.exit(1);
});

function banner(extra = '') {
  const nets = Object.values(os.networkInterfaces()).flat().filter((n) => n && !n.internal);
  log('──────────────────────────────────────────────');
  log(`  DigitalXSh v${VERSION} — server is live`);
  log(`  Listening : http://${HOST}:${PORT}  ${extra}`);
  log(`  Root      : ${PUBLIC_DIR}`);
  log(`  Mode      : ${IS_PROD ? 'production' : 'development'}`);
  if (nets.length) {
    for (const n of nets.slice(0, 6)) log(`  Interface : ${n.address} (${n.family})`);
  }
  log('──────────────────────────────────────────────');
}

// v1.3.1 — bullet-proof binding.
// If the kernel runs a v6-only stack (`net.ipv6.bindv6only=1`, common on some VPS
// images) a plain `::` bind is unreachable over IPv4: nginx gets ECONNREFUSED on
// 127.0.0.1 and Cloudflare answers 521/502. So the primary socket is IPv4
// (0.0.0.0) — exactly what nginx proxies to — and an extra v6-only listener is
// opened on the same port when the kernel supports IPv6.
let bannerShown = false;
function showBannerOnce(extra) {
  if (bannerShown) return;
  bannerShown = true;
  banner(extra);
}

/*  v2.0.0 — وبلاگ، RSS و بازرسی سئو                               */
const BLOG_FILE = path.join(PUBLIC_DIR, 'assets/data/blog.json');
const blogBox = { mtime: 0, posts: [] };

async function blogPosts() {
  const st = await statSafe(BLOG_FILE);
  if (!st) return [];
  if (blogBox.mtime === st.mtimeMs) return blogBox.posts;
  try {
    const raw = await fsp.readFile(BLOG_FILE, 'utf8');
    const data = JSON.parse(raw);
    blogBox.posts = (data.posts || []).slice();
    blogBox.mtime = st.mtimeMs;
  } catch (err) {
    log('blog.json invalid:', err.message);
  }
  return blogBox.posts;
}

async function sendRss(req, res) {
  const base = siteOrigin();
  const posts = await blogPosts();
  const items = posts.map((p) => `    <item>
      <title><![CDATA[${p.title}]]></title>
      <link>${base}/blog/${p.slug}.html</link>
      <guid isPermaLink="true">${base}/blog/${p.slug}.html</guid>
      <pubDate>${new Date(p.date || Date.now()).toUTCString()}</pubDate>
      <description><![CDATA[${p.description || ''}]]></description>
      <category>${p.category || 'راهنما'}</category>
    </item>`).join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>وبلاگ دیجیتال ایکس‌ش</title>
    <link>${base}/blog/</link>
    <description>راهنمای خرید ممبر کانال، بوست، پریمیوم و استارز</description>
    <language>fa-IR</language>
    <atom:link href="${base}/rss.xml" rel="self" type="application/rss+xml"/>
${items}
  </channel>
</rss>
`;
  const buf = Buffer.from(xml);
  res.writeHead(200, {
    'Content-Type': 'application/rss+xml; charset=utf-8',
    'Content-Length': buf.length,
    'Cache-Control': 'public, max-age=1800'
  });
  res.end(req.method === 'HEAD' ? undefined : buf);
}

function attachV6() {
  try {
    const reqHandler = server.listeners('request')[0];
    const v6 = http.createServer(reqHandler);
    v6.on('error', () => {});
    v6.listen({ port: PORT, host: '::', ipv6Only: true }, () => log(`  IPv6      : [::]:${PORT}`));
  } catch {
    /* no IPv6 on this host — IPv4 keeps serving */
  }
}

function listen() {
  if (HOST === '::' || HOST === '0.0.0.0') {
    server.once('error', (err) => {
      if (err && err.code === 'EADDRINUSE') {
        log(`  ✖ port ${PORT} is already in use — stop the old process first`);
        process.exit(1);
      }
      log(`  ! IPv4 bind failed (${err && err.code}) — retrying on ${HOST}`);
      server.listen(PORT, HOST, () => showBannerOnce('(fallback bind)'));
    });
    server.listen(PORT, '0.0.0.0', () => {
      showBannerOnce('(IPv4 0.0.0.0 + IPv6 when available)');
      attachV6();
    });
    return;
  }
  server.listen(PORT, HOST, () => showBannerOnce(`(${HOST})`));
}
listen();

function shutdown(signal) {
  log(`${signal} received — finishing in-flight requests…`);
  server.close(() => {
    log('✔ Closed cleanly. Bye.');
    process.exit(0);
  });
  setTimeout(() => process.exit(0), 8_000).unref();
}
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('unhandledRejection', (e) => log('unhandledRejection', e));
process.on('uncaughtException', (e) => log('uncaughtException', e && e.stack ? e.stack : e));

/* ==================================================================== */
/*  v1.1 — SEO service pages, dynamic sitemap, admin panel              */
/* ==================================================================== */

const CONFIG_FILE = path.join(PUBLIC_DIR, 'assets/js/config.js');
const SEO_FILE = path.join(PUBLIC_DIR, 'assets/data/seo.json');
const INDEX_FILE = path.join(PUBLIC_DIR, 'index.html');

const cacheBox = {
  config: { mtime: 0, data: null },
  seo: { mtime: 0, data: null },
  index: { mtime: 0, html: null }
};

const esc = (value) =>
  String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

async function statSafe(file) {
  try {
    return await fsp.stat(file);
  } catch {
    return null;
  }
}

/** Reads public/assets/js/config.js in a sandbox and returns window.DXS. */
async function siteConfig() {
  const st = await statSafe(CONFIG_FILE);
  if (!st) return { services: [] };
  if (cacheBox.config.data && cacheBox.config.mtime === st.mtimeMs) return cacheBox.config.data;
  try {
    const src = await fsp.readFile(CONFIG_FILE, 'utf8');
    const sandbox = {};
    new Function('window', 'document', src)(sandbox, {});
    cacheBox.config = { mtime: st.mtimeMs, data: sandbox.DXS || { services: [] } };
  } catch (err) {
    log('config.js could not be evaluated:', err.message);
    cacheBox.config = { mtime: st.mtimeMs, data: { services: [] } };
  }
  return cacheBox.config.data;
}

async function seoData() {
  const st = await statSafe(SEO_FILE);
  if (!st) return {};
  if (cacheBox.seo.data && cacheBox.seo.mtime === st.mtimeMs) return cacheBox.seo.data;
  try {
    const raw = await fsp.readFile(SEO_FILE, 'utf8');
    cacheBox.seo = { mtime: st.mtimeMs, data: JSON.parse(raw) };
  } catch (err) {
    log('seo.json invalid:', err.message);
    cacheBox.seo = { mtime: st.mtimeMs, data: {} };
  }
  return cacheBox.seo.data;
}

async function indexHtml() {
  const st = await statSafe(INDEX_FILE);
  if (!st) return '';
  if (cacheBox.index.html && cacheBox.index.mtime === st.mtimeMs) return cacheBox.index.html;
  const html = await fsp.readFile(INDEX_FILE, 'utf8');
  cacheBox.index = { mtime: st.mtimeMs, html };
  return html;
}

/* ------------------------------------------------------------------ */
/*  v2.0.2 — پنجرهٔ عنوان موقت (تأیید مالکیت سایت)                     */
/*  عنوان از `assets/data/title-window.json` خوانده می‌شود؛ پنجره فقط   */
/*  یک‌بار و از اولین درخواست بعد از نصب/آپدیت شروع می‌شود و پس از      */
/*  رسیدن به `until` خودکار به عنوان اصلی برمی‌گردد.                     */
/* ------------------------------------------------------------------ */

const TITLE_WINDOW_CONFIG = path.join(PUBLIC_DIR, 'assets', 'data', 'title-window.json');
const TITLE_WINDOW_STATE = path.join(DATA_DIR, 'title-window.json');
const TITLE_WINDOW_DONE = path.join(DATA_DIR, 'title-window.done');
let titleWindowCache = { mtime: 0, cfg: null };

async function titleWindowConfig() {
  const st = await statSafe(TITLE_WINDOW_CONFIG);
  if (!st) return null;
  if (titleWindowCache.cfg && titleWindowCache.mtime === st.mtimeMs) return titleWindowCache.cfg;
  try {
    const cfg = JSON.parse(await fsp.readFile(TITLE_WINDOW_CONFIG, 'utf8'));
    titleWindowCache = { mtime: st.mtimeMs, cfg };
    return cfg;
  } catch {
    return null;
  }
}

async function readJsonFile(file) {
  try {
    return JSON.parse(await fsp.readFile(file, 'utf8'));
  } catch {
    return null;
  }
}

/** عنوان موقت فعال (یا رشتهٔ خالی) — و شروع یک‌بارهٔ پنجره در اولین درخواست. */
async function titleWindowActive() {
  const cfg = (await titleWindowConfig()) || {};
  const nowSec = Math.floor(Date.now() / 1000);
  let state = await readJsonFile(TITLE_WINDOW_STATE);
  // پنجرهٔ دستی (مثلاً update.sh --title-window) حتی با enabled:false هم معتبر است
  if (state && Number(state.until) > nowSec) return String(state.title || cfg.title || '');
  if (!cfg.title || cfg.enabled === false) return '';
  const seconds = Math.max(30, Math.min(3600, Number(cfg.seconds) || 600));
  const once = String(cfg.start || 'once') !== 'each';
  if (!state && once && !(await statSafe(TITLE_WINDOW_DONE))) {
    state = { title: String(cfg.title), started: nowSec, until: nowSec + seconds };
    try {
      await fsp.mkdir(DATA_DIR, { recursive: true });
      await fsp.writeFile(TITLE_WINDOW_STATE, JSON.stringify(state));
      await fsp.writeFile(TITLE_WINDOW_DONE, new Date().toISOString());
      console.log(`[title] پنجرهٔ ${seconds} ثانیه‌ای آغاز شد → «${state.title}» (تا ${new Date(state.until * 1000).toISOString()})`);
    } catch {
      /* اگر نوشتن ممکن نبود، همین درخواست هم عنوان را نشان می‌دهد */
    }
  }
  if (state && Number(state.until) > nowSec) return String(state.title || cfg.title);
  return '';
}

function applyTitle(html, title) {
  const safe = esc(title);
  return html
    .replace(/<title>[\s\S]*?<\/title>/, `<title>${safe}</title>`)
    .replace(/(<meta property="og:title" content=")[^"]*(")/, `$1${safe}$2`)
    .replace(/(<meta name="twitter:title" content=")[^"]*(")/, `$1${safe}$2`)
    .replace(/(<meta name="application-name" content=")[^"]*(")/, `$1${safe}$2`);
}

/** سرو صفحهٔ خانه با عنوان موقت؛ اگر پنجره فعال نیست `false` برمی‌گرداند. */
async function serveIndexWithTitle(req, res) {
  const title = await titleWindowActive();
  if (!title) return false;
  const html = await indexHtml();
  if (!html) return false;
  sendHtml(res, 200, applyTitle(html, title));
  return true;
}

async function isService(id) {
  const cfg = await siteConfig();
  return (cfg.services || []).some((s) => s.id === id);
}

const siteOrigin = () => (process.env.SITE_ORIGIN || 'https://digitalxsh.com').replace(/\/+$/, '');

async function serveServicePage(req, res, lang, service) {
  const cfg = await siteConfig();
  const svc = (cfg.services || []).find((s) => s.id === service);
  if (!svc) return false;

  const seo = await seoData();
  const langSeo = seo[lang] || seo.fa || {};
  const meta = (langSeo.services || {})[service] || {};
  const base = siteOrigin();
  const url = `${base}/${lang}/${service}`;
  const title = meta.title || (langSeo.site && langSeo.site.title) || 'DigitalXSh';
  const desc = meta.desc || (langSeo.site && langSeo.site.desc) || '';
  const dir = lang === 'en' || lang === 'ko' || lang === 'zh' ? 'ltr' : 'rtl';

  let html = await indexHtml();
  if (!html) return false;

  const alternates = ['fa', 'en', 'ar', 'ko', 'zh']
    .map((l) => `<link rel="alternate" hreflang="${l}" href="${base}/${l}/${service}">`)
    .join('\n');
  const altBlock = `${alternates}\n<link rel="alternate" hreflang="x-default" href="${base}/fa/${service}">`;

  const prices = (svc.plans || []).map((p) => Number(p.toman) || 0).filter((n) => n > 0);
  const low = prices.length ? Math.min.apply(null, prices) : 0;
  const high = prices.length ? Math.max.apply(null, prices) : 0;

  const productLd = {
    '@context': 'https://schema.org',
    '@type': 'Product',
    name: title,
    description: desc,
    brand: { '@type': 'Brand', name: 'DigitalXSh' },
    url,
    offers: low
      ? {
          '@type': 'AggregateOffer',
          priceCurrency: 'IRR', // prices are stored in Toman → ×10 for ISO IRR
          lowPrice: low * 10,
          highPrice: high * 10,
          offerCount: prices.length,
          availability: 'https://schema.org/InStock',
          url
        }
      : {
          '@type': 'Offer',
          availability: 'https://schema.org/InStock',
          url,
          priceCurrency: 'IRR',
          priceSpecification: {
            '@type': 'PriceSpecification',
            priceCurrency: 'IRR',
            description: 'Live price inside the Telegram bot'
          }
        }
  };

  html = html
    .replace(/<html[^>]*>/, `<html lang="${lang}" dir="${dir}" data-theme="dark" data-lang="${lang}">`)
    .replace(/<title>[\s\S]*?<\/title>/, `<title>${esc(title)}</title>`)
    .replace(/(<meta name="description" content=")[^"]*(")/, `$1${esc(desc)}$2`)
    .replace(/(<link rel="canonical" href=")[^"]*(")/, `$1${esc(url)}$2`)
    .replace(/<link rel="alternate" hreflang="fa"[\s\S]*?hreflang="x-default"[^>]*>/, altBlock)
    .replace(/(<meta property="og:title" content=")[^"]*(")/, `$1${esc(title)}$2`)
    .replace(/(<meta property="og:description" content=")[^"]*(")/, `$1${esc(desc)}$2`)
    .replace(/(<meta property="og:url" content=")[^"]*(")/, `$1${esc(url)}$2`)
    .replace(/(<meta name="twitter:title" content=")[^"]*(")/, `$1${esc(title)}$2`)
    .replace(/(<meta name="twitter:description" content=")[^"]*(")/, `$1${esc(desc)}$2`)
    .replace('<body>', `<body data-service-page="${esc(service)}">`)
    .replace(
      '</head>',
      `<script type="application/ld+json">${JSON.stringify(productLd)}</script>\n</head>`
    );

  const body = Buffer.from(html);
  const encoding = pickEncoding(req);
  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'public, max-age=300',
    Vary: 'Accept-Encoding',
    'Content-Language': lang
  };
  let payload = body;
  if (encoding) {
    payload = compress(body, encoding, `svc:${lang}:${service}:${cacheBox.index.mtime}:${encoding}`);
    headers['Content-Encoding'] = encoding;
  }
  headers['Content-Length'] = payload.length;
  res.writeHead(200, headers);
  if (req.method === 'HEAD') return res.end(), true;
  res.end(payload);
  return true;
}

async function sendSitemap(req, res) {
  const cfg = await siteConfig();
  const seo = await seoData();
  const base = siteOrigin();
  const langs = ['fa', 'en', 'ar', 'ko', 'zh'];
  const today = new Date().toISOString().slice(0, 10);
  const urls = [];

  const alternates = (pathFor) =>
    langs.map((l) => `    <xhtml:link rel="alternate" hreflang="${l}" href="${base}/${l}${pathFor}"/>`).join('\n');

  urls.push(
    `  <url>\n    <loc>${base}/fa</loc>\n${alternates('')}\n    <lastmod>${today}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>`
  );
  for (const lang of ['en', 'ar', 'ko', 'zh']) {
    urls.push(
      `  <url>\n    <loc>${base}/${lang}</loc>\n    <lastmod>${today}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.9</priority>\n  </url>`
    );
  }
  // v2.0.0 — اپ اختصاصی و وبلاگ محتوایی
  urls.push(
    `  <url>\n    <loc>${base}/app/</loc>\n` +
    `    <xhtml:link rel="alternate" hreflang="fa" href="${base}/app/"/>\n` +
    `    <xhtml:link rel="alternate" hreflang="en" href="${base}/app/?lang=en"/>\n` +
    `    <xhtml:link rel="alternate" hreflang="ar" href="${base}/app/?lang=ar"/>\n` +
    `    <xhtml:link rel="alternate" hreflang="x-default" href="${base}/app/"/>\n` +
    `    <lastmod>${today}</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>1.0</priority>\n  </url>`
  );
  for (const post of await blogPosts()) {
    urls.push(
      `  <url>\n    <loc>${base}/blog/${post.slug}.html</loc>\n` +
      `    <lastmod>${post.date || today}</lastmod>\n    <changefreq>monthly</changefreq>\n` +
      `    <priority>0.7</priority>\n  </url>`
    );
  }

  const pagesData = await contentPages();
  for (const slug of Object.keys(pagesData.pages || {})) {
    for (const lang of langs) {
      urls.push(
        `  <url>\n    <loc>${base}/${lang}/${slug}</loc>\n${alternates('/' + slug)}\n    <lastmod>${today}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>`
      );
    }
  }
  for (const svc of cfg.services || []) {
    if (!(seo.fa && seo.fa.services && seo.fa.services[svc.id])) continue;
    for (const lang of langs) {
      urls.push(
        `  <url>\n    <loc>${base}/${lang}/${svc.id}</loc>\n${alternates('/' + svc.id)}\n    <lastmod>${today}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.8</priority>\n  </url>`
      );
    }
  }

  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urls.join(
    '\n'
  )}\n</urlset>\n`;

  const buf = Buffer.from(xml);
  res.writeHead(200, {
    'Content-Type': 'application/xml; charset=utf-8',
    'Content-Length': buf.length,
    'Cache-Control': 'public, max-age=1800'
  });
  res.end(req.method === 'HEAD' ? undefined : buf);
}


/* ==================================================================== */
/*  v1.2.0 — content pages (/fa/about, /ko/team, /zh/status …)          */
/* ==================================================================== */

const PAGES_FILE = path.join(PUBLIC_DIR, 'assets/data/pages.json');
const pagesBox = { mtime: 0, data: { pages: {}, founder: {} } };

const UI_TEXT = {
  fa: { home: 'خانه', services: 'خدمات', order: 'سفارش سریع', about: 'درباره ما', team: 'همکاران', contact: 'تماس', faq: 'سوالات', guides: 'آموزش', track: 'پیگیری', status: 'وضعیت', refund: 'ضمانت', terms: 'قوانین', privacy: 'حریم خصوصی', buy: 'خرید از ربات', menu: 'صفحات', all: 'همه خدمات', back: 'بازگشت به سایت', rights: 'تمامی حقوق محفوظ است.' },
  en: { home: 'Home', services: 'Services', order: 'Quick order', about: 'About', team: 'Team', contact: 'Contact', faq: 'FAQ', guides: 'Guides', track: 'Track', status: 'Status', refund: 'Guarantee', terms: 'Terms', privacy: 'Privacy', buy: 'Order via bot', menu: 'Pages', all: 'All services', back: 'Back to site', rights: 'All rights reserved.' },
  ar: { home: 'الرئيسية', services: 'الخدمات', order: 'طلب سريع', about: 'من نحن', team: 'الفريق', contact: 'اتصل بنا', faq: 'الأسئلة', guides: 'الدليل', track: 'التتبع', status: 'الحالة', refund: 'الضمان', terms: 'الشروط', privacy: 'الخصوصية', buy: 'اطلب من البوت', menu: 'الصفحات', all: 'كل الخدمات', back: 'العودة للموقع', rights: 'جميع الحقوق محفوظة.' },
  ko: { home: '홈', services: '서비스', order: '빠른 주문', about: '소개', team: '팀', contact: '문의', faq: 'FAQ', guides: '가이드', track: '조회', status: '상태', refund: '환불', terms: '약관', privacy: '개인정보', buy: '봇에서 주문', menu: '페이지', all: '모든 서비스', back: '사이트로 돌아가기', rights: '모든 권리 보유.' },
  zh: { home: '首页', services: '服务', order: '快速下单', about: '关于', team: '团队', contact: '联系', faq: '常见问题', guides: '指南', track: '查询', status: '状态', refund: '保障', terms: '条款', privacy: '隐私', buy: '在机器人下单', menu: '页面', all: '全部服务', back: '返回网站', rights: '版权所有.' }
};

async function contentPages() {
  const st = await statSafe(PAGES_FILE);
  if (!st) return pagesBox.data;
  if (pagesBox.mtime === st.mtimeMs) return pagesBox.data;
  try {
    const raw = await fsp.readFile(PAGES_FILE, 'utf8');
    pagesBox.data = JSON.parse(raw);
    pagesBox.mtime = st.mtimeMs;
  } catch (err) {
    log('pages.json invalid:', err.message);
  }
  return pagesBox.data;
}

async function isContentPage(slug) {
  const data = await contentPages();
  return Boolean(data.pages && data.pages[slug]);
}

const PAGE_UI_KEY = { 'faq-all': 'faq' };

const PAGE_ICONS = {
  sparkle: 'i-sparkle', users: 'i-users', telegram: 'i-telegram', chat: 'i-chat',
  book: 'i-book', clock: 'i-clock', signal: 'i-bolt', refund: 'i-refund',
  doc: 'i-doc', shield: 'i-shield'
};

function pageShell({ lang, title, desc, slug, body, extraClass }) {
  const base = siteOrigin();
  const url = `${base}/${lang}/${slug}`;
  const dir = lang === 'en' || lang === 'ko' || lang === 'zh' ? 'ltr' : 'rtl';
  const t = UI_TEXT[lang] || UI_TEXT.fa;
  const assets = '?v=1.2.0';
  const alts = LANG_LIST.map((l) => `    <link rel="alternate" hreflang="${l}" href="${base}/${l}/${slug}">`).join('\n');
  const navLinks = ['about', 'team', 'guides', 'faq-all', 'track', 'status', 'refund', 'contact']
    .map((s2) => `<a href="/${lang}/${s2}">${esc(t[PAGE_UI_KEY[s2] || s2] || s2)}</a>`)
    .join('\n        ');

  return `<!doctype html>
<html lang="${lang}" dir="${dir}" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${url}">
    ${alts}
    <link rel="alternate" hreflang="x-default" href="${base}/fa/${slug}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="DigitalXSh">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${url}">
<meta property="og:image" content="${base}/assets/img/og-cover.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${esc(title)}">
<meta name="twitter:description" content="${esc(desc)}">
<meta name="theme-color" content="#05060c">
<link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="stylesheet" href="/assets/css/main.css${assets}">
<link rel="stylesheet" href="/assets/css/pages.css${assets}">
<script type="application/ld+json">${JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: title,
    description: desc,
    url,
    inLanguage: lang,
    isPartOf: { '@type': 'WebSite', name: 'DigitalXSh', url: base },
    publisher: { '@type': 'Organization', name: 'DigitalXSh', url: base }
  })}</script>
</head>
<body class="page-body ${extraClass || ''}" data-page-slug="${slug}" data-lang="${lang}">

<header class="page-head">
  <a class="page-brand" href="/${lang}">
    <span class="page-brand__mark">DX</span>
    <span class="page-brand__text"><b>DigitalXSh</b><small>دیجیتال ایکسش</small></span>
  </a>
  <nav class="page-nav" aria-label="Pages">
        ${navLinks}
  </nav>
  <div class="page-head__actions">
    <div class="page-langs">
      ${LANG_LIST.map((l) => `<a href="/${l}/${slug}" class="page-lang${l === lang ? ' is-active' : ''}">${l.toUpperCase()}</a>`).join('')}
    </div>
    <a class="page-cta" href="https://t.me/digitalxshagent" target="_blank" rel="noopener">${esc(t.buy)}</a>
  </div>
</header>

<main class="page-main">
  <nav class="page-crumbs"><a href="/${lang}">${esc(t.home)}</a> <span>/</span> <span>${esc(title)}</span></nav>
  <section class="page-hero">
    <h1>${esc(title)}</h1>
    <p class="page-lead">${esc(desc)}</p>
  </section>
  <div class="page-content">
${body}
  </div>
  <div class="page-footlinks">
    <a href="/${lang}">${esc(t.back)}</a>
    <a href="/${lang}/#services">${esc(t.all)}</a>
    <a href="https://t.me/digitalxshagent" target="_blank" rel="noopener">@digitalxshagent</a>
  </div>
</main>

<footer class="page-footer">
  <div class="page-footer__seal">
    <a referrerpolicy="origin" target="_blank" rel="noopener" title="نماد اعتماد الکترونیکی اینماد"
       href="https://trustseal.enamad.ir/?id=9598470&Code=kyAM0S7WjPPnQoV4LlNRl0Il4KI7tpcW"><img
       referrerpolicy="origin" src="https://trustseal.enamad.ir/logo.aspx?id=9598470&Code=kyAM0S7WjPPnQoV4LlNRl0Il4KI7tpcW"
       alt="نماد اعتماد الکترونیکی اینماد" code="kyAM0S7WjPPnQoV4LlNRl0Il4KI7tpcW"
       style="width:96px;height:96px;background:#fff;border-radius:14px;padding:6px"></a>
  </div>
  <div class="page-footer__inner">
    <p>© <span id="py">{year}</span> DigitalXSh — ${esc(t.rights)}</p>
    <div class="page-langs">
      ${LANG_LIST.map((l) => `<a href="/${l}/${slug}" class="page-lang${l === lang ? ' is-active' : ''}">${l.toUpperCase()}</a>`).join('')}
    </div>
  </div>
</footer>

<script>
(function () {
  document.getElementById('py').textContent = new Date().getFullYear();

  /* status page: live health */
  var dot = document.getElementById('statusDot');
  if (dot) {
    var setTxt = function (id, v) { var el = document.getElementById(id); if (el) el.textContent = v; };
    var check = function () {
      var t0 = Date.now();
      fetch('/api/health', { cache: 'no-store' })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var ms = Date.now() - t0;
          var up = d.uptime || 0;
          var h = Math.floor(up / 3600), m = Math.floor((up % 3600) / 60);
          dot.className = 'status-dot is-ok';
          setTxt('statusTitle', 'همه سرویس‌ها فعال — All systems operational');
          setTxt('statusSub', 'آخرین بررسی: ' + new Date().toLocaleTimeString());
          setTxt('statusPill', 'OK');
          setTxt('statVersion', 'v' + (d.version || '—'));
          setTxt('statLatency', ms + ' ms');
          setTxt('statUptime', (h > 0 ? h + 'h ' : '') + m + 'm');
        })
        .catch(function () {
          dot.className = 'status-dot is-down';
          setTxt('statusTitle', 'اتصال به سرور برقرار نشد');
          setTxt('statusSub', 'اتصال اینترنت یا سرور را بررسی کنید');
          setTxt('statusPill', 'DOWN');
          setTxt('statVersion', '—');
          setTxt('statLatency', '—');
          setTxt('statUptime', '—');
        });
    };
    check();
    setInterval(check, 30000);
  }

  /* track page: prefill bot message with the order id */
  var input = document.getElementById('trackInput');
  var btn = document.getElementById('trackBtn');
  if (input && btn) {
    var sync = function () {
      var id = (input.value || '').trim();
      btn.href = 'https://t.me/digitalxshagent' + (id ? '?text=' + encodeURIComponent('Order status: ' + id) : '');
    };
    input.addEventListener('input', sync);
    sync();
  }
})();
</script>
</body>
</html>`.replace('{year}', String(new Date().getFullYear()));
}

async function serveContentPage(req, res, lang, slug) {
  const data = await contentPages();
  const page = data.pages && data.pages[slug];
  if (!page) return false;
  if (!LANGS.has(lang)) lang = 'fa';

  const meta = page[lang] || page.en || page.fa || {};
  const fallback = page.en || page.fa || {};
  const title = meta.title || fallback.title || slug;
  const desc = meta.lead || fallback.lead || '';
  const body = meta.html || fallback.html || '';
  const icon = PAGE_ICONS[page.icon] || 'i-sparkle';

  const html = pageShell({ lang, title, desc, slug, body: body.replace('{icon}', icon) });
  const buf = Buffer.from(html);
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Content-Length': buf.length,
    'Cache-Control': 'public, max-age=600',
    'Content-Language': lang
  });
  res.end(req.method === 'HEAD' ? undefined : buf);
  return true;
}

/* ------------------------- admin panel ------------------------- */

const ADMIN_HTML_HEAD = `<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>پنل مدیریت لیدها | DigitalXSh</title>
<style>
  :root{color-scheme:dark;--bg:#05060c;--card:rgba(255,255,255,.045);--line:rgba(255,255,255,.09);--text:#eaf1ff;--muted:#8e9dbb;--brand:#4dc3ff}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font:15px/1.8 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;padding:28px}
  h1{font-size:1.35rem;margin:0 0 4px}
  a{color:var(--brand)}
  .sub{color:var(--muted);font-size:.85rem;margin-bottom:22px}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:22px}
  .card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px}
  .card b{display:block;font-size:1.5rem;background:linear-gradient(120deg,#4dc3ff,#b478ff);-webkit-background-clip:text;background-clip:text;color:transparent}
  .card span{font-size:.75rem;color:var(--muted)}
  table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden;font-size:.8rem}
  th,td{padding:9px 11px;text-align:right;border-bottom:1px solid var(--line);vertical-align:top}
  th{background:rgba(255,255,255,.05);font-size:.72rem;color:var(--muted);white-space:nowrap}
  tr:last-child td{border-bottom:0}
  .ltr{direction:ltr;text-align:left;font-family:ui-monospace,monospace;font-size:.74rem}
  .pill{display:inline-block;padding:2px 9px;border-radius:99px;background:rgba(77,195,255,.14);color:var(--brand);font-size:.7rem}
  .empty{padding:36px;text-align:center;color:var(--muted);background:var(--card);border:1px dashed var(--line);border-radius:16px}
  form{max-width:340px;margin:80px auto;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px}
  input{width:100%;padding:11px 13px;border-radius:11px;border:1px solid var(--line);background:rgba(255,255,255,.06);color:var(--text);margin:10px 0}
  button{width:100%;padding:11px;border:0;border-radius:11px;background:linear-gradient(120deg,#4dc3ff,#5b8bff);color:#04121f;font-weight:800;cursor:pointer}
  .err{color:#ff8f8f;font-size:.8rem}
</style>`;

function adminLoginPage(message) {
  return `${ADMIN_HTML_HEAD}
<body><form method="get" action="/admin">
  <h1>پنل مدیریت</h1>
  <p class="sub">توکن دسترسی را وارد کنید (ADMIN_TOKEN).</p>
  ${message ? `<p class="err">${esc(message)}</p>` : ''}
  <input name="token" type="password" placeholder="admin token" autofocus>
  <button type="submit">ورود</button>
</form></body></html>`;
}

async function readLeads(limit) {
  try {
    const raw = await fsp.readFile(path.join(DATA_DIR, 'leads.jsonl'), 'utf8');
    const lines = raw.split('\n').filter(Boolean);
    const out = [];
    for (let i = lines.length - 1; i >= 0 && out.length < limit; i -= 1) {
      try {
        out.push(JSON.parse(lines[i]));
      } catch { /* skip broken line */ }
    }
    return { total: lines.length, rows: out };
  } catch {
    return { total: 0, rows: [] };
  }
}

/* ==================================================================== */
/*  AbanGateway (abangateway.ir) — auto-verified card-to-card payments.  */
/*  The Python service verifies every invoice with the API key; this     */
/*  route only relays the buyer's return and the signed webhook.        */
/* ==================================================================== */

/* ==================================================================== */
/*  v2.2.0 — ParsPal & Vandar hosted payment return                     */
/*  پارس‌پال/وندار خریدار را با توکن به این آدرس برمی‌گردانند. تأیید     */
/*  نهایی در سرویس پایتون و با API خود درگاه انجام می‌شود.              */
/* ==================================================================== */

async function handleHostedPay(req, res, provider) {
  const url = new URL(req.url, 'http://localhost');
  let body = {};
  let raw = '';
  if (req.method === 'POST') {
    try {
      raw = await readBody(req, 64 * 1024);
      body = raw ? JSON.parse(raw) : {};
    } catch {
      body = raw ? Object.fromEntries(new URLSearchParams(raw)) : {};
    }
  }
  const pick = (key) => String(url.searchParams.get(key) || body[key] || '').slice(0, 160);
  const token = pick('token') || pick('Token') || pick('Authority') || pick('payment_id') ||
    pick('authority') || pick('transId') || pick('cid');
  const orderRef = pick('order_id') || pick('orderId') || pick('factorNumber') || pick('order');
  const state = pick('state') || pick('status') || pick('paymentStatus');

  const out = await shopCall(`/site/${provider}/callback`, {
    token, order_id: orderRef, state, provider,
  });
  const okState = (out.json && (out.json.state || out.json.error)) || 'pending';
  const code = (out.json && out.json.code) || orderRef || '';

  if (req.method === 'POST') {
    return sendJson(res, out.status === 200 ? 200 : out.status, out.json, req);
  }
  const qs = new URLSearchParams({
    state: String(okState).slice(0, 24),
    code: String(code).slice(0, 40),
    provider: String(provider),
  });
  res.writeHead(303, { Location: `/pay/result?${qs.toString()}`, 'Cache-Control': 'no-store' });
  return res.end();
}

async function handleAbanHook(req, res) {
  const url = new URL(req.url, 'http://localhost');
  let body = {};
  let raw = '';
  if (req.method === 'POST') {
    try {
      raw = await readBody(req, 64 * 1024);
      body = raw ? JSON.parse(raw) : {};
    } catch {
      body = {};
    }
  }
  const paymentId = String(url.searchParams.get('invoice_id') || body.invoice_id ||
    url.searchParams.get('payment_id') || body.payment_id || '').slice(0, 80);
  const orderRef = String(url.searchParams.get('order_id') || body.order_id || '').slice(0, 128);
  const status = String(url.searchParams.get('status') || body.status || '').slice(0, 20);
  const event = String(req.headers['x-event'] || body.event || '').slice(0, 40);

  if (!paymentId && !orderRef) {
    if (req.method === 'POST') return sendText(res, 400, 'missing invoice_id');
    return res.writeHead(303, { Location: '/pay/result?state=invalid' }).end();
  }
  if (event && event.startsWith('invoice.') && !event.endsWith('paid')) {
    // invoice.expired / invoice.cancelled — nothing to deliver, just acknowledge
    return sendJson(res, 200, { ok: true, ignored: event }, req);
  }

  const out = await shopCall('/site/aban/callback', {
    payment_id: paymentId,
    order_id: orderRef,
    status,
    raw,
    signature: String(req.headers['x-signature'] || ''),
    event,
    delivery: String(req.headers['x-delivery-id'] || ''),
  });

  // server-to-server webhook: AbanGateway retries until it sees a 2xx
  if (req.method === 'POST') {
    return sendJson(res, out.status === 200 ? 200 : out.status, out.json, req);
  }

  const state = (out.json && (out.json.state || out.json.error)) || 'pending';
  const code = (out.json && out.json.code) || orderRef || '';
  const qs = new URLSearchParams({ state: String(state).slice(0, 24), code: String(code).slice(0, 40) });
  res.writeHead(303, { Location: `/pay/result?${qs.toString()}`, 'Cache-Control': 'no-store' });
  return res.end();
}

/* ==================================================================== */
/*  v1.5.0 — storefront accounts, orders & site admin                    */
/*  The browser only ever talks to this Node server: the bot service    */
/*  (127.0.0.1:BOT_PORT) owns the SQLite data, the secrets stay here.    */
/* ==================================================================== */

const SHOP_COOKIE = 'dxs_sess';
const ADMIN_COOKIE = 'dxs_admin';

function cookieJar(req) {
  const jar = {};
  for (const part of String(req.headers.cookie || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0) jar[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
  }
  return jar;
}

function setCookie(res, name, value, maxAge, secure) {
  const bits = [`${name}=${encodeURIComponent(value)}`, 'Path=/', 'HttpOnly', 'SameSite=Lax', `Max-Age=${maxAge}`];
  if (secure) bits.push('Secure');
  const prev = res.getHeader('Set-Cookie');
  const list = prev ? (Array.isArray(prev) ? prev : [prev]) : [];
  list.push(bits.join('; '));
  res.setHeader('Set-Cookie', list);
}

function shopRaw(apiPath, headers) {
  return new Promise((resolve) => {
    const h = Object.assign({ host: `127.0.0.1:${BOT_PORT}` }, headers || {});
    const upstream = http.request(
      { host: '127.0.0.1', port: BOT_PORT, path: apiPath, method: 'GET', headers: h, timeout: 20000 },
      (up) => {
        const chunks = [];
        up.on('data', (c) => chunks.push(c));
        up.on('end', () => resolve({
          status: up.statusCode || 502,
          type: String(up.headers['content-type'] || 'application/json; charset=utf-8'),
          body: Buffer.concat(chunks).toString('utf8'),
        }));
      }
    );
    upstream.on('timeout', () => upstream.destroy(new Error('shop timeout')));
    upstream.on('error', () => resolve({ status: 503, type: 'application/json', body: '{"ok":false,"error":"shop_offline"}' }));
    upstream.end();
  });
}

function shopCall(apiPath, payload, headers) {
  return new Promise((resolve) => {
    const body = payload == null ? null : Buffer.from(JSON.stringify(payload));
    const h = Object.assign({ host: `127.0.0.1:${BOT_PORT}` }, headers || {});
    if (body) {
      h['content-type'] = 'application/json';
      h['content-length'] = body.length;
    }
    const upstream = http.request(
      { host: '127.0.0.1', port: BOT_PORT, path: apiPath, method: body ? 'POST' : 'GET', headers: h, timeout: 20000 },
      (up) => {
        const chunks = [];
        up.on('data', (c) => chunks.push(c));
        up.on('end', () => {
          const raw = Buffer.concat(chunks).toString('utf8');
          let json = {};
          try { json = JSON.parse(raw); } catch { json = { ok: false, error: 'bad_upstream', detail: raw.slice(0, 120) }; }
          resolve({ status: up.statusCode || 502, json });
        });
      }
    );
    upstream.on('timeout', () => upstream.destroy(new Error('shop timeout')));
    upstream.on('error', () => resolve({ status: 503, json: { ok: false, error: 'shop_offline' } }));
    if (body) upstream.write(body);
    upstream.end();
  });
}

async function handleShop(req, res, pathname) {
  const method = req.method;
  const ip = clientIp(req);
  const secure = String(req.headers['x-forwarded-proto'] || '').split(',')[0].trim() === 'https';
  const jar = cookieJar(req);
  const isPost = method === 'POST';
  const sub = pathname.slice('/api/shop'.length); // /login, /admin/summary …

  if (!rateLimit(`shop:${ip}`, 120, 60_000)) {
    return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
  }

  let data = {};
  if (isPost) {
    try {
      const raw = await readBody(req, 64 * 1024);
      data = raw ? JSON.parse(raw) : {};
    } catch {
      return sendJson(res, 400, { ok: false, error: 'bad_json' }, req);
    }
  }

  // ── public catalog / health ───────────────────────────────────────
  if (sub === '/catalog') {
    const out = await shopCall('/site/catalog');
    res.setHeader('Cache-Control', 'public, max-age=30');
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/health') {
    const out = await shopCall('/site/health');
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/app-config') {
    const out = await shopCall('/site/app/config');
    res.setHeader('Cache-Control', 'public, max-age=30');
    return sendJson(res, out.status, out.json, req);
  }
  // ── v2.2.0: palette / offline catalog for the storefront ──────────
  if (sub === '/palette') {
    const out = await shopCall('/site/palette');
    res.setHeader('Cache-Control', 'public, max-age=60');
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/offline') {
    const out = await shopCall('/site/offline');
    res.setHeader('Cache-Control', 'public, max-age=120');
    return sendJson(res, out.status, out.json, req);
  }

  if (sub === '/product') {
    const id = Number(new URL(req.url, 'http://local').searchParams.get('id') || 0);
    if (!id) return sendJson(res, 400, { ok: false, error: 'bad_id' }, req);
    const out = await shopCall(`/site/product?id=${id}`);
    res.setHeader('Cache-Control', 'public, max-age=20');
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/quote') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    if (!rateLimit(`shop-quote:${ip}`, 90, 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    const items = (Array.isArray(data.items) ? data.items : []).slice(0, 20).map((i) => ({
      id: Number(i.id) || 0,
      qty: Math.max(1, Math.min(500, Number(i.qty) || 1)),
    })).filter((i) => i.id);
    if (!items.length) return sendJson(res, 400, { ok: false, error: 'bad_items' }, req);
    const token = jar[SHOP_COOKIE] || '';
    const out = await shopCall('/site/quote', {
      items,
      method: ['card', 'wallet', 'crypto', 'aban', 'parspal', 'vandar'].includes(data.method) ? data.method : 'card',
      coupon: clean(data.coupon, 24),
      express: Boolean(data.express),
      priority: Boolean(data.priority),
      token,
    });
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/price-alert') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    const token = jar[SHOP_COOKIE] || '';
    if (!token) return sendJson(res, 401, { ok: false, error: 'login_required' }, req);
    const out = await shopCall('/site/price-alert', { token, id: Number(data.id) || 0 });
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/track') {
    const code = new URL(req.url, 'http://local').searchParams.get('code') || '';
    if (!rateLimit(`shop-track:${ip}`, 40, 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    const out = await shopCall(`/site/track?code=${encodeURIComponent(clean(code, 40))}`);
    return sendJson(res, out.status, out.json, req);
  }

  // ── auth ──────────────────────────────────────────────────────────
  if (sub === '/register' || sub === '/login') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    if (!rateLimit(`shop-auth:${ip}`, 12, 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    const out = await shopCall(`/site${sub}`, {
      email: clean(data.email, 120),
      password: String(data.password || '').slice(0, 200),
      name: clean(data.name, 60),
    });
    if (out.status === 200 && out.json.token) {
      setCookie(res, SHOP_COOKIE, out.json.token, 30 * 24 * 3600, secure);
      delete out.json.token;
    }
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/botcode') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    if (!rateLimit(`shop-code:${ip}`, 12, 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    const out = await shopCall('/site/botcode', { code: String(data.code || '').slice(0, 12) });
    if (out.status === 200 && out.json.token) {
      setCookie(res, SHOP_COOKIE, out.json.token, 30 * 24 * 3600, secure);
      delete out.json.token;
    }
    return sendJson(res, out.status, out.json, req);
  }
  if (sub === '/logout') {
    if (jar[SHOP_COOKIE]) await shopCall('/site/logout', { token: jar[SHOP_COOKIE] });
    setCookie(res, SHOP_COOKIE, '', 0, secure);
    return sendJson(res, 200, { ok: true }, req);
  }

  // ── v1.7.0 feature endpoints (survey / gift card / ticket) ──
  if (sub === '/survey') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    const out = await shopCall('/site/survey', {
      order_id: Number(data.order_id) || 0,
      score: Number(data.score) || 5,
      comment: clean(data.comment, 400),
    });
    return sendJson(res, out.status, out.json, req);
  }
  // ── v2.2.0: specialised capabilities (see bot/features30.py) ──────
  const F30_ROUTES = new Set(['/split', '/installment', '/quote-lock', '/quote-check',
    '/timeline', '/reorder', '/refund', '/warranty', '/gift-note', '/macro', '/birthday']);
  if (F30_ROUTES.has(sub)) {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    const token = jar[SHOP_COOKIE] || '';
    const payload = Object.assign({}, data, { token });
    if (sub === '/timeline' || sub === '/reorder' || sub === '/refund' ||
        sub === '/warranty' || sub === '/gift-note') {
      if (!rateLimit(`shop-f30:${ip}`, 60, 60_000)) {
        return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
      }
    }
    const out = await shopCall(`/site${sub}`, payload);
    return sendJson(res, out.status, out.json, req);
  }

  if (sub === '/gift/redeem' || sub === '/ticket') {
    const token = jar[SHOP_COOKIE] || '';
    if (!token) return sendJson(res, 401, { ok: false, error: 'login_required' }, req);
    const payload = Object.assign({ token }, data);
    const out = await shopCall(`/site${sub}`, isPost ? payload : Object.assign(payload, {}));
    return sendJson(res, out.status, out.json, req);
  }

  // ── session-aware user area ───────────────────────────────────────
  if (sub === '/me' || sub === '/orders' || sub === '/checkout') {
    const token = jar[SHOP_COOKIE] || '';
    if (!token) return sendJson(res, 401, { ok: false, error: 'unauthorized' }, req);
    const payload = { token };
    if (sub === '/checkout') {
      if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
      const items = Array.isArray(data.items) ? data.items.slice(0, 20) : [];
      payload.items = items.map((i) => ({
        id: Number(i.id) || 0,
        qty: Math.max(1, Math.min(50, Number(i.qty) || 1)),
      }));
      payload.items = payload.items.map((i, idx) => {
        const src = Array.isArray(data.items) ? data.items[idx] : null;
        const out = { id: i.id, qty: Math.max(1, Math.min(500, Number(i.qty) || 1)) };
        const tgt = clean((src && src.target) || data.target || '', 120);
        if (tgt) out.target = tgt;
        if (src && src.priority) out.priority = 1;
        return out;
      });
      payload.method = ['card', 'wallet', 'crypto', 'aban', 'parspal', 'vandar'].includes(data.method) ? data.method : 'card';
      payload.note = clean(data.note, 200);
      payload.recipient = clean(data.recipient, 60);
      payload.terms = Boolean(data.terms);
      payload.phone = clean(data.phone, 20);
      payload.coupon = clean(data.coupon, 24);
      if (!rateLimit(`shop-checkout:${ip}`, 20, 60_000)) {
        return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
      }
    }
    const out = await shopCall(`/site${sub}`, payload);
    return sendJson(res, out.status, out.json, req);
  }

  // ── site admin panel ──────────────────────────────────────────────
  if (sub === '/admin/login') {
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    if (!rateLimit(`shop-admin-login:${ip}`, 8, 5 * 60_000)) {
      return sendJson(res, 429, { ok: false, error: 'too_many_requests' }, req);
    }
    const out = await shopCall('/site/admin/login', { password: String(data.password || '').slice(0, 200) });
    if (out.status === 200 && out.json.session) {
      setCookie(res, ADMIN_COOKIE, out.json.session, 8 * 3600, secure);
      return sendJson(res, 200, { ok: true }, req);
    }
    return sendJson(res, out.status, { ok: false, error: out.json.error || 'bad_password' }, req);
  }
  if (sub === '/admin/logout') {
    setCookie(res, ADMIN_COOKIE, '', 0, secure);
    return sendJson(res, 200, { ok: true }, req);
  }
  if (sub.startsWith('/admin/')) {
    const session = jar[ADMIN_COOKIE] || '';
    if (!session) return sendJson(res, 401, { ok: false, error: 'unauthorized' }, req);
    const headers = { 'x-dxs-site-admin': session };
    const query = new URL(req.url, 'http://local').searchParams;
    if (sub === '/admin/features100' && !isPost) {
      const group = clean(query.get('group') || '', 40);
      const out = await shopCall(`/site/admin/features100${group ? `?group=${encodeURIComponent(group)}` : ''}`, null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (sub === '/admin/insights' && !isPost) {
      const out = await shopCall('/site/admin/insights', null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (sub === '/admin/audit' && !isPost) {
      const q = new URL(req.url, 'http://local').searchParams.get('q') || '';
      const out = await shopCall(`/site/admin/audit?q=${encodeURIComponent(clean(q, 60))}`, null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (sub === '/admin/flags' && !isPost) {
      const out = await shopCall('/site/admin/flags', null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (sub === '/admin/ops' && !isPost) {
      const action = clean(query.get('action') || '', 20);
      if (action === 'export') {
        const out = await shopRaw('/site/admin/ops?action=export', headers);
        res.writeHead(out.status, {
          'Content-Type': out.type,
          'Content-Disposition': 'attachment; filename="orders.csv"',
          'Cache-Control': 'no-store',
          'X-Robots-Tag': 'noindex, nofollow',
        });
        return res.end(out.body);
      }
      const out = await shopCall(`/site/admin/ops${action ? `?action=${encodeURIComponent(action)}` : ''}`, null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (sub === '/admin/summary' || sub === '/admin/users') {
      const q = new URL(req.url, 'http://local').searchParams.get('q') || '';
      const out = await shopCall(`/site${sub}${sub === '/admin/users' ? `?q=${encodeURIComponent(clean(q, 60))}` : ''}`, null, headers);
      return sendJson(res, out.status, out.json, req);
    }
    if (!isPost) return sendJson(res, 405, { ok: false, error: 'method' }, req);
    const out = await shopCall(`/site${sub}`, data, headers);
    return sendJson(res, out.status, out.json, req);
  }

  return sendJson(res, 404, { ok: false, error: 'not_found' }, req);
}

async function handleAdmin(req, res, pathname, url) {
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  res.setHeader('Cache-Control', 'no-store');
  const expected = String(process.env.ADMIN_TOKEN || '');
  if (!expected) {
    return sendHtml(res, 404, adminLoginPage('پنل مدیریت غیرفعال است — متغیر ADMIN_TOKEN تنظیم نشده.'));
  }
  const given = String(url.searchParams.get('token') || '');
  const same = given.length === expected.length &&
    crypto.timingSafeEqual(Buffer.from(given), Buffer.from(expected));
  if (!same) {
    res.writeHead(401, { 'Content-Type': 'text/html; charset=utf-8' });
    return res.end(adminLoginPage(given ? 'توکن نادرست است.' : ''));
  }

  const { total, rows } = await readLeads(500);

  if (pathname === '/admin/leads.csv') {
    const header = 'ts,lang,service,plan,qty,phone,note,ip,ua,ref\n';
    const csv = rows
      .map((r) => [r.ts, r.lang, r.service, r.plan, r.qty, r.phone, r.note, r.ip, r.ua, r.ref]
        .map((v) => `"${String(v == null ? '' : v).replace(/"/g, '""')}"`)
        .join(','))
      .join('\n');
    const buf = Buffer.from('\ufeff' + header + csv);
    res.writeHead(200, {
      'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': `attachment; filename="digitalxsh-leads-${Date.now()}.csv"`,
      'Content-Length': buf.length
    });
    return res.end(buf);
  }

  const byService = {};
  const byLang = {};
  const today = new Date().toISOString().slice(0, 10);
  let todayCount = 0;
  for (const r of rows) {
    byService[r.service || '—'] = (byService[r.service || '—'] || 0) + 1;
    byLang[r.lang || '—'] = (byLang[r.lang || '—'] || 0) + 1;
    if (String(r.ts || '').slice(0, 10) === today) todayCount += 1;
  }
  const tokens = String(url.searchParams.get('token'));
  const rowsHtml = rows.length
    ? rows.map((r) => `<tr>
        <td class="ltr">${esc(String(r.ts || '').replace('T', ' ').slice(0, 16))}</td>
        <td><span class="pill">${esc(r.lang)}</span></td>
        <td>${esc(r.service)}</td>
        <td>${esc(r.plan)}</td>
        <td>${esc(r.qty)}</td>
        <td>${esc(r.phone || '—')}</td>
        <td>${esc(r.note || '—')}</td>
        <td class="ltr">${esc(r.ip)}</td>
      </tr>`).join('')
    : `<tr><td colspan="8" class="empty">هنوز لیدی ثبت نشده است.</td></tr>`;

  const html = `${ADMIN_HTML_HEAD}
<body>
  <h1>پنل مدیریت لیدها</h1>
  <p class="sub">DigitalXSh · نسخه ${VERSION} · <a href="/admin/leads.csv?token=${encodeURIComponent(tokens)}">دانلود CSV</a> · <a href="/">مشاهده سایت</a> · <a href="/admin?token=">خروج</a></p>
  <div class="cards">
    <div class="card"><b>${total}</b><span>کل لیدها</span></div>
    <div class="card"><b>${todayCount}</b><span>امروز (آخرین ۵۰۰)</span></div>
    <div class="card"><b>${Object.keys(byService).length}</b><span>سرویس درخواستی</span></div>
    <div class="card"><b>${Object.keys(byLang).length}</b><span>زبان کاربران</span></div>
  </div>
  <div class="cards">
    ${Object.keys(byService).map((k) => `<div class="card"><b>${esc(byService[k])}</b><span>${esc(k)}</span></div>`).join('')}
    ${Object.keys(byLang).map((k) => `<div class="card"><b>${esc(byLang[k])}</b><span>lang: ${esc(k)}</span></div>`).join('')}
  </div>
  <table>
    <thead><tr><th>زمان (UTC)</th><th>زبان</th><th>سرویس</th><th>پلن</th><th>تعداد</th><th>تلفن</th><th>توضیح</th><th>IP</th></tr></thead>
    <tbody>${rowsHtml}</tbody>
  </table>
</body></html>`;

  return sendHtml(res, 200, html);
}

function sendHtml(res, status, html) {
  const buf = Buffer.from(html);
  res.writeHead(status, {
    'Content-Type': 'text/html; charset=utf-8',
    'Content-Length': buf.length,
    'Cache-Control': 'no-store'
  });
  res.end(buf);
}

/* ==================================================================== */
/*  v1.3.0 — Telegram bot panel proxy (/bot → python 127.0.0.1:3010)    */
/* ==================================================================== */

function botOfflinePage() {
  return `<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>پنل ربات · DigitalXSh</title>
<style>
 body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;color:#eaf1ff;
  background:radial-gradient(60% 45% at 80% -10%,rgba(91,139,255,.28),transparent 70%),#05060c;
  font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif}
 .card{max-width:540px;padding:32px 28px;border-radius:24px;border:1px solid rgba(255,255,255,.1);
  background:linear-gradient(165deg,rgba(255,255,255,.07),rgba(255,255,255,.02));backdrop-filter:blur(18px)}
 h1{font-size:1.2rem;margin:0 0 10px}
 p{color:#9fb0cc;font-size:.85rem;line-height:2;margin:0 0 10px}
 code{background:rgba(255,255,255,.08);padding:2px 7px;border-radius:7px;font-size:.8rem;direction:ltr;display:inline-block}
 ol{color:#b9c6e0;font-size:.82rem;line-height:2.1;padding-inline-start:18px}
 a.btn{display:inline-block;margin-top:8px;padding:11px 20px;border-radius:13px;font-weight:800;text-decoration:none;
  background:linear-gradient(120deg,#4dd3ff,#5b8bff);color:#04121f}
</style>
<div class="card">
  <h1>🤖 سرویس ربات در حال اجرا نیست</h1>
  <p>پنل وب ربات (پورت <code>${BOT_PORT}</code>) پاسخ نمی‌دهد. یک بار نصب/آپدیت را اجرا کنید:</p>
  <ol>
    <li><code>systemctl status digitalxsh-bot</code></li>
    <li><code>systemctl restart digitalxsh-bot</code></li>
    <li><code>journalctl -u digitalxsh-bot -n 40</code></li>
  </ol>
  <p>اگر سرویس نصب نیست: <code>bash /opt/digitalxsh/install.sh --yes</code></p>
  <a class="btn" href="/">بازگشت به سایت</a>
</div></html>`;
}

function proxyBot(req, res) {
  const headers = Object.assign({}, req.headers, { host: '127.0.0.1:' + BOT_PORT });
  delete headers['accept-encoding'];
  const upstream = http.request(
    { host: '127.0.0.1', port: BOT_PORT, path: req.url, method: req.method, headers, timeout: 30000 },
    (up) => {
      res.writeHead(up.statusCode || 502, up.headers);
      up.pipe(res);
    }
  );
  upstream.on('timeout', () => upstream.destroy(new Error('bot panel timeout')));
  upstream.on('error', () => {
    if (res.headersSent) return res.end();
    const body = Buffer.from(botOfflinePage());
    res.writeHead(502, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Length': body.length, 'Cache-Control': 'no-store' });
    res.end(req.method === 'HEAD' ? undefined : body);
  });
  req.pipe(upstream);
}
