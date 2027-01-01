/* ==========================================================================
   DigitalXSh — v2.2.0 front-end extras
   --------------------------------------------------------------------------
   ۱) پالت جست‌وجوی سریع (Ctrl/⌘ + K) با API واقعی `/api/shop/palette`
   ۲) نوار «اخیراً دیده‌شده» بر پایهٔ localStorage
   ۳) کاتالوگ آفلاین `/api/shop/offline` + نشان آفلاین
   ۴) نوار پیشرفت اسکرول، لینک پرش به محتوا، به‌روزرسانی سال فوتر
   هیچ وابستگی بیرونی ندارد و اگر API در دسترس نباشد، بی‌صدا رد می‌شود.
   ========================================================================== */
(function () {
  'use strict';

  var DXS22 = (window.DXS22 = window.DXS22 || {});
  var RECENT_KEY = 'dxs_recent_v22';
  var OFFLINE_KEY = 'dxs_offline_v22';
  var MAX_RECENT = 8;

  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(text) {
    return String(text == null ? '' : text).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fa(n) {
    try { return Number(n || 0).toLocaleString('fa-IR'); } catch (e) { return String(n || 0); }
  }
  function store(key, val) {
    try {
      if (val === undefined) return JSON.parse(localStorage.getItem(key) || '[]');
      localStorage.setItem(key, JSON.stringify(val));
    } catch (e) { /* حالت خصوصی */ }
    return null;
  }

  DXS22.toast = function (text) {
    if (window.DXS && typeof window.DXS.toast === 'function') { window.DXS.toast(text); return; }
    var el = qs('#toast');
    if (!el) return;
    el.textContent = text;
    el.classList.add('show');
    setTimeout(function () { el.classList.remove('show'); }, 3200);
  };

  /* ── دسترس‌پذیری: لینک پرش به محتوا ─────────────────────────────────── */
  function addSkip() {
    if (qs('.skip-link')) return;
    var main = qs('main') || qs('#home');
    if (!main) return;
    if (!main.id) main.id = 'v22-main';
    var link = document.createElement('a');
    link.className = 'skip-link';
    link.href = '#' + main.id;
    link.textContent = 'پرش به محتوا';
    document.body.insertBefore(link, document.body.firstChild);
  }

  /* ── نوار پیشرفت اسکرول ─────────────────────────────────────────────── */
  function scrollProgress() {
    var bar = document.createElement('div');
    bar.className = 'v22-scrollbar';
    document.body.appendChild(bar);
    var tick = function () {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      var ratio = max > 0 ? Math.min(1, h.scrollTop / max) : 0;
      bar.style.transform = 'scaleX(' + ratio + ')';
    };
    window.addEventListener('scroll', tick, { passive: true });
    window.addEventListener('resize', tick);
    tick();
  }

  /* ── پالت جست‌وجو ──────────────────────────────────────────────────── */
  var palette = { items: [], index: 0, loading: false, open: false };

  function buildPalette() {
    if (qs('.v22-palette')) return;
    var wrap = document.createElement('div');
    wrap.className = 'v22-palette';
    wrap.innerHTML =
      '<div class="v22-palette__box" role="dialog" aria-modal="true" aria-label="جست‌وجوی سریع">' +
      '  <input class="v22-palette__input" type="search" placeholder="جست‌وجوی محصول، صفحه یا دستور…" aria-label="جست‌وجو">' +
      '  <ul class="v22-palette__list" role="listbox"></ul>' +
      '  <div class="v22-palette__hint"><span><kbd>↑</kbd> <kbd>↓</kbd> حرکت</span>' +
      '  <span><kbd>Enter</kbd> باز کردن</span><span><kbd>Esc</kbd> بستن</span></div>' +
      '</div>';
    document.body.appendChild(wrap);

    var input = qs('.v22-palette__input', wrap);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    input.addEventListener('input', function () { render(input.value); });
    input.addEventListener('keydown', function (ev) {
      if (ev.key === 'ArrowDown') { ev.preventDefault(); move(1); }
      else if (ev.key === 'ArrowUp') { ev.preventDefault(); move(-1); }
      else if (ev.key === 'Enter') { ev.preventDefault(); go(palette.index); }
      else if (ev.key === 'Escape') { close(); }
    });
  }

  function loadItems() {
    if (palette.items.length || palette.loading) return Promise.resolve();
    palette.loading = true;
    return fetch('/api/shop/palette', { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        palette.items = (data && data.items) || [];
      })
      .catch(function () { palette.items = []; })
      .then(function () {
        palette.loading = false;
        if (!palette.items.length) palette.items = fallbackItems();
      });
  }

  function fallbackItems() {
    var cfg = window.DXS || {};
    var items = [];
    (cfg.services || []).forEach(function (svc) {
      items.push({ type: 'product', title: 'سرویس ' + svc.id, sub: '', url: '#services' });
    });
    items.push({ type: 'page', title: 'پیگیری سفارش', sub: '/fa/track', url: '/fa/track' });
    items.push({ type: 'page', title: 'حساب کاربری', sub: '/account', url: '/account' });
    items.push({ type: 'page', title: 'وبلاگ', sub: '/blog', url: '/blog' });
    return items;
  }

  function render(term) {
    var list = qs('.v22-palette__list');
    if (!list) return;
    var needle = String(term || '').trim().toLowerCase();
    var items = palette.items.filter(function (item) {
      if (!needle) return true;
      return (item.title + ' ' + (item.sub || '')).toLowerCase().indexOf(needle) !== -1;
    }).slice(0, 40);
    palette.index = 0;
    if (!items.length) {
      list.innerHTML = '<li class="v22-palette__empty">چیزی پیدا نشد — در ربات جست‌وجو کنید.</li>';
      return;
    }
    list.innerHTML = items.map(function (item, i) {
      var badge = item.type === 'product' ? '🛍' : item.type === 'action' ? '⚡️' : '📄';
      return '<li class="v22-palette__item" role="option" data-i="' + i + '" aria-selected="' +
        (i === 0) + '"><span>' + badge + '</span><span>' + esc(item.title) +
        '</span><small>' + esc(item.sub || '') + '</small></li>';
    }).join('');
    palette.items = items;
    qsa('.v22-palette__item', list).forEach(function (el) {
      el.addEventListener('click', function () { go(Number(el.dataset.i)); });
      el.addEventListener('mouseenter', function () { select(Number(el.dataset.i)); });
    });
  }

  function select(i) {
    palette.index = i;
    qsa('.v22-palette__item').forEach(function (el, idx) {
      el.setAttribute('aria-selected', idx === i ? 'true' : 'false');
    });
  }

  function move(delta) {
    var items = qsa('.v22-palette__item');
    if (!items.length) return;
    var next = (palette.index + delta + items.length) % items.length;
    select(next);
    items[next].scrollIntoView({ block: 'nearest' });
  }

  function go(i) {
    var item = palette.items[i];
    if (!item) return;
    close();
    if (item.url) { window.location.href = item.url; }
  }

  function open() {
    buildPalette();
    var wrap = qs('.v22-palette');
    wrap.classList.add('is-open');
    palette.open = true;
    document.body.style.overflow = 'hidden';
    loadItems().then(function () {
      render(qs('.v22-palette__input').value);
      qs('.v22-palette__input').focus();
    });
  }

  function close() {
    var wrap = qs('.v22-palette');
    if (!wrap) return;
    wrap.classList.remove('is-open');
    palette.open = false;
    document.body.style.overflow = '';
  }

  function bindPalette() {
    document.addEventListener('keydown', function (ev) {
      var key = ev.key.toLowerCase();
      if ((ev.ctrlKey || ev.metaKey) && key === 'k') {
        ev.preventDefault();
        palette.open ? close() : open();
      } else if (key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) {
        ev.preventDefault();
        open();
      } else if (ev.key === 'Escape' && palette.open) {
        close();
      }
    });
  }

  function addSearchButton() {
    var host = qs('.header__actions') || qs('.nav') || qs('.header .container');
    if (!host || qs('.v22-search-btn')) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'v22-search-btn';
    btn.setAttribute('aria-label', 'جست‌وجوی سریع (Ctrl+K)');
    btn.innerHTML = '<span>🔍 جست‌وجو</span><kbd>Ctrl K</kbd>';
    btn.addEventListener('click', open);
    host.appendChild(btn);
  }

  /* ── اخیراً دیده‌شده ─────────────────────────────────────────────────── */
  function trackRecent() {
    qsa('[data-svc]').forEach(function (card) {
      card.addEventListener('click', function () {
        var id = card.getAttribute('data-svc');
        if (!id) return;
        var list = store(RECENT_KEY) || [];
        list = list.filter(function (x) { return x.id !== id; });
        list.unshift({ id: id, title: (qs('.svc-card__title', card) || {}).textContent || id });
        store(RECENT_KEY, list.slice(0, MAX_RECENT));
        renderRecent();
      });
    });
  }

  function renderRecent() {
    var host = qs('#v22Recent') || qs('#servicesGrid');
    if (!host) return;
    var list = store(RECENT_KEY) || [];
    var box = qs('#v22Recent');
    if (!box) {
      box = document.createElement('div');
      box.id = 'v22Recent';
      box.className = 'v22-recent container';
      box.hidden = true;
      box.innerHTML = '<div class="v22-recent__title">🕘 اخیراً دیده‌شده</div>' +
        '<div class="v22-recent__list"></div>';
      host.parentNode.insertBefore(box, host);
    }
    if (!list.length) { box.hidden = true; return; }
    box.hidden = false;
    qs('.v22-recent__list', box).innerHTML = list.map(function (item) {
      return '<button type="button" class="v22-recent__chip" data-recent="' + esc(item.id) + '">' +
        esc(item.title) + '</button>';
    }).join('');
    qsa('[data-recent]', box).forEach(function (chip) {
      chip.addEventListener('click', function () {
        var target = qs('[data-svc="' + chip.dataset.recent + '"]');
        if (target) {
          target.scrollIntoView({ behavior: 'smooth', block: 'center' });
          target.classList.add('is-highlight');
          setTimeout(function () { target.classList.remove('is-highlight'); }, 1600);
        }
      });
    });
  }

  /* ── کاتالوگ آفلاین ────────────────────────────────────────────────── */
  function offlineCatalog() {
    fetch('/api/shop/offline', { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data && data.ok && Array.isArray(data.products)) {
          store(OFFLINE_KEY, { at: data.at, products: data.products, checksum: data.checksum });
        }
      })
      .catch(function () { /* آفلاین */ });

    var badge = null;
    function paint() {
      if (!badge) {
        badge = document.createElement('div');
        badge.className = 'v22-offline-badge';
        badge.textContent = '📴 حالت آفلاین — قیمت‌ها از حافظهٔ دستگاه نمایش داده می‌شوند';
        document.body.appendChild(badge);
      }
      badge.hidden = navigator.onLine;
      if (!navigator.onLine) {
        var cached = store(OFFLINE_KEY) || {};
        if (cached.products && window.DXS22.onOfflineCatalog) {
          window.DXS22.onOfflineCatalog(cached.products);
        }
      }
    }
    window.addEventListener('online', paint);
    window.addEventListener('offline', paint);
    paint();
  }

  /* ── شروع ───────────────────────────────────────────────────────────── */
  function boot() {
    addSkip();
    scrollProgress();
    buildPalette();
    bindPalette();
    addSearchButton();
    trackRecent();
    renderRecent();
    offlineCatalog();
    var year = qs('#year');
    if (year) year.textContent = String(new Date().getFullYear());
    document.documentElement.classList.add('v22-ready');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }

  DXS22.openPalette = open;
  DXS22.closePalette = close;
  DXS22.recent = function () { return store(RECENT_KEY) || []; };
  DXS22.cachedCatalog = function () { return (store(OFFLINE_KEY) || {}).products || []; };
})();
