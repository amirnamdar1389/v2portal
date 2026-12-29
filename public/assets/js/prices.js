/* ==========================================================================
   DigitalXSh — live prices (v1.4.0)
   Prices for Gram (TON) and Telegram Stars come from /api/prices, which the
   server fills from public market APIs. Everything degrades gracefully: if the
   feed is down the page keeps its static prices and the ticker stays hidden.
   ========================================================================== */
(function () {
  'use strict';

  var REFRESH_MS = 5 * 60 * 1000;
  var store = { data: null, at: 0, timer: 0 };
  var listeners = [];

  function fmt(n) {
    var num = Number(n) || 0;
    try {
      return num.toLocaleString('fa-IR');
    } catch (e) {
      return String(Math.round(num));
    }
  }

  function ageText(seconds) {
    var s = Number(seconds) || 0;
    if (s < 90) return 'همین حالا';
    if (s < 5400) return Math.round(s / 60) + ' دقیقه پیش';
    return Math.round(s / 3600) + ' ساعت پیش';
  }

  function paint() {
    var d = store.data;
    var strip = document.getElementById('liveRates');
    if (!d || !d.ok) {
      if (strip) strip.hidden = true;
      return;
    }
    document.querySelectorAll('[data-live-price]').forEach(function (el) {
      var kind = el.getAttribute('data-live-price');
      var value = kind === 'ton' ? d.ton_toman : kind === 'star' ? d.stars_toman : d.usd_toman;
      if (value) el.textContent = fmt(value) + ' تومان';
    });
    document.querySelectorAll('[data-live-usd]').forEach(function (el) {
      el.textContent = '$' + (Number(d.ton_usd) || 0).toFixed(2);
    });
    var age = document.querySelector('[data-live-age]');
    if (age) age.textContent = ageText(d.age || 0);
    if (strip) {
      strip.hidden = false;
      strip.classList.toggle('is-stale', Boolean(d.stale));
    }
    document.dispatchEvent(new CustomEvent('dxs:prices', { detail: d }));
  }

  function load(force) {
    var url = '/api/prices' + (force ? '?refresh=1' : '');
    return fetch(url, { cache: 'no-store', headers: { accept: 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && data.ok) {
          store.data = data;
          store.at = Date.now();
          paint();
          return data;
        }
        if (store.data) paint();
        return store.data;
      })
      .catch(function () { return store.data; });
  }

  var api = {
    get data() { return store.data; },
    get tonRate() { return store.data && store.data.ton_toman ? store.data.ton_toman : 0; },
    get starRate() { return store.data && store.data.stars_toman ? store.data.stars_toman : 0; },
    price: function (plan) {
      if (!plan) return 0;
      if (plan.stars && api.starRate) return Math.round(plan.stars * api.starRate);
      if (plan.ton && api.tonRate) return Math.round(plan.ton * api.tonRate);
      return Number(plan.toman) || 0;
    },
    refresh: function () { return load(true); },
    /* inject a snapshot (admin preview / tests) — same shape as /api/prices */
    use: function (data) {
      if (!data || !data.ok) return false;
      store.data = data;
      store.at = Date.now();
      paint();
      return true;
    },
    onChange: function (fn) {
      if (typeof fn !== 'function') return;
      listeners.push(fn);
      document.addEventListener('dxs:prices', fn);
      if (store.data) fn({ detail: store.data });
    }
  };

  window.DXS_PRICES = api;

  function boot() {
    load(false).then(function () {
      clearInterval(store.timer);
      store.timer = setInterval(function () {
        if (document.hidden) return;
        load(false);
      }, REFRESH_MS);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
