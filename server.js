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

const VERSION = '1.0.0';
const STARTED_AT = Date.now();

const PORT = Number(process.env.PORT || 3000);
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

const LANGS = new Set(['fa', 'en', 'ar']);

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

async function handleApi(req, res, pathname) {
  const method = req.method;

  if (pathname === '/api/health' || pathname === '/healthz') {
    const mem = process.memoryUsage();
    return sendJson(res, 200, {
      status: 'ok',
      service: 'digitalxsh',
      version: VERSION,
      uptime: Math.round((Date.now() - STARTED_AT) / 1000),
      now: new Date().toISOString(),
      pid: process.pid,
      node: process.version,
      memoryMb: Math.round(mem.rss / 1048576),
      ipv6: true
    }, req);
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
    // ---- API ----
    if (pathname.startsWith('/api/') || pathname === '/healthz') {
      return await handleApi(req, res, pathname);
    }

    // ---- language-prefixed home (client handles translations) ----
    const langMatch = pathname.match(/^\/(fa|en|ar)$/);
    if (langMatch && LANGS.has(langMatch[1])) {
      res.setHeader('Cache-Control', 'public, max-age=0, must-revalidate');
      res.setHeader('Content-Language', langMatch[1]);
      return await serveStatic(req, res, '/index.html');
    }

    if (pathname === '/') {
      return await serveStatic(req, res, '/index.html');
    }

    // ---- static ----
    if (await serveStatic(req, res, pathname)) return;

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

function listen() {
  // `::` gives us a dual-stack socket (IPv4 + IPv6) on Linux.
  server.listen(PORT, HOST, () => {
    const nets = Object.values(os.networkInterfaces()).flat().filter((n) => n && !n.internal);
    log('──────────────────────────────────────────────');
    log(`  DigitalXSh v${VERSION} — server is live`);
    log(`  Listening : http://${HOST}:${PORT}  (IPv4 + IPv6 dual-stack)`);
    log(`  Root      : ${PUBLIC_DIR}`);
    log(`  Mode      : ${IS_PROD ? 'production' : 'development'}`);
    if (nets.length) {
      for (const n of nets.slice(0, 6)) log(`  Interface : ${n.address} (${n.family})`);
    }
    log('──────────────────────────────────────────────');
  });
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
