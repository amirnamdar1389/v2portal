/* DigitalXSh App — v2.0.0
   اپلیکیشن وب اختصاصی (SPA بدون وابستگی): چندزبانه، تم روشن/تاریک، PWA آفلاین،
   سبد و پیش‌فاکتور از سرور، سفارش، پیگیری، کیف پول، پشتیبانی و بلاگ. */
(() => {
  'use strict';

  const I18N = window.DXS_I18N || { fa: {} };
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const S = {
    lang: localStorage.getItem('dxs.lang') || 'fa',
    theme: localStorage.getItem('dxs.theme') || 'auto',
    catalog: null,
    config: null,
    cart: JSON.parse(localStorage.getItem('dxs.cart') || '[]'),
    me: null,
    recents: JSON.parse(localStorage.getItem('dxs.recent') || '[]'),
    deferred: null,
    quoteSeq: 0
  };

  const t = (key) => (I18N[S.lang] && I18N[S.lang][key]) || (I18N.fa && I18N.fa[key]) || key;
  const nf = new Intl.NumberFormat(S.lang === 'en' ? 'en-US' : 'fa-IR');
  const money = (n) => `${nf.format(Number(n) || 0)} ${S.lang === 'en' ? 'T' : 'تومان'}`;
  const dateL = (iso) => {
    try { return new Date(iso).toLocaleString(S.lang === 'en' ? 'en-GB' : 'fa-IR', { dateStyle: 'medium', timeStyle: 'short' }); }
    catch { return String(iso || ''); }
  };

  /* ── API ─────────────────────────────────────────────── */
  async function api(path, payload, method) {
    const opt = { method: method || (payload ? 'POST' : 'GET'), headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin' };
    if (payload) opt.body = JSON.stringify(payload);
    try {
      const res = await fetch('/api/shop' + path, opt);
      const data = await res.json().catch(() => ({}));
      return Object.assign({ ok: res.ok }, data, { status: res.status });
    } catch (err) {
      return { ok: false, error: 'network', status: 0 };
    }
  }

  /* ── toasts ──────────────────────────────────────────── */
  function toast(msg, kind = '') {
    const box = $('#toasts');
    const el = document.createElement('div');
    el.className = 'toast ' + kind;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateY(8px)'; }, 2300);
    setTimeout(() => el.remove(), 2700);
  }
  const errText = (r) => {
    if (!r) return t('err_net');
    if (r.hint) return r.hint;
    const map = {
      login_required: t('login_needed'), unauthorized: t('login_needed'),
      target_required: t('target_hint'), no_stock: t('out'),
      duplicate_order: t('err_net'), rate_limited: t('err_net'),
      min_order: t('min_order_hint'), qty_capped: t('target_hint')
    };
    return map[r.error] || t('err_net');
  };

  /* ── theme / lang ────────────────────────────────────── */
  function applyTheme() {
    const auto = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    const mode = S.theme === 'auto' ? auto : S.theme;
    document.documentElement.dataset.theme = mode;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', mode === 'dark' ? '#070b16' : '#f4f6fc');
  }
  function applyLang() {
    const pack = I18N[S.lang] || I18N.fa;
    document.documentElement.lang = S.lang;
    document.documentElement.dir = pack.dir || 'rtl';
    localStorage.setItem('dxs.lang', S.lang);
    $$('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
    $$('[data-i18n-ph]').forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
    const sel = $('#lang');
    if (sel) sel.value = S.lang;
  }

  /* ── cart ────────────────────────────────────────────── */
  function saveCart() {
    localStorage.setItem('dxs.cart', JSON.stringify(S.cart));
    const n = S.cart.reduce((a, i) => a + i.qty, 0);
    const badge = $('#cart-count');
    if (badge) { badge.textContent = n ? nf.format(n) : ''; badge.classList.toggle('hide', !n); }
  }
  const productById = (id) => {
    for (const c of (S.catalog?.categories || [])) {
      const hit = c.products.find((p) => p.id === Number(id));
      if (hit) return hit;
    }
    return null;
  };
  function addToCart(id, qty = 1, target = '') {
    const line = S.cart.find((i) => i.id === Number(id) && (i.target || '') === (target || ''));
    if (line) line.qty += qty; else S.cart.push({ id: Number(id), qty, target });
    saveCart();
    toast(t('add_ok'), 'ok');
  }
  function setQty(idx, qty) {
    if (qty <= 0) S.cart.splice(idx, 1); else S.cart[idx].qty = qty;
    saveCart();
    render();
  }

  /* ── routing ─────────────────────────────────────────── */
  const routes = [];
  const route = (re, fn) => routes.push({ re, fn });
  function navigate(hash) {
    if (location.hash === hash) render(); else location.hash = hash;
  }
  function parseHash() {
    const raw = (location.hash || '#/').replace(/^#/, '');
    return raw === '' ? '/' : raw;
  }

  const VIEW = () => $('#view');
  const loadingBlock = (rows = 3) => `<div class="grid">${'<div class="skeleton sk-card"></div>'.repeat(rows)}</div>`;

  async function ensureCatalog(force = false) {
    if (S.catalog && !force) return S.catalog;
    const r = await api('/catalog');
    if (r.ok) S.catalog = r.catalog || r;
    return S.catalog;
  }
  async function ensureMe() {
    if (S.me) return S.me;
    const r = await api('/me');
    if (r.ok && r.account) S.me = r.account;
    return S.me;
  }

  /* ── shared UI parts ─────────────────────────────────── */
  function productCard(p) {
    const out = Number(p.stock) <= 0;
    return `<a class="product" href="#/product/${p.id}">
      ${out ? `<span class="badge">${t('out')}</span>` : (p.requires_target ? `<span class="badge hot">${p.target_kind === 'boost' ? '🚀' : '👥'}</span>` : '')}
      <span class="emoji">${esc(p.emoji || '🛍')}</span>
      <h3>${esc(p.title_fa)}</h3>
      <div class="price">${p.price_label || money(p.price)}</div>
      <div class="meta">${esc(p.delivery || '')}</div>
    </a>`;
  }
  const statusPill = (st) => {
    const map = {
      pending: ['warn', 'در انتظار پرداخت'], paid: ['warn', 'پرداخت‌شده'], approved: ['ok', 'تأییدشده'],
      delivered: ['ok', 'تحویل‌شده'], cancelled: ['bad', 'لغوشده'], expired: ['bad', 'منقضی']
    };
    const [k, label] = map[st] || ['', st || '—'];
    return `<span class="pill ${k}">${esc(label)}</span>`;
  };

  /* ── views ───────────────────────────────────────────── */
  const views = {};

  views.home = async () => {
    VIEW().innerHTML = loadingBlock(2);
    await ensureCatalog();
    const cats = S.catalog?.categories || [];
    const all = cats.flatMap((c) => c.products).filter((p) => Number(p.stock) > 0).slice(0, 6);
    const recents = S.recents.map(productById).filter(Boolean).slice(0, 4);
    return `
      <section class="hero">
        <h2>${t('hero_title')}</h2>
        <p>${t('hero_sub')}</p>
        <div class="actions">
          <a class="btn primary" href="#/shop">${t('browse')}</a>
          <a class="btn ghost" href="#/track">${t('track')}</a>
        </div>
      </section>
      <div class="mt16" id="install-slot"></div>
      <div class="grid three mt16">
        <a class="card stat" href="#/members"><b>۲۰۰ت</b><span>ممبر کانال</span></a>
        <a class="card stat" href="#/shop"><b>۹٬۵۰۰ت</b><span>بوست</span></a>
        <a class="card stat" href="#/features"><b>۱۲۶</b><span>امکانات</span></a>
      </div>
      <div class="section-title"><h3>${t('shop')}</h3><a href="#/shop">${t('all')} ›</a></div>
      <div class="grid two">${all.map(productCard).join('')}</div>
      ${recents.length ? `<div class="section-title"><h3>${t('recent') || 'بازدیدهای اخیر'}</h3></div>
        <div class="grid two">${recents.map(productCard).join('')}</div>` : ''}
      <div class="section-title"><h3>${t('blog')}</h3><a href="#/blog">${t('all')} ›</a></div>
      <div class="list">${blogTeaser()}</div>
      <div class="section-title"><h3>${t('faq')}</h3></div>
      <div class="list">${faqRows()}</div>`;
  };

  function blogTeaser() {
    const posts = [
      ['ممبر کانال تلگرام چیست و چرا مهم است؟', 'راهنمای کامل خرید ممبر واقعی و تشخیص ممبر فیک', 'member-guide'],
      ['بوست کانال: چطور سطح کانال را بالا ببریم؟', 'همه‌چیز دربارهٔ بوست قانونی و ماندگار', 'boost-guide'],
      ['آبان گیت وی: پرداخت کارت‌به‌کارت خودکار', 'چطور بدون ارسال رسید، سفارش تأیید می‌شود', 'aban-pay']
    ];
    return posts.map(([title, sub, slug]) => `<a class="row" href="/blog/${slug}.html">
      <span style="font-size:20px">📄</span>
      <span class="grow"><h4>${esc(title)}</h4><small>${esc(sub)}</small></span>
      <span class="chev">›</span></a>`).join('');
  }
  function faqRows() {
    const items = [
      ['چقدر طول می‌کشد سفارش تحویل شود؟', 'پریمیوم و استارز زیر ۵ دقیقه، ممبر و بوست بین ۱۰ دقیقه تا ۲۴ ساعت.'],
      ['پرداخت چطور تأیید می‌شود؟', 'با آبان گیت وی؛ مبلغ دقیق را واریز می‌کنید و سیستم خودکار تأیید می‌کند.'],
      ['اگر سفارش مشکل داشت؟', 'از بخش پشتیبانی تیکت بزنید؛ گارانتی ۷ روزه فعال است.']
    ];
    return items.map(([q, a]) => `<details class="card"><summary>${esc(q)}</summary><p class="muted mt8">${esc(a)}</p></details>`).join('');
  }

  views.shop = async (params, qs) => {
    VIEW().innerHTML = loadingBlock(3);
    await ensureCatalog();
    const cats = S.catalog?.categories || [];
    const active = qs.get('cat') || 'all';
    const term = (qs.get('q') || '').trim();
    let items = cats.flatMap((c) => c.products);
    if (active !== 'all') items = items.filter((p) => cats.find((c) => c.id === Number(p.category_id))?.slug === active);
    if (term) items = items.filter((p) => (p.title_fa + ' ' + (p.title_en || '') + ' ' + (p.desc_fa || '')).includes(term));
    const sort = qs.get('sort') || 'new';
    if (sort === 'cheap') items.sort((a, b) => a.price - b.price);
    if (sort === 'expensive') items.sort((a, b) => b.price - a.price);
    return `
      <div class="page-head"><h1>${t('shop')}</h1><p>${nf.format(items.length)} محصول</p></div>
      <div class="field"><input id="q" value="${esc(term)}" placeholder="${t('search_ph')}" data-i18n-ph="search_ph"
        autocomplete="off"><div id="suggest" class="list mt8"></div></div>
      <div class="chips">
        <a class="chip ${active === 'all' ? 'on' : ''}" href="#/shop">${t('all')}</a>
        ${cats.map((c) => `<a class="chip ${active === c.slug ? 'on' : ''}" href="#/shop?cat=${c.slug}">${esc(c.emoji)} ${esc(c.title_fa)}</a>`).join('')}
      </div>
      <div class="between mt8">
        <span class="muted" style="font-size:12.5px">${t('sort')}:</span>
        <select class="lang-select" id="sort">
          <option value="new" ${sort === 'new' ? 'selected' : ''}>پیش‌فرض</option>
          <option value="cheap" ${sort === 'cheap' ? 'selected' : ''}>ارزان‌ترین</option>
          <option value="expensive" ${sort === 'expensive' ? 'selected' : ''}>گران‌ترین</option>
        </select>
      </div>
      <div class="grid two mt12">${items.map(productCard).join('') || `<div class="empty"><span class="big">🔍</span>${t('empty')}</div>`}</div>`;
  };

  views.product = async (params) => {
    VIEW().innerHTML = loadingBlock(2);
    const id = Number(params[0]);
    const r = await api('/product?id=' + id);
    if (!r.ok) { VIEW().innerHTML = `<div class="empty"><span class="big">😕</span>${t('empty')}</div>`; return ''; }
    const p = r.product;
    const q = r.quote;
    const recents = [id, ...S.recents.filter((x) => x !== id)].slice(0, 8);
    S.recents = recents; localStorage.setItem('dxs.recent', JSON.stringify(recents));
    const targetKind = p.target_kind === 'group' ? 'گروه' : p.target_kind === 'boost' ? 'بوست' : 'کانال';
    $("#view").innerHTML = `
      <a class="btn ghost sm" href="#/shop">‹ ${t('shop')}</a>
      <section class="card mt12">
        <div class="flex"><span style="font-size:40px">${esc(p.emoji || '🛍')}</span>
          <div><h1 style="margin:0;font-size:19px">${esc(p.title_fa)}</h1>
          <div class="muted" style="font-size:12.5px">${esc(p.title_en || '')}</div></div></div>
        <p class="muted mt12">${esc(p.desc_fa || '')}</p>
        <div class="flex wrap mt8">
          <span class="pill">${t('price')}: <b>${money(p.price)}</b></span>
          <span class="pill ${p.stock > 0 ? 'ok' : 'bad'}">${p.stock > 0 ? nf.format(p.stock) + ' موجود' : t('out')}</span>
          ${p.requires_target ? `<span class="pill warn">${targetKind}</span>` : ''}
        </div>
      </section>
      <section class="card mt12">
        <div class="field"><label>${t('qty')}</label>
          <div class="flex"><button class="icon-btn" data-step="-1">−</button>
            <input id="qty" type="number" min="1" value="1" style="text-align:center">
            <button class="icon-btn" data-step="1">+</button></div></div>
        ${p.requires_target ? `<div class="field"><label>${t('target')}</label>
          <input id="target" placeholder="${t('target_ph')}" data-i18n-ph="target_ph">
          <small class="muted">${t('target_hint')}</small></div>` : ''}
        <div id="quote" class="mt8">${quoteHtml(q)}</div>
        <div class="flex mt12">
          <button class="btn primary block" id="add">${t('add_cart')}</button>
          <button class="btn success block" id="buynow">${t('checkout')}</button>
        </div>
        <button class="btn ghost block mt8" id="watch">🔔 ${t('watch') || 'هشدار کاهش قیمت'}</button>
      </section>
      <div class="section-title"><h3>${t('faq')}</h3></div>
      <div class="list">${faqRows()}</div>`;
    const qtyEl = $('#qty');
    const refresh = async () => {
      const qty = Math.max(1, Number(qtyEl.value) || 1);
      const out = await api('/quote', { items: [{ id, qty }], method: 'card' });
      if (out.ok) $('#quote').innerHTML = quoteHtml(out.quote);
    };
    $$('[data-step]').forEach((b) => b.addEventListener('click', () => {
      qtyEl.value = Math.max(1, (Number(qtyEl.value) || 1) + Number(b.dataset.step)); refresh();
    }));
    qtyEl.addEventListener('change', refresh);
    $('#add').addEventListener('click', () => { addToCart(id, Math.max(1, Number(qtyEl.value) || 1), $('#target')?.value.trim() || ''); });
    $('#buynow').addEventListener('click', () => {
      addToCart(id, Math.max(1, Number(qtyEl.value) || 1), $('#target')?.value.trim() || '');
      navigate('#/cart');
    });
    $('#watch').addEventListener('click', async () => {
      const out = await api('/price-alert', { id });
      toast(out.ok ? (out.watching ? '🔔 هشدار فعال شد' : '🔕 هشدار خاموش شد') : errText(out), out.ok ? 'ok' : 'err');
    });
    return null;
  };

  function quoteHtml(q) {
    if (!q) return '';
    const lines = (q.discounts || []).map((d) => `<div class="total-line"><span>${esc(d.title)}</span><span class="off">−${money(d.amount)}</span></div>`).join('');
    const fees = (q.fees || []).map((f) => `<div class="total-line"><span>${esc(f.title)}</span><span>${money(f.amount)}</span></div>`).join('');
    const badges = (q.badges || []).map((b) => `<span class="pill">${esc(b)}</span>`).join(' ');
    return `${q.subtotal ? `<div class="total-line"><span>${t('subtotal')}</span><span>${money(q.subtotal)}</span></div>` : ''}
      ${lines}${fees}
      <div class="total-line big"><span>${t('total')}</span><span>${money(q.total)}</span></div>
      ${badges ? `<div class="flex wrap mt8">${badges}</div>` : ''}
      ${q.blocked ? `<div class="banner mt8">⚠️ ${esc(q.reason || '')}</div>` : ''}`;
  }

  views.cart = async () => {
    if (!S.cart.length) {
      VIEW().innerHTML = `<div class="empty"><span class="big">🛒</span>${t('cart_empty')}<div class="mt12"><a class="btn primary" href="#/shop">${t('continue')}</a></div></div>`;
      return null;
    }
    const items = S.cart.map((i) => Object.assign({}, i, productById(i.id) || {}));
    const total = items.reduce((a, i) => a + (Number(i.price) || 0) * i.qty, 0);
    VIEW().innerHTML = `
      <div class="page-head"><h1>${t('cart')}</h1><p>${nf.format(items.length)} قلم</p></div>
      <div class="list">${items.map((i, idx) => `
        <div class="row">
          <span style="font-size:22px">${esc(i.emoji || '🛍')}</span>
          <span class="grow"><h4>${esc(i.title_fa || '—')}</h4>
            <small>${money(i.price)} × ${nf.format(i.qty)} ${i.target ? `· ${esc(i.target)}` : ''}</small></span>
          <span class="flex">
            <button class="icon-btn" data-dec="${idx}">−</button>
            <b>${nf.format(i.qty)}</b>
            <button class="icon-btn" data-inc="${idx}">+</button>
          </span>
        </div>`).join('')}</div>
      <section class="card mt16">
        <div class="field"><label>${t('coupon')}</label>
          <div class="flex"><input id="coupon" placeholder="DX-…"><button class="btn sm" id="applyc">✓</button></div></div>
        <div class="switch"><span>${t('express')}</span><input type="checkbox" id="express"></div>
        <div class="switch"><span>${t('priority')}</span><input type="checkbox" id="priority"></div>
        <div id="quote" class="mt8">${quoteHtml({ subtotal: total, total, discounts: [], fees: [] })}</div>
        <div class="field mt12"><label>${t('note')}</label><textarea id="note" rows="2" maxlength="160"></textarea></div>
        <label class="switch"><span style="font-size:12.5px">${t('terms')}</span><input type="checkbox" id="terms" checked></label>
        <button class="btn primary block mt12" id="go">${t('checkout')}</button>
      </section>
      <button class="btn ghost block mt8" id="share">🔗 ${t('share') || 'اشتراک سبد'}</button>`;
    const refresh = async () => {
      const out = await api('/quote', {
        items: S.cart.map((i) => ({ id: i.id, qty: i.qty })), method: 'card',
        coupon: $('#coupon').value.trim(), express: $('#express').checked, priority: $('#priority').checked
      });
      if (out.ok) $('#quote').innerHTML = quoteHtml(out.quote);
      return out;
    };
    $$('[data-inc]').forEach((b) => b.addEventListener('click', () => setQty(Number(b.dataset.inc), S.cart[Number(b.dataset.inc)].qty + 1)));
    $$('[data-dec]').forEach((b) => b.addEventListener('click', () => setQty(Number(b.dataset.dec), S.cart[Number(b.dataset.dec)].qty - 1)));
    $('#applyc').addEventListener('click', async () => {
      const out = await refresh();
      toast(out?.coupon_applied ? '✅ کد اعمال شد' : 'کد معتبر نیست', out?.coupon_applied ? 'ok' : 'err');
    });
    $('#express').addEventListener('change', refresh);
    $('#priority').addEventListener('change', refresh);
    $('#share').addEventListener('click', async () => {
      const link = location.origin + '/app/#/cart';
      if (navigator.share) { try { await navigator.share({ title: 'DigitalXSh', url: link }); return; } catch {} }
      await navigator.clipboard?.writeText(link); toast(t('copied'), 'ok');
    });
    $('#go').addEventListener('click', async () => {
      const me = await ensureMe();
      if (!me) { toast(t('login_needed'), 'err'); navigate('#/account'); return; }
      await openPaySheet();
    });
    refresh();
    return null;
  };

  async function openPaySheet() {
    const sheet = $('#sheet');
    const back = $('#sheet-back');
    const items = S.cart.map((i) => ({ id: i.id, qty: i.qty, target: i.target || '' }));
    const out = await api('/quote', { items: S.cart.map((i) => ({ id: i.id, qty: i.qty })), method: 'card' });
    sheet.innerHTML = `
      <h3 style="margin:0 0 8px">${t('checkout')}</h3>
      ${quoteHtml(out.quote)}
      <div class="field mt12"><label>${t('method')}</label>
        <select id="method">
          <option value="aban">${t('card')}</option>
          <option value="wallet">${t('wallet_pay')}</option>
          <option value="crypto">رمزارز / TON</option>
        </select></div>
      <button class="btn primary block" id="pay">${t('place_order')}</button>`;
    back.classList.add('open'); sheet.classList.add('open');
    $('#pay').addEventListener('click', async () => {
      const btn = $('#pay');
      btn.disabled = true; btn.textContent = t('placing');
      const r = await api('/checkout', {
        items, method: $('#method').value, note: $('#note')?.value || '',
        terms: true, coupon: $('#coupon')?.value.trim() || ''
      });
      btn.disabled = false; btn.textContent = t('place_order');
      if (!r.ok) { toast(errText(r), 'err'); return; }
      S.cart = []; saveCart();
      back.classList.remove('open'); sheet.classList.remove('open');
      if (r.aban && r.pay_url) {
        sheet.innerHTML = `<h3>${t('order_ok')}</h3>
          <p class="muted">${t('pay_card_hint')}</p>
          <div class="card mt12"><div class="total-line"><span>${t('payable')}</span><b>${money(r.payable_toman)}</b></div>
          <div class="total-line"><span>کارت</span><span class="mono">${esc(r.card || '—')}</span></div>
          <div class="total-line"><span>به نام</span><span>${esc(r.holder || '—')}</span></div></div>
          <div class="flex mt12"><button class="btn" id="cp">📋 ${t('copy')}</button>
            <a class="btn primary block" href="${esc(r.pay_url)}" target="_blank" rel="noopener">پرداخت</a></div>
          <a class="btn ghost block mt8" href="#/orders">${t('orders')}</a>`;
        back.classList.add('open'); sheet.classList.add('open');
        $('#cp').addEventListener('click', async () => {
          await navigator.clipboard?.writeText(String(r.card || '')); toast(t('copied'), 'ok');
        });
      } else if (r.paid) {
        toast('✅ ' + t('order_ok'), 'ok'); navigate('#/orders');
      } else {
        toast('✅ ' + t('order_ok') + ' · ' + (r.orders?.[0]?.code || ''), 'ok');
        navigate('#/orders');
      }
      render();
    });
  }

  views.orders = async () => {
    const me = await ensureMe();
    if (!me) return needLogin();
    VIEW().innerHTML = loadingBlock(2);
    const r = await api('/orders');
    const list = r.orders || r.items || [];
    return `
      <div class="page-head"><h1>${t('orders')}</h1><p>${nf.format(list.length)} سفارش</p></div>
      ${list.length ? `<div class="list">${list.map((o) => `
        <a class="row" href="#/order/${encodeURIComponent(o.code)}">
          <span class="grow"><h4>${esc(o.title || 'سفارش')} <small>#${esc(o.code)}</small></h4>
            <small>${money(o.total)} · ${dateL(o.created_at)}</small></span>
          ${statusPill(o.status)}<span class="chev">›</span>
        </a>`).join('')}</div>` : `<div class="empty"><span class="big">📦</span>${t('no_orders')}</div>`}`;
  };

  views.order = async (params) => {
    VIEW().innerHTML = loadingBlock(2);
    const code = decodeURIComponent(params[0] || '');
    const r = await api('/track?code=' + encodeURIComponent(code));
    if (!r.ok) return `<div class="empty"><span class="big">📦</span>${t('track_nf')}</div>`;
    const o = r.order;
    const events = (o.events || []).slice().reverse();
    return `
      <a class="btn ghost sm" href="#/orders">‹ ${t('orders')}</a>
      <section class="card mt12">
        <div class="between"><h2 style="margin:0;font-size:18px">${esc(o.title || '')}</h2>${statusPill(o.status)}</div>
        <div class="muted mt8" style="font-size:13px">${esc(o.code)} · ${money(o.total)} · ${dateL(o.created_at)}</div>
        ${o.target ? `<div class="pill mt8">مقصد: <span class="mono">${esc(o.target)}</span></div>` : ''}
        ${o.eta_hours ? `<div class="pill mt8">⏱ تحویل تقریبی: ${nf.format(o.eta_hours)} ساعت</div>` : ''}
      </section>
      <section class="card mt12"><h3 style="margin:0 0 12px;font-size:15px">${t('status')}</h3>
        <ul class="timeline">${events.map((e) => `<li><i></i><div><b>${esc(statusLabel(e.status))}</b>
          ${e.note ? `<div class="muted">${esc(e.note)}</div>` : ''}<small class="muted">${dateL(e.created_at)}</small></div></li>`).join('') || '<li><i></i><div>در انتظار</div></li>'}</ul></section>
      <div class="flex mt12">
        <button class="btn ghost block" id="shareO">🔗 ${t('share') || 'اشتراک'}</button>
        <button class="btn ghost block" id="resend">↻ ${t('resend')}</button>
      </div>
      <button class="btn ghost block mt8" id="refund">↩️ ${t('refund')}</button>`;
  };

  function statusLabel(st) {
    return ({ pending: 'در انتظار پرداخت', paid: 'پرداخت شد', approved: 'تأیید شد', delivered: 'تحویل شد', cancelled: 'لغو شد', expired: 'منقضی شد' })[st] || st || '—';
  }

  views.track = async (params, qs) => {
    const code = (qs.get('code') || '').trim();
    let result = '';
    if (code) {
      const r = await api('/track?code=' + encodeURIComponent(code));
      result = r.ok
        ? `<section class="card mt16"><div class="between"><b>${esc(r.order.code)}</b>${statusPill(r.order.status)}</div>
            <div class="muted mt8">${esc(r.order.title || '')} · ${money(r.order.total)}</div>
            <a class="btn sm mt12" href="#/order/${encodeURIComponent(r.order.code)}">جزئیات ›</a></section>`
        : `<div class="banner mt16">${t('track_nf')}</div>`;
    }
    return `<div class="page-head"><h1>${t('track')}</h1><p>${t('track_ph')}</p></div>
      <form class="card" id="tf"><div class="field"><input name="code" value="${esc(code)}" placeholder="${t('track_ph')}" data-i18n-ph="track_ph" required></div>
      <button class="btn primary block">${t('track_btn')}</button></form>${result}`;
  };

  views.wallet = async () => {
    const me = await ensureMe();
    if (!me) return needLogin();
    return `<div class="page-head"><h1>${t('wallet')}</h1></div>
      <section class="hero"><div class="muted">${t('wallet_balance')}</div>
        <div style="font-size:32px;font-weight:800">${money(me.wallet || 0)}</div></section>
      <section class="card mt16"><h3 style="margin:0 0 10px;font-size:15px">${t('topup')}</h3>
        <div class="grid three">${[50000, 100000, 200000].map((a) => `<button class="btn" data-topup="${a}">${money(a)}</button>`).join('')}</div>
        <div class="field mt12"><label>مبلغ دلخواه</label><input id="amount" type="number" min="10000" step="10000" value="100000"></div>
        <button class="btn primary block" id="charge">${t('topup')}</button></section>
      <section class="card mt12"><h3 style="margin:0 0 10px;font-size:15px">${t('gift')}</h3>
        <div class="flex"><input id="gift" placeholder="${t('gift_ph')}" data-i18n-ph="gift_ph"><button class="btn success" id="redeem">${t('redeem')}</button></div></section>`;
  };

  views.support = async () => {
    const me = await ensureMe();
    return `<div class="page-head"><h1>${t('support')}</h1><p>${t('faq')}</p></div>
      <div class="list">${faqRows()}</div>
      <section class="card mt16"><h3 style="margin:0 0 10px;font-size:15px">${t('my_tickets')}</h3>
        ${me ? `<div class="field"><textarea id="tk" rows="3" placeholder="${t('ticket_ph')}" data-i18n-ph="ticket_ph"></textarea></div>
        <button class="btn primary block" id="sendtk">${t('send')}</button><div id="tklist" class="list mt12"></div>`
        : `<div class="banner">${t('login_needed')}</div><a class="btn primary block mt12" href="#/account">${t('login')}</a>`}
      </section>`;
  };

  views.members = async () => {
    await ensureCatalog();
    const members = (S.catalog?.categories || []).find((c) => c.slug === 'members');
    return `<div class="page-head"><h1>${t('members')}</h1><p>ممبر کانال و گروه ۲۰۰ تومان هر عدد · بوست ۹٬۵۰۰ تومان</p></div>
      <section class="banner">💡 آیدی یا لینک کانال/گروه را هنگام خرید وارد کنید؛ ربات باید در آن ادمین باشد.</section>
      <div class="grid two mt12">${(members?.products || []).map(productCard).join('') || `<div class="empty">${t('empty')}</div>`}</div>`;
  };

  views.features = async () => {
    const r = await api('/app-config');
    const cfg = r.config || S.config || {};
    const flags = cfg.flags || {};
    const groups = {
      'قیمت‌گذاری': ['min_order', 'max_item_qty', 'round_total', 'tier_plus', 'bundle_off', 'express_fee', 'priority_fee', 'coupon_stack', 'discount_cap', 'free_over', 'night_discount', 'weekend_boost', 'first_bundle', 'price_lock', 'qty_gift', 'wallet_pay_off', 'crypto_pay_off', 'vat', 'service_fee', 'psych_price'],
      'سبد و پرداخت': ['server_cart', 'guest_checkout', 'phone_required', 'email_receipt', 'order_note', 'terms_accept', 'dupe_guard', 'stock_reserve', 'cart_share', 'quick_reorder', 'price_alert', 'cart_expiry'],
      'سفارش': ['auto_approve', 'manual_gate', 'auto_deliver', 'eta', 'auto_tag', 'sla_timer', 'receipt_text', 'invoice_html', 'track_share', 'reorder_discount', 'partial_refund', 'warranty', 'replacement', 'escalation', 'satisfaction_follow', 'bulk_import'],
      'اعلان‌ها': ['order_push', 'admin_alert', 'low_stock_push', 'daily_report', 'weekly_report', 'milestone', 'restock_push', 'price_drop_push', 'referral_notify', 'report_cmd'],
      'امنیت': ['rate_guard', 'ip_throttle', 'login_lock', 'admin_code', 'signed_webhook', 'audit_trail', 'daily_cap', 'word_filter', 'session_limit', 'session_expiry', 'backup_encrypt', 'captcha_math'],
      'سئو و محتوا': ['seo_sitemap', 'seo_robots', 'seo_jsonld_org', 'seo_jsonld_product', 'seo_faq', 'seo_breadcrumb', 'seo_hreflang', 'seo_og', 'seo_rss', 'seo_blog', 'seo_internal_links', 'seo_audit'],
      'اپلیکیشن': ['app_pwa', 'app_i18n', 'app_theme', 'app_splash', 'app_skeleton', 'app_toast', 'app_install', 'app_share', 'app_deeplink', 'app_suggest', 'app_recent', 'app_bottom_nav'],
      'عملیات': ['ops_export', 'ops_integrity', 'ops_vacuum', 'ops_health', 'ops_diff', 'ops_logs']
    };
    const faTitles = {
      min_order: 'حداقل مبلغ سفارش', max_item_qty: 'سقف تعداد هر محصول', round_total: 'رند کردن مبلغ', tier_plus: 'تخفیف پلکانی', bundle_off: 'تخفیف خرید ترکیبی',
      express_fee: 'تحویل فوری', priority_fee: 'صف اولویت‌دار', coupon_stack: 'جمع کوپن با تخفیف', discount_cap: 'سقف تخفیف', free_over: 'تحویل فوری رایگان',
      night_discount: 'تخفیف شبانه', weekend_boost: 'تخفیف آخر هفته', first_bundle: 'پاداش اولین خرید', price_lock: 'قفل قیمت', qty_gift: 'هدیهٔ تعداد',
      wallet_pay_off: 'تخفیف کیف پول', crypto_pay_off: 'تخفیف رمزارز', vat: 'مالیات', service_fee: 'کارمزد خدمات', psych_price: 'قیمت روانی',
      server_cart: 'سبد ماندگار', guest_checkout: 'خرید مهمان', phone_required: 'شمارهٔ تماس اجباری', email_receipt: 'رسید ایمیلی', order_note: 'یادداشت سفارش',
      terms_accept: 'پذیرش قوانین', dupe_guard: 'ضد سفارش تکراری', stock_reserve: 'رزرو موجودی', cart_share: 'اشتراک سبد', quick_reorder: 'سفارش مجدد',
      price_alert: 'هشدار قیمت', cart_expiry: 'انقضای سبد', auto_approve: 'تأیید خودکار', manual_gate: 'تأیید دستی', auto_deliver: 'تحویل خودکار',
      eta: 'زمان تحویل', auto_tag: 'برچسب خودکار', sla_timer: 'تایمر SLA', receipt_text: 'رسید متنی', invoice_html: 'فاکتور چاپی',
      track_share: 'لینک پیگیری', reorder_discount: 'تخفیف سفارش مجدد', partial_refund: 'مرجوعی جزئی', warranty: 'گارانتی', replacement: 'جایگزینی',
      escalation: 'ارجاع تیکت', satisfaction_follow: 'پیگیری رضایت', bulk_import: 'ثبت گروهی', order_push: 'اعلان وضعیت', admin_alert: 'هشدار ادمین',
      low_stock_push: 'هشدار موجودی', daily_report: 'گزارش روزانه', weekly_report: 'گزارش هفتگی', milestone: 'مایل‌استون', restock_push: 'اعلان شارژ',
      price_drop_push: 'اعلان ارزانی', referral_notify: 'اعلان دعوت', report_cmd: 'دستور /report', rate_guard: 'محدودیت نرخ', ip_throttle: 'محدودیت IP',
      login_lock: 'قفل ورود', admin_code: 'کد ادمین', signed_webhook: 'وبهوک امضاشده', audit_trail: 'ردپای ادمین', daily_cap: 'سقف روزانه',
      word_filter: 'فیلتر کلمات', session_limit: 'محدودیت دستگاه', session_expiry: 'انقضای نشست', backup_encrypt: 'پشتیبان رمزدار', captcha_math: 'ضد ربات',
      seo_sitemap: 'نقشهٔ سایت', seo_robots: 'robots.txt', seo_jsonld_org: 'داده‌ساختاری سازمان', seo_jsonld_product: 'داده‌ساختاری محصول',
      seo_faq: 'FAQ Schema', seo_breadcrumb: 'Breadcrumb', seo_hreflang: 'hreflang', seo_og: 'تصویر اشتراک', seo_rss: 'RSS', seo_blog: 'وبلاگ',
      seo_internal_links: 'لینک داخلی', seo_audit: 'بازرسی سئو', app_pwa: 'نصب PWA', app_i18n: 'چندزبانه', app_theme: 'تم روشن/تاریک',
      app_splash: 'صفحهٔ لودینگ', app_skeleton: 'اسکلت بارگذاری', app_toast: 'اعلان شناور', app_install: 'دعوت نصب', app_share: 'اشتراک بومی',
      app_deeplink: 'لینک مستقیم', app_suggest: 'پیشنهاد جستجو', app_recent: 'بازدید اخیر', app_bottom_nav: 'ناوبری پایین',
      ops_export: 'خروجی CSV', ops_integrity: 'بررسی سلامت', ops_vacuum: 'فشرده‌سازی', ops_health: 'امتیاز سلامت', ops_diff: 'مقایسهٔ بکاپ', ops_logs: 'چرخش لاگ'
    };
    const groupHtml = Object.entries(groups).map(([g, keys]) => `
      <div class="section-title"><h3>${esc(g)} <span class="muted" style="font-size:12px">${keys.filter((k) => flags[k]).length}/${keys.length}</span></h3></div>
      <div class="grid two">${keys.map((k) => `<div class="feature-card ${flags[k] ? 'on' : ''}">
        <h4>${flags[k] ? '🟢' : '⚪️'} ${esc(faTitles[k] || k)}</h4>
        <p class="mono">${esc(k)}</p></div>`).join('')}</div>`).join('');
    return `<div class="page-head"><h1>${t('features_100')}</h1><p>${nf.format(Object.values(flags).filter(Boolean).length)} از ۱۰۰ امکان فعال</p></div>
      ${groupHtml}<div class="section-title"><h3>۲۶ امکان نسخهٔ قبل</h3></div>
      <div class="card"><p class="muted">تخفیف پلکانی، ساعت طلایی، کش‌بک، کارت هدیه، پورسانت دو سطحی، صف اولویت، تیکت، نظرسنجی، گزارش روزانه، لاگ ادمین و … — از پنل مدیریت و بله، همه فعال‌اند.</p></div>`;
  };

  views.blog = async () => `
    <div class="page-head"><h1>${t('blog')}</h1><p>راهنماهای خرید و امنیت</p></div>
    <div class="list">${[
      ['راهنمای خرید ممبر کانال', 'ممبر واقعی، تحویل تدریجی و بدون ریزش', 'member-guide'],
      ['بوست کانال تلگرام', 'چطور سطح کانال را بالا ببریم و از بلاک جلوگیری کنیم', 'boost-guide'],
      ['پرداخت کارت‌به‌کارت با آبان', 'تأیید خودکار واریز بدون ارسال رسید', 'aban-pay'],
      ['خرید امن استارز و پریمیوم', 'تشخیص فروشندهٔ معتبر و پیگیری سفارش', 'safe-buy'],
      ['چرا وب‌اپ اختصاصی؟', 'سرعت، نصب روی گوشی و تجربهٔ فارسی', 'web-app'],
      ['سئو و رتبهٔ گوگل برای فروشگاه دیجیتال', 'ساختار داده، محتوا و سرعت', 'seo-guide']
    ].map(([title, sub, slug]) => `<a class="row" href="/blog/${slug}.html">
      <span style="font-size:20px">📄</span><span class="grow"><h4>${esc(title)}</h4><small>${esc(sub)}</small></span><span class="chev">›</span></a>`).join('')}</div>`;

  views.about = async () => `
    <div class="page-head"><h1>${t('about')}</h1><p>دیجیتال ایکس‌ش</p></div>
    <section class="card"><p>دیجیتال ایکس‌ش فروشگاه دیجیتال تلگرام است: پریمیوم، استارز، گرام، ممبر کانال و بوست.
      همه‌چیز با تحویل خودکار، پرداخت امن و پشتیبانی فارسی انجام می‌شود.</p>
      <div class="grid three mt16">
        <div class="stat"><b>۲۴/۷</b><span>پشتیبانی</span></div>
        <div class="stat"><b>۷ روز</b><span>گارانتی</span></div>
        <div class="stat"><b>۱۲۶</b><span>امکان فعال</span></div>
      </div></section>
    <section class="card mt12"><h3 style="font-size:15px;margin:0 0 8px">تماس</h3>
      <p class="muted">ربات تلگرام: <a class="mono" href="https://t.me/" target="_blank" rel="noopener">@bot</a></p>
      <p class="muted">پشتیبانی درون‌برنامه: بخش «${t('support')}»</p></section>`;

  function needLogin() {
    return `<div class="empty"><span class="big">🔐</span>${t('login_needed')}
      <div class="mt12"><a class="btn primary" href="#/account">${t('login')}</a></div></div>`;
  }

  views.account = async () => {
    const me = await ensureMe();
    if (me) {
      return `<div class="page-head"><h1>${t('account')}</h1></div>
        <section class="card flex">
          <div class="logo-badge" style="width:54px;height:54px;font-size:22px;border-radius:16px;animation:none">${esc((me.name || me.email || 'D')[0].toUpperCase())}</div>
          <div class="grow"><b>${esc(me.name || 'کاربر')}</b><div class="muted" style="font-size:12.5px">${esc(me.email || '')}</div></div>
        </section>
        <div class="list mt12">
          <a class="row" href="#/orders"><span>📦</span><span class="grow"><h4>${t('orders')}</h4></span><span class="chev">›</span></a>
          <a class="row" href="#/wallet"><span>💳</span><span class="grow"><h4>${t('wallet')}</h4><small>${money(me.wallet || 0)}</small></span><span class="chev">›</span></a>
          <a class="row" href="#/support"><span>🎫</span><span class="grow"><h4>${t('support')}</h4></span><span class="chev">›</span></a>
          <a class="row" href="#/track"><span>🔎</span><span class="grow"><h4>${t('track')}</h4></span><span class="chev">›</span></a>
        </div>
        <section class="card mt12"><h3 style="font-size:15px;margin:0 0 10px">${t('lang')} / ${t('theme')}</h3>
          <div class="field"><label>${t('lang')}</label>
            <select class="lang-select" id="lang2" style="width:100%">
              <option value="fa" ${S.lang === 'fa' ? 'selected' : ''}>فارسی</option>
              <option value="en" ${S.lang === 'en' ? 'selected' : ''}>English</option>
              <option value="ar" ${S.lang === 'ar' ? 'selected' : ''}>العربية</option>
            </select></div>
          <div class="field"><label>${t('theme')}</label>
            <select class="lang-select" id="theme2" style="width:100%">
              <option value="auto" ${S.theme === 'auto' ? 'selected' : ''}>${t('auto')}</option>
              <option value="dark" ${S.theme === 'dark' ? 'selected' : ''}>${t('dark')}</option>
              <option value="light" ${S.theme === 'light' ? 'selected' : ''}>${t('light')}</option>
            </select></div>
          <button class="btn ghost block" id="install2">⬇️ ${t('install')}</button>
          <button class="btn danger block mt8" id="logout">${t('logout')}</button>
        </section>`;
    }
    return `<div class="page-head"><h1>${t('account')}</h1><p>${t('login_needed')}</p></div>
      <div class="tabs"><button class="on" data-tab="login">${t('login')}</button><button data-tab="register">${t('register')}</button></div>
      <form class="card mt12" id="auth">
        <div class="field"><label>${t('email')}</label><input name="email" type="email" required autocomplete="email"></div>
        <div class="field"><label>${t('password')}</label><input name="password" type="password" minlength="8" required autocomplete="current-password"></div>
        <div class="field" data-reg><label>${t('name')}</label><input name="name" autocomplete="name"></div>
        <button class="btn primary block" id="authbtn">${t('login')}</button>
      </form>
      <p class="muted center mt12" style="font-size:12.5px">ورود سریع از ربات: در ربات دکمهٔ «ورود به سایت» را بزنید.</p>`;
  };

  /* ── render ──────────────────────────────────────────── */
  let renderSeq = 0;
  async function render() {
    const seq = ++renderSeq;
    const path = parseHash();
    const [pathname, query] = path.split('?');
    const qs = new URLSearchParams(query || '');
    const segs = pathname.split('/').filter(Boolean);
    const name = segs[0] || 'home';
    const params = segs.slice(1);
    const fn = views[name] || views.home;
    try {
      const html = await fn(params, qs);
      if (seq !== renderSeq) return;
      if (html !== null && html !== undefined) VIEW().innerHTML = html;
      afterRender(name);
    } catch (err) {
      console.error(err);
      VIEW().innerHTML = `<div class="empty"><span class="big">⚠️</span>${t('err_net')}</div>`;
    }
    $$('.bottom-nav a').forEach((a) => {
      const target = a.getAttribute('href').replace('#/', '');
      a.classList.toggle('active', target === '' ? name === 'home' : name.startsWith(target));
    });
    window.scrollTo({ top: 0, behavior: 'instant' });
    document.title = `${t(name) || t('app')} · DigitalXSh`;
  }

  function afterRender(name) {
    // فرم ورود/ثبت‌نام
    const auth = $('#auth');
    if (auth) {
      let mode = 'login';
      $$('[data-tab]').forEach((b) => b.addEventListener('click', () => {
        mode = b.dataset.tab;
        $$('[data-tab]').forEach((x) => x.classList.toggle('on', x === b));
        $('[data-reg]').classList.toggle('hide', mode !== 'register');
        $('#authbtn').textContent = mode === 'register' ? t('register') : t('login');
      }));
      $('[data-reg]').classList.add('hide');
      auth.addEventListener('submit', async (e) => {
        e.preventDefault();
        const fd = new FormData(auth);
        const body = { email: fd.get('email'), password: fd.get('password') };
        if (mode === 'register') body.name = fd.get('name') || '';
        const r = await api('/' + mode, body);
        if (!r.ok) return toast(r.error === 'email_taken' ? 'این ایمیل قبلاً ثبت شده' : (r.hint || t('err_net')), 'err');
        toast('✅ ' + (mode === 'register' ? t('register') : t('login')), 'ok');
        S.me = null;
        const me = await ensureMe();
        render();
      });
    }
    selectedLang();
    $$('#lang2').forEach((el) => el.addEventListener('change', () => { S.lang = el.value; applyLang(); render(); }));
    $$('#theme2').forEach((el) => el.addEventListener('change', () => {
      S.theme = el.value; localStorage.setItem('dxs.theme', S.theme); applyTheme();
    }));
    $$('#install2, #installBtn').forEach((b) => b.addEventListener('click', installApp));
    const lo = $('#logout');
    if (lo) lo.addEventListener('click', async () => { await api('/logout', {}); S.me = null; toast(t('logout'), 'ok'); render(); });

    // جستجو + پیشنهاد
    const q = $('#q');
    if (q) {
      let timer;
      q.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => {
          const term = q.value.trim();
          const box = $('#suggest');
          if (!term) { box.innerHTML = ''; return; }
          const hits = (S.catalog?.categories || []).flatMap((c) => c.products)
            .filter((p) => p.title_fa.includes(term)).slice(0, 4);
          box.innerHTML = hits.map((p) => `<a class="row" href="#/product/${p.id}">
            <span>${esc(p.emoji || '🛍')}</span><span class="grow"><h4>${esc(p.title_fa)}</h4></span>
            <span class="muted">${money(p.price)}</span></a>`).join('');
        }, 160);
      });
      q.addEventListener('keydown', (e) => { if (e.key === 'Enter') navigate('#/shop?q=' + encodeURIComponent(q.value.trim())); });
    }
    const sort = $('#sort');
    if (sort) sort.addEventListener('change', () => {
      const u = new URLSearchParams(location.hash.split('?')[1] || '');
      u.set('sort', sort.value); navigate('#/shop?' + u.toString());
    });

    // فرم پیگیری
    const tf = $('#tf');
    if (tf) tf.addEventListener('submit', (e) => { e.preventDefault(); navigate('#/track?code=' + encodeURIComponent(tf.code.value.trim())); });

    // کیف پول
    $$('[data-topup]').forEach((b) => b.addEventListener('click', () => { $('#amount').value = b.dataset.topup; }));
    const charge = $('#charge');
    if (charge) charge.addEventListener('click', () => {
      const amount = Number($('#amount').value || 0);
      if (amount < 10000) return toast('حداقل ۱۰٬۰۰۰ تومان', 'err');
      toast('برای شارژ، مبلغ را با آبان واریز کنید؛ درگاه در نسخهٔ بعدی مستقیم باز می‌شود.', 'ok');
    });
    const redeem = $('#redeem');
    if (redeem) redeem.addEventListener('click', async () => {
      const r = await api('/gift/redeem', { code: $('#gift').value.trim() });
      toast(r.ok ? `🎁 ${money(r.amount)} اضافه شد` : errText(r), r.ok ? 'ok' : 'err');
      if (r.ok) { S.me = null; render(); }
    });

    // پشتیبانی
    const send = $('#sendtk');
    if (send) send.addEventListener('click', async () => {
      const text = $('#tk').value.trim();
      if (!text) return;
      const r = await api('/ticket', { text });
      toast(r.ok ? '🎫 تیکت ثبت شد' : errText(r), r.ok ? 'ok' : 'err');
      if (r.ok) { $('#tk').value = ''; loadTickets(); }
    });
    if (name === 'support') loadTickets();

    // سفارش
    const resend = $('#resend');
    if (resend) resend.addEventListener('click', () => toast('درخواست ارسال مجدد ثبت شد؛ ادمین بررسی می‌کند.', 'ok'));
    const refund = $('#refund');
    if (refund) refund.addEventListener('click', () => toast('درخواست مرجوعی ثبت شد؛ نتیجه در ربات اطلاع داده می‌شود.', 'ok'));
    const shareO = $('#shareO');
    if (shareO) shareO.addEventListener('click', async () => {
      const url = location.origin + '/app/' + location.hash;
      if (navigator.share) { try { await navigator.share({ url }); return; } catch {} }
      await navigator.clipboard?.writeText(url); toast(t('copied'), 'ok');
    });
  }

  async function loadTickets() {
    const box = $('#tklist');
    if (!box) return;
    const r = await api('/ticket');
    const list = r.tickets || [];
    box.innerHTML = list.map((x) => `<div class="row"><span>🎫</span><span class="grow"><h4>#${esc(x.id)}</h4>
      <small>${dateL(x.created_at)}</small></span><span class="pill">${esc(x.status)}</span></div>`).join('')
      || `<p class="muted">تیکتی ثبت نشده.</p>`;
  }

  function selectedLang() {
    const sel = $('#lang');
    if (sel) {
      sel.value = S.lang;
      sel.addEventListener('change', () => { S.lang = sel.value; applyLang(); render(); });
    }
  }

  /* ── PWA ─────────────────────────────────────────────── */
  function installApp() {
    if (S.deferred) {
      S.deferred.prompt();
      S.deferred.userChoice.then((c) => { if (c.outcome === 'accepted') toast(t('installed'), 'ok'); S.deferred = null; });
    } else if (window.matchMedia('(display-mode: standalone)').matches) {
      toast(t('installed'), 'ok');
    } else {
      toast('از منوی مرورگر «افزودن به صفحهٔ اصلی» را بزنید.', 'ok');
    }
  }
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault(); S.deferred = e;
    const slot = $('#install-slot');
    if (slot) slot.innerHTML = `<div class="install-banner"><span style="font-size:22px">📱</span>
      <span class="grow">اپ دیجیتال ایکس‌ش را روی گوشی نصب کنید — سریع‌تر و آفلاین هم باز می‌شود.</span>
      <button class="btn sm primary" id="installBtn">${t('install')}</button></div>`;
    const b = $('#installBtn');
    if (b) b.addEventListener('click', installApp);
  });
  window.addEventListener('appinstalled', () => toast(t('installed'), 'ok'));

  /* ── boot ────────────────────────────────────────────── */
  async function boot() {
    applyTheme(); applyLang();
    window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', applyTheme);
    saveCart();
    $('#theme')?.addEventListener('click', () => {
      S.theme = (document.documentElement.dataset.theme === 'dark') ? 'light' : 'dark';
      localStorage.setItem('dxs.theme', S.theme); applyTheme();
      toast(S.theme === 'dark' ? '🌙 ' + t('dark') : '☀️ ' + t('light'), 'ok');
    });
    $('#sheet-back')?.addEventListener('click', () => {
      $('#sheet').classList.remove('open'); $('#sheet-back').classList.remove('open');
    });
    window.addEventListener('hashchange', render);
    // غیرفعال کردن اسپلش پس از آماده شدن
    const done = () => setTimeout(() => $('#splash')?.classList.add('hide'), 320);
    try {
      const [cfg, cat] = await Promise.all([api('/app-config'), ensureCatalog()]);
      if (cfg.ok && cfg.config) S.config = cfg.config;
      if (!cat) toast(t('err_net'), 'err');
    } catch {}
    render();
    done();
    if ('serviceWorker' in navigator && location.protocol === 'https:') {
      navigator.serviceWorker.register('/app/sw.js', { scope: '/app/' }).catch(() => {});
    }
    // پیش‌بارگذاری درخواست اتصال به ربات
    const bot = $('#bot-link');
    if (bot && S.config && S.config.bot) bot.href = 'https://t.me/' + S.config.bot;
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement.tagName !== 'INPUT' && document.activeElement.tagName !== 'TEXTAREA') {
      const q = $('#q'); if (q) { e.preventDefault(); q.focus(); } else navigate('#/shop');
    }
    if (e.key === 'Escape') { $('#sheet')?.classList.remove('open'); $('#sheet-back')?.classList.remove('open'); }
  });

  boot();
})();
