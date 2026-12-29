/* ==========================================================================
   DigitalXSh — front-end app  (v1.1.0)
   Vanilla JS, no dependencies.
   Sections: prices/currency · discounts · order wizard · offers · social proof
             services · compare · guide · reviews · faq · chrome · visuals
   ========================================================================== */
(function () {
  'use strict';

  const CFG = window.DXS;
  const I18N = window.DXS_I18N;
  const root = document.documentElement;
  const $ = (sel, ctx) => (ctx || document).querySelector(sel);
  const $$ = (sel, ctx) => Array.from((ctx || document).querySelectorAll(sel));
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (_) {} }
  };

  const LANGS = ['fa', 'en', 'ar', 'ko', 'zh'];

  const state = {
    lang: 'fa',
    theme: 'dark',
    currency: 'toman',
    serviceId: CFG.services[0].id,
    planId: null,
    qty: 1,
    step: 1,
    code: null,
    payment: 'card',
    target: '',
    note: '',
    slide: 0,
    perView: 3
  };

  /* ---------------------------------------------------------------- */
  /*  numbers & money                                                  */
  /* ---------------------------------------------------------------- */
  const FA_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];
  const toFa = (str) => String(str).replace(/\d/g, (d) => FA_DIGITS[+d]);

  function fmtNum(n) {
    const grouped = new Intl.NumberFormat('en-US').format(Math.round(n));
    return state.lang === 'fa' ? toFa(grouped).replace(/,/g, '٬') : grouped;
  }

  function money(toman) {
    if (state.currency === 'usd') {
      const usd = toman / CFG.usdRate;
      const value = usd >= 100 ? Math.round(usd).toString() : usd.toFixed(2);
      return '$' + (state.lang === 'fa' ? toFa(value) : value);
    }
    const unit = state.lang === 'fa' || state.lang === 'ar' ? 'تومان' : 'Toman';
    return fmtNum(toman) + ' ' + unit;
  }

  /** Price markup for cards: [{main, unit}] style spans. */
  function priceHTML(toman) {
    if (state.currency === 'usd') {
      const usd = toman / CFG.usdRate;
      const value = usd >= 100 ? Math.round(usd).toString() : usd.toFixed(2);
      return `<span class="price__num">$${state.lang === 'fa' ? toFa(value) : value}</span>`;
    }
    const unit = state.lang === 'fa' || state.lang === 'ar' ? 'تومان' : 'Toman';
    return `<span class="price__num">${fmtNum(toman)}</span> <span class="price__unit">${unit}</span>`;
  }

  const locale = () => I18N[state.lang] || I18N.fa;
  const deepGet = (obj, path) => path.split('.').reduce((a, k) => (a && typeof a === 'object' ? a[k] : undefined), obj);

  function t(key) {
    const cur = locale();
    let value = cur.strings ? cur.strings[key] : undefined;
    if (value == null) value = deepGet(cur, key);
    if (value == null) value = I18N.fa.strings[key];
    if (value == null) value = deepGet(I18N.fa, key);
    return typeof value === 'string' ? value : '';
  }

  const currentService = () => CFG.services.find((s) => s.id === state.serviceId) || CFG.services[0];
  const currentPlan = () => {
    const svc = currentService();
    return svc.plans.find((p) => p.id === state.planId) || svc.plans[0];
  };
  const planLabel = (svcId, planId) => ((locale().plans || {})[svcId] || {})[planId] || planId;
  const svcMeta = (svcId) => (locale().svc || {})[svcId] || {};
  const deliveryLabel = (svcId) => (locale().delivery || {})[svcId] || '—';
  const botUrl = () => 'https://t.me/' + CFG.brand.bot;
  const scrollToEl = (el, opts) => { if (el && typeof el.scrollIntoView === 'function') el.scrollIntoView(opts); };
  const isQuote = (svc) => Boolean(svc && svc.priceInBot);

  /* ---------------------------------------------------------------- */
  /*  discounts                                                        */
  /* ---------------------------------------------------------------- */
  function volumePercent(qty) {
    const tiers = (CFG.discounts && CFG.discounts.volume) || [];
    return tiers.reduce((pct, tier) => (qty >= tier.min ? Math.max(pct, tier.percent) : pct), 0);
  }

  /* v1.4.0 — live price: Gram/Stars plans follow /api/prices, fixed plans stay. */
  function planToman(plan) {
    if (!plan) return 0;
    const live = window.DXS_PRICES;
    const priced = live && typeof live.price === 'function' ? live.price(plan) : 0;
    return priced || plan.toman || 0;
  }

  document.addEventListener('dxs:prices', function () {
    try {
      if (typeof fillPlanSelect === 'function') fillPlanSelect();
      if (typeof updateTotalsUI === 'function') updateTotalsUI();
    } catch (err) { /* the price feed must never break the wizard */ }
  });

  function computeTotals() {
    const svc = currentService();
    const plan = currentPlan();
    if (isQuote(svc) || !planToman(plan)) {
      return { quote: true, base: 0, volumePct: 0, volumeAmount: 0, codePct: 0, codeAmount: 0, total: 0, saved: 0 };
    }
    const base = planToman(plan) * state.qty;
    const volumePct = volumePercent(state.qty);
    const volumeAmount = Math.round((base * volumePct) / 100);
    const codePct = state.code ? state.code.percent : 0;
    const codeAmount = Math.round(((base - volumeAmount) * codePct) / 100);
    const total = base - volumeAmount - codeAmount;
    return { quote: false, base, volumePct, volumeAmount, codePct, codeAmount, total, saved: volumeAmount + codeAmount };
  }

  function findCode(raw) {
    const codes = (CFG.discounts && CFG.discounts.codes) || [];
    const code = String(raw || '').trim().toUpperCase();
    return codes.find((c) => c.code.toUpperCase() === code) || null;
  }

  /* ---------------------------------------------------------------- */
  /*  order message → Telegram deep link                               */
  /* ---------------------------------------------------------------- */
  function paymentOptions() {
    return [
      { id: 'card', label: t('order.paymentCard') },
      { id: 'gateway', label: t('order.paymentGateway') },
      { id: 'usdt', label: t('order.paymentUsdt') }
      /* v1.4.0 — the Stars gateway is disabled by request, so it is not offered */
    ];
  }
  const paymentLabel = (id) => (paymentOptions().find((p) => p.id === id) || paymentOptions()[0]).label;

  function buildMessage() {
    const svc = currentService();
    const plan = currentPlan();
    const totals = computeTotals();
    const totalStr = totals.quote ? t('order.inBot') : money(totals.total);
    const extra = [];
    if (state.target) extra.push(t('order.target').replace(/\s*\(.*\)$/, '') + ': ' + state.target);
    extra.push(t('order.payment') + ': ' + paymentLabel(state.payment));
    if (state.code) extra.push(t('order.codeApplied') + ': ' + state.code.code);
    if (state.note) extra.push(t('order.note').replace(/\s*\(.*\)$/, '') + ': ' + state.note);

    return (locale().orderMessage || '')
      .replace('{service}', svcMeta(svc.id).title || svc.id)
      .replace('{plan}', planLabel(svc.id, plan.id))
      .replace('{qty}', fmtNum(state.qty))
      .replace('{total}', totalStr)
      .replace('{extra}', extra.join('\n'));
  }

  function orderUrl() {
    return botUrl() + '?text=' + encodeURIComponent(buildMessage());
  }

  /* ---------------------------------------------------------------- */
  /*  meta / SEO                                                       */
  /* ---------------------------------------------------------------- */
  const OG_LOCALE = { fa: 'fa_IR', en: 'en_US', ar: 'ar_SA', ko: 'ko_KR', zh: 'zh_CN' };
  let seoCache = null;

  function loadSeo() {
    if (seoCache) return Promise.resolve(seoCache);
    return fetch('/assets/data/seo.json')
      .then((r) => (r.ok ? r.json() : {}))
      .then((data) => { seoCache = data || {}; return seoCache; })
      .catch(() => { seoCache = {}; return seoCache; });
  }

  function applyMeta() {
    const setMeta = (selector, attr, value) => {
      const el = $(selector);
      if (el && value) el.setAttribute(attr, value);
    };
    setMeta('meta[property="og:locale"]', 'content', OG_LOCALE[state.lang] || 'fa_IR');

    loadSeo().then((seo) => {
      const langSeo = seo[state.lang] || seo.fa || {};
      const service = document.body.dataset.servicePage || '';
      const svcMeta = service ? (langSeo.services || {})[service] : null;
      const title = (svcMeta && svcMeta.title) || (langSeo.site && langSeo.site.title);
      const desc = (svcMeta && svcMeta.desc) || (langSeo.site && langSeo.site.desc);
      if (title) document.title = title;
      setMeta('meta[name="description"]', 'content', desc);
      setMeta('meta[property="og:title"]', 'content', title);
      setMeta('meta[property="og:description"]', 'content', desc);
      setMeta('meta[name="twitter:title"]', 'content', title);
      setMeta('meta[name="twitter:description"]', 'content', desc);

      const url = 'https://digitalxsh.com/' + state.lang + (service ? '/' + service : '');
      setMeta('meta[property="og:url"]', 'content', url);
      setMeta('link[rel="canonical"]', 'href', url);
    });
  }

  /* ---------------------------------------------------------------- */
  /*  strings application                                              */
  /* ---------------------------------------------------------------- */
  function applyStrings() {
    $$('[data-i18n]').forEach((el) => {
      const val = t(el.dataset.i18n);
      if (val) el.innerHTML = val;
    });
    $$('[data-i18n-html]').forEach((el) => {
      const val = t(el.dataset.i18nHtml);
      if (val) el.innerHTML = val;
    });
    $$('[data-telegram-link]').forEach((a) => {
      a.href = botUrl();
    });
    $$('.currency__btn').forEach((b) => b.classList.toggle('is-active', b.dataset.currency === state.currency));
    fillPaymentSelect();
  }

  /* ---------------------------------------------------------------- */
  /*  services grid                                                    */
  /* ---------------------------------------------------------------- */
  function renderServices() {
    const grid = $('#servicesGrid');
    if (!grid) return;
    grid.innerHTML = CFG.services
      .map((svc, i) => {
        const meta = svcMeta(svc.id);
        const features = (meta.f || [])
          .map((f) => `<li><svg class="icon"><use href="#i-check"/></svg><span>${f}</span></li>`)
          .join('');
        const rows = isQuote(svc)
          ? `<div class="plan-row plan-row--quote">
               <span class="plan-row__name">${t('services.quote')}</span>
               <span class="quote-chip"><svg class="icon"><use href="#i-telegram"/></svg>${t('services.priceInBot')}</span>
             </div>`
          : svc.plans
              .map(
                (p) => `
            <div class="plan-row${p.best ? ' plan-row--best' : ''}">
              <span class="plan-row__name">${planLabel(svc.id, p.id)}</span>
              <span class="plan-row__price">${priceHTML(p.toman)}</span>
            </div>`
              )
              .join('');

        return `
        <article class="svc-card svc-card--${svc.accent}${svc.priceInBot ? ' svc-card--quote' : ''}${
          state.serviceId === svc.id ? ' is-highlight' : ''
        }" data-reveal data-reveal-delay="${i * 60}" data-svc="${svc.id}">
          <div class="svc-card__top">
            <span class="svc-card__icon"><svg class="icon"><use href="#i-${svc.icon}"/></svg></span>
            ${svc.popular ? `<span class="badge badge--hot"><svg class="icon"><use href="#i-fire"/></svg>${t('services.popular')}</span>` : ''}
          </div>
          <h3 class="svc-card__title">${meta.title || svc.id}</h3>
          <p class="svc-card__desc">${meta.desc || ''}</p>
          <ul class="svc-card__features">${features}</ul>
          <div class="svc-card__plans">${rows}</div>
          <div class="svc-card__foot">
            <span class="svc-card__delivery">
              <svg class="icon"><use href="#i-clock"/></svg>
              <span>${deliveryLabel(svc.id)}</span>
            </span>
            <a class="btn btn--soft btn--sm" href="${botUrl()}" target="_blank" rel="noopener" data-service-buy="${svc.id}">
              <span>${t('services.buy')}</span>
              <svg class="icon icon--arrow"><use href="#i-arrow"/></svg>
            </a>
          </div>
        </article>`;
      })
      .join('');

    $$('[data-service-buy]', grid).forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const id = btn.dataset.serviceBuy;
        state.serviceId = id;
        state.planId = null;
        state.step = 1;
        fillServiceSelect();
        fillPlanSelect();
        trackLead(id);
        e.currentTarget.href = orderUrl();
      });
    });

    $$('.svc-card', grid).forEach((card) => {
      card.addEventListener('click', (e) => {
        if (e.target.closest('a')) return;
        selectService(card.dataset.svc);
        scrollToEl($('#order'), { behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
      });
    });

    observeReveals(grid);
  }

  function selectService(id) {
    state.serviceId = id;
    state.planId = null;
    state.step = 1;
    renderServices();
    fillServiceSelect();
    fillPlanSelect();
    updateTotalsUI();
    goStep(1, true);
  }

  /* ---------------------------------------------------------------- */
  /*  selects                                                          */
  /* ---------------------------------------------------------------- */
  function fillServiceSelect() {
    const sel = $('#svcSelect');
    if (!sel) return;
    sel.innerHTML = CFG.services
      .map((s) => `<option value="${s.id}">${svcMeta(s.id).title || s.id}</option>`)
      .join('');
    sel.value = state.serviceId;
  }

  function fillPlanSelect() {
    const sel = $('#planSelect');
    if (!sel) return;
    const svc = currentService();
    if (!svc.plans.some((p) => p.id === state.planId)) {
      state.planId = (svc.plans.find((p) => p.best) || svc.plans[0]).id;
    }
    sel.innerHTML = svc.plans
      .map((p) => {
        const label = planLabel(svc.id, p.id);
        const price = isQuote(svc) || !planToman(p) ? t('services.priceInBot') : money(planToman(p));
        return `<option value="${p.id}">${label} — ${price}</option>`;
      })
      .join('');
    sel.value = state.planId;
    sel.disabled = svc.plans.length < 2 && isQuote(svc);
  }

  function fillPaymentSelect() {
    const sel = $('#paySelect');
    if (!sel) return;
    const prev = state.payment;
    sel.innerHTML = paymentOptions()
      .map((p) => `<option value="${p.id}">${p.label}</option>`)
      .join('');
    sel.value = prev;
  }

  /* ---------------------------------------------------------------- */
  /*  totals UI + wizard                                               */
  /* ---------------------------------------------------------------- */
  function moneyOrQuote(totals) {
    return totals.quote ? t('services.priceInBot') : money(totals.total);
  }

  function updateTotalsUI() {
    const totals = computeTotals();
    const totalEl = $('#orderTotal');
    const deliveryEl = $('#orderDelivery');
    const cta = $('#orderCta');

    if (totalEl) {
      totalEl.innerHTML = totals.quote ? t('services.priceInBot') : money(totals.total);
      totalEl.classList.toggle('is-quote', totals.quote);
    }
    if (deliveryEl) deliveryEl.textContent = deliveryLabel(currentService().id);

    const setRow = (rowId, valueId, amount, label) => {
      const row = $('#' + rowId);
      const val = $('#' + valueId);
      if (!row || !val) return;
      row.hidden = !amount;
      if (amount) val.textContent = (label ? '− ' : '') + money(amount);
    };
    const hasDiscount = Boolean(totals.volumeAmount || totals.codeAmount);
    setRow('rowSubtotal', 'orderSubtotal', hasDiscount ? totals.base : 0);
    setRow('rowVolume', 'orderVolume', totals.volumeAmount, true);
    setRow('rowCode', 'orderCodeDiscount', totals.codeAmount, true);

    const savingsRow = $('#rowSavings');
    const savingsVal = $('#orderSavings');
    if (savingsRow && savingsVal) {
      savingsRow.hidden = !totals.saved;
      if (totals.saved) savingsVal.textContent = money(totals.saved);
    }

    if (cta) cta.href = orderUrl();
    renderRecap();
  }

  function renderRecap() {
    const box = $('#orderRecap');
    if (!box) return;
    const svc = currentService();
    const plan = currentPlan();
    const totals = computeTotals();
    const rows = [
      [t('order.service'), svcMeta(svc.id).title || svc.id],
      [t('order.plan'), planLabel(svc.id, plan.id)],
      [t('order.qty'), fmtNum(state.qty)],
      [t('order.deliveryLabel'), deliveryLabel(svc.id)]
    ];
    if (state.code) rows.push([t('order.codeApplied'), state.code.code]);
    if (state.target) rows.push([t('order.target'), state.target]);
    rows.push([t('order.payment'), paymentLabel(state.payment)]);

    box.innerHTML = `
      <div class="recap__title">${t('order.recap')}</div>
      <dl class="recap__list">
        ${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}
      </dl>
      <div class="recap__total">
        <span>${t('order.totalLabel')}</span>
        <b>${moneyOrQuote(totals)}</b>
      </div>
      ${totals.quote ? `<p class="recap__note">${t('order.inBot')}</p>` : ''}`;
  }

  function goStep(step, silent) {
    state.step = step;
    $$('.wiz__pane').forEach((p) => p.classList.toggle('is-active', Number(p.dataset.pane) === step));
    $$('.wiz__step').forEach((s) => {
      const n = Number(s.dataset.wizStep);
      s.classList.toggle('is-active', n === step);
      s.classList.toggle('is-done', n < step);
    });
    const line = $('#wizLine');
    if (line) line.style.width = step >= 2 ? '100%' : '0%';
    if (!silent) {
      if (window.innerWidth < 1024) {
        scrollToEl($('#order'), { behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
      }
    }
    updateTotalsUI();
  }

  /* ---------------------------------------------------------------- */
  /*  order form bindings                                              */
  /* ---------------------------------------------------------------- */
  function bindOrder() {
    const svcSel = $('#svcSelect');
    const planSel = $('#planSelect');
    const qty = $('#qtyInput');
    const codeInput = $('#codeInput');
    const applyBtn = $('#codeApply');
    const target = $('#targetInput');
    const paySel = $('#paySelect');
    const note = $('#noteInput');

    if (svcSel) {
      svcSel.addEventListener('change', () => {
        state.serviceId = svcSel.value;
        state.planId = null;
        renderServices();
        fillPlanSelect();
        updateTotalsUI();
      });
    }
    if (planSel) {
      planSel.addEventListener('change', () => {
        state.planId = planSel.value;
        updateTotalsUI();
      });
    }
    $$('[data-qty]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.qty = Math.min(99, Math.max(1, state.qty + Number(btn.dataset.qty)));
        if (qty) qty.value = state.qty;
        updateTotalsUI();
      });
    });
    if (qty) {
      qty.addEventListener('input', () => {
        state.qty = Math.min(99, Math.max(1, Number(qty.value) || 1));
        updateTotalsUI();
      });
      qty.addEventListener('blur', () => { qty.value = state.qty; });
    }

    const applyCode = () => {
      const found = findCode(codeInput ? codeInput.value : '');
      if (found) {
        state.code = { code: found.code.toUpperCase(), percent: found.percent };
        toast(t('order.codeOk'));
        if (codeInput) {
          codeInput.classList.remove('is-error');
          codeInput.value = state.code.code;
        }
      } else {
        state.code = null;
        toast(t('order.codeBad'));
        if (codeInput) {
          codeInput.classList.add('is-error');
          setTimeout(() => codeInput.classList.remove('is-error'), 900);
        }
      }
      updateTotalsUI();
    };
    if (applyBtn) applyBtn.addEventListener('click', applyCode);
    if (codeInput) {
      codeInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); applyCode(); }
      });
    }

    const syncCta = () => {
      const c = $('#orderCta');
      if (c) c.href = orderUrl();
    };
    if (target) {
      target.addEventListener('input', () => {
        state.target = target.value.trim();
        renderRecap();
        syncCta();
      });
    }
    if (note) {
      note.addEventListener('input', () => {
        state.note = note.value.trim();
        syncCta();
      });
    }
    if (paySel) paySel.addEventListener('change', () => { state.payment = paySel.value; renderRecap(); });

    const next = $('#wizNext');
    const back = $('#wizBack');
    if (next) next.addEventListener('click', () => goStep(2));
    if (back) back.addEventListener('click', () => goStep(1));
    $$('[data-wiz-step]').forEach((btn) => {
      btn.addEventListener('click', () => goStep(Number(btn.dataset.wizStep)));
    });

    const cta = $('#orderCta');
    if (cta) {
      cta.addEventListener('click', () => {
        trackLead(state.serviceId, state.planId);
        cta.href = orderUrl();
      });
    }
    $$('[data-currency]').forEach((btn) => {
      btn.addEventListener('click', () => setCurrency(btn.dataset.currency));
    });
  }

  function setCurrency(currency) {
    if (currency !== 'toman' && currency !== 'usd') return;
    state.currency = currency;
    store.set('dxs-currency', currency);
    $$('[data-currency]').forEach((b) => b.classList.toggle('is-active', b.dataset.currency === currency));
    renderServices();
    fillPlanSelect();
    updateTotalsUI();
  }

  /* ---------------------------------------------------------------- */
  /*  offers / countdown                                               */
  /* ---------------------------------------------------------------- */
  function initOffer() {
    const strip = $('#offerStrip');
    if (!strip) return;
    const offer = CFG.offer || {};
    if (!offer.enabled) { strip.hidden = true; return; }
    strip.hidden = false;

    const codeBtn = $('.code-chip', strip);
    const codeOut = $('#offerCode');
    if (offer.code) {
      if (codeOut) codeOut.textContent = offer.code;
      if (codeBtn) {
        codeBtn.dataset.copy = offer.code;
        codeBtn.dataset.copyToast = 'offer.copied';
      }
    }

    const timer = $('#offerTimer');
    const tick = () => {
      const now = new Date();
      const end = new Date(now);
      end.setHours(24, 0, 0, 0);
      let diff = Math.max(0, Math.floor((end - now) / 1000));
      const h = String(Math.floor(diff / 3600)).padStart(2, '0');
      diff %= 3600;
      const m = String(Math.floor(diff / 60)).padStart(2, '0');
      const s = String(diff % 60).padStart(2, '0');
      const txt = `${h}:${m}:${s}`;
      if (timer) timer.textContent = state.lang === 'fa' ? toFa(txt) : txt;
    };
    tick();
    setInterval(tick, 1000);
  }

  /* ---------------------------------------------------------------- */
  /*  social proof                                                     */
  /* ---------------------------------------------------------------- */
  function initProof() {
    const box = $('#socialProof');
    const txt = $('#proofText');
    const meta = $('#proofMeta');
    const close = $('#proofClose');
    if (!box || !txt || !meta) return;
    if (!CFG.socialProof || !CFG.socialProof.enabled || reduceMotion) return;
    if (store.get('dxs-proof-off') === '1') return;

    let index = Math.floor(Math.random() * 3);
    let hideTimer = null;
    let timer = null;

    const show = () => {
      const items = locale().proof || [];
      if (!items.length) return;
      const item = items[index % items.length];
      index += 1;
      const mins = Math.floor(Math.random() * 9) + 1;
      const ago = mins <= 1 ? t('proof.justNow') : `${fmtNum(mins)} ${t('proof.ago')}`;
      txt.textContent = item.item;
      meta.textContent = `${item.name} · ${item.city} · ${ago}`;
      box.hidden = false;
      box.classList.add('is-visible');
      hideTimer = setTimeout(() => box.classList.remove('is-visible'), 5200);
    };

    if (close) {
      close.addEventListener('click', () => {
        box.classList.remove('is-visible');
        store.set('dxs-proof-off', '1');
        clearTimeout(hideTimer);
        clearInterval(timer);
      });
    }

    timer = setInterval(show, CFG.socialProof.intervalMs || 16000);
    setTimeout(show, 7000);
  }

  /* ---------------------------------------------------------------- */
  /*  compare + guide                                                  */
  /* ---------------------------------------------------------------- */
  function renderCompare() {
    const box = $('#compareTable');
    if (!box) return;
    const rows = locale().compare || [];
    box.innerHTML = `
      <div class="cmp__row cmp__row--head">
        <span class="cmp__label"></span>
        <span class="cmp__us" data-label="${t('compare.us')}"><svg class="icon"><use href="#i-crown"/></svg>${t('compare.us')}</span>
        <span class="cmp__them" data-label="${t('compare.others')}">${t('compare.others')}</span>
      </div>
      ${rows
        .map(
          (r) => `
        <div class="cmp__row">
          <span class="cmp__label">${r.label}</span>
          <span class="cmp__us" data-label="${t('compare.us')}"><svg class="icon"><use href="#i-check"/></svg><span>${r.us}</span></span>
          <span class="cmp__them" data-label="${t('compare.others')}"><svg class="icon"><use href="#i-close"/></svg><span>${r.them}</span></span>
        </div>`
        )
        .join('')}`;
  }

  function renderGuide() {
    const list = $('#guideList');
    if (!list) return;
    list.innerHTML = (locale().guide || [])
      .map(
        (g, i) => `
      <li class="guide__item">
        <span class="guide__num">${fmtNum(i + 1)}</span>
        <div><b>${g.title}</b><p>${g.desc}</p></div>
        <svg class="icon guide__check"><use href="#i-check"/></svg>
      </li>`
      )
      .join('');
  }

  /* ---------------------------------------------------------------- */
  /*  steps / features / faq / reviews                                 */
  /* ---------------------------------------------------------------- */
  function renderSteps() {
    const list = $('#stepsList');
    if (!list) return;
    list.innerHTML = locale()
      .steps.map(
        (s, i) => `
        <li class="step" data-reveal data-reveal-delay="${i * 80}">
          <span class="step__num">${fmtNum(i + 1)}</span>
          <div class="step__body">
            <h3>${s.title}</h3>
            <p>${s.desc}</p>
          </div>
        </li>`
      )
      .join('');
    observeReveals(list);
  }

  function renderFeatures() {
    const grid = $('#featuresGrid');
    if (!grid) return;
    grid.innerHTML = locale()
      .features.map(
        (f, i) => `
        <article class="feature" data-reveal data-reveal-delay="${i * 60}">
          <span class="feature__icon"><svg class="icon"><use href="#i-${f.icon}"/></svg></span>
          <h3>${f.title}</h3>
          <p>${f.desc}</p>
        </article>`
      )
      .join('');
    observeReveals(grid);
  }

  function renderFaq() {
    const wrap = $('#faqList');
    if (!wrap) return;
    wrap.innerHTML = locale()
      .faq.map(
        (item, i) => `
        <details class="faq__item" data-reveal data-reveal-delay="${Math.min(i * 40, 240)}"${i === 0 ? ' open' : ''}>
          <summary class="faq__q">
            <span>${item.q}</span>
            <svg class="icon faq__chev"><use href="#i-chevron"/></svg>
          </summary>
          <div class="faq__a"><div class="faq__a-inner">${item.a}</div></div>
        </details>`
      )
      .join('');
    observeReveals(wrap);
  }

  function renderReviews() {
    const track = $('#reviewsTrack');
    const dots = $('#sliderDots');
    if (!track) return;
    track.innerHTML = locale()
      .reviews.map(
        (r) => `
        <article class="review">
          <div class="review__stars">${'<svg class="icon"><use href="#i-star"/></svg>'.repeat(r.rating || 5)}</div>
          <svg class="review__quote"><use href="#i-quote"/></svg>
          <p class="review__text">${r.text}</p>
          <footer class="review__foot">
            <span class="review__avatar">${(r.name || '?').trim().charAt(0)}</span>
            <div><b>${r.name}</b><small>${r.meta}</small></div>
          </footer>
        </article>`
      )
      .join('');

    state.slide = 0;
    updatePerView();
    if (dots) {
      const pages = Math.max(1, locale().reviews.length - state.perView + 1);
      dots.innerHTML = Array.from({ length: pages }, (_, i) => `<button type="button" class="slider__dot" data-slide="${i}" aria-label="slide ${i + 1}"></button>`).join('');
      $$('.slider__dot', dots).forEach((d) => d.addEventListener('click', () => goSlide(Number(d.dataset.slide))));
    }
    applySlide();
  }

  function updatePerView() {
    const w = window.innerWidth;
    state.perView = w < 700 ? 1 : w < 1025 ? 2 : 3;
  }

  function goSlide(i) {
    const count = locale().reviews.length;
    const max = Math.max(0, count - state.perView);
    state.slide = i < 0 ? max : i > max ? 0 : i;
    applySlide();
  }

  function applySlide() {
    const track = $('#reviewsTrack');
    if (!track) return;
    const step = 100 / state.perView;
    const direction = locale().meta.dir === 'rtl' ? 1 : -1;
    track.style.transform = `translate3d(${direction * state.slide * step}%,0,0)`;
    $$('.slider__dot').forEach((d, i) => d.classList.toggle('is-active', i === state.slide));
    track.querySelectorAll('.review').forEach((el, i) => {
      const visible = i >= state.slide && i < state.slide + state.perView;
      el.classList.toggle('is-dim', !visible);
    });
  }

  function bindSlider() {
    const prev = $('#sliderPrev');
    const next = $('#sliderNext');
    const viewport = $('#sliderViewport');
    if (prev) prev.addEventListener('click', () => goSlide(state.slide - 1));
    if (next) next.addEventListener('click', () => goSlide(state.slide + 1));

    let startX = null;
    let startY = null;
    if (viewport) {
      viewport.addEventListener('pointerdown', (e) => { startX = e.clientX; startY = e.clientY; });
      viewport.addEventListener('pointerup', (e) => {
        if (startX === null) return;
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;
        startX = null;
        if (Math.abs(dx) < 45 || Math.abs(dx) < Math.abs(dy)) return;
        const forward = locale().meta.dir === 'rtl' ? dx > 0 : dx < 0;
        goSlide(state.slide + (forward ? 1 : -1));
      });
      viewport.addEventListener('mouseenter', () => autoplay.pause());
      viewport.addEventListener('mouseleave', () => autoplay.resume());
    }

    const autoplay = {
      timer: null,
      pause() { clearInterval(this.timer); this.timer = null; },
      resume() {
        if (reduceMotion || this.timer) return;
        this.timer = setInterval(() => goSlide(state.slide + 1), 6500);
      }
    };
    autoplay.resume();
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) autoplay.pause();
      else autoplay.resume();
    });
    let resizeTimer;
    window.addEventListener('resize', () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        updatePerView();
        renderReviews();
      }, 180);
    });
  }

  /* ---------------------------------------------------------------- */
  /*  reveal / counters / visuals                                      */
  /* ---------------------------------------------------------------- */
  let revealObserver = null;

  function initReveal() {
    if (!('IntersectionObserver' in window) || reduceMotion) {
      $$('[data-reveal]').forEach((el) => el.classList.add('is-in'));
      return;
    }
    revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          const delay = Number(el.dataset.revealDelay || 0);
          setTimeout(() => el.classList.add('is-in'), delay);
          revealObserver.unobserve(el);
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -8% 0px' }
    );
    observeReveals(document);
  }

  function observeReveals(scope) {
    const nodes = $$('[data-reveal]:not(.is-in)', scope);
    if (!revealObserver) {
      nodes.forEach((n) => n.classList.add('is-in'));
      return;
    }
    nodes.forEach((n) => revealObserver.observe(n));
  }

  function initCounters() {
    const nums = $$('[data-count]');
    if (!nums.length) return;
    const suffixOf = (el) => {
      const raw = el.dataset.suffix || '';
      return state.lang === 'fa' ? toFa(raw) : raw;
    };

    if (reduceMotion || !('IntersectionObserver' in window)) {
      nums.forEach((el) => { el.textContent = fmtNum(Number(el.dataset.count)) + suffixOf(el); });
      return;
    }

    const animate = (el) => {
      const target = Number(el.dataset.count);
      const suffix = suffixOf(el);
      const dur = 1500;
      const t0 = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - t0) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = fmtNum(target * eased) + suffix;
        if (p < 1) requestAnimationFrame(step);
        else el.textContent = fmtNum(target) + suffix;
      };
      requestAnimationFrame(step);
    };

    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) { animate(e.target); io.unobserve(e.target); }
      });
    }, { threshold: 0.5 });
    nums.forEach((n) => io.observe(n));

    window.__resetCounters = () =>
      nums.forEach((n) => { n.textContent = fmtNum(Number(n.dataset.count)) + suffixOf(n); });
  }

  function initStars() {
    const canvas = $('#starsCanvas');
    if (!canvas || reduceMotion) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let w = 0, h = 0, dpr = 1, stars = [], raf = null, visible = true;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      dpr = Math.min(2, window.devicePixelRatio || 1);
      w = rect.width; h = rect.height;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.min(110, Math.round((w * h) / 17000));
      stars = Array.from({ length: count }, () => ({
        x: Math.random() * w, y: Math.random() * h,
        r: Math.random() * 1.5 + 0.35, a: Math.random() * 0.5 + 0.12,
        vx: (Math.random() - 0.5) * 0.08, vy: (Math.random() - 0.5) * 0.08,
        tw: Math.random() * Math.PI * 2
      }));
    };

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      for (const s of stars) {
        s.x += s.vx; s.y += s.vy; s.tw += 0.015;
        if (s.x < -4) s.x = w + 4;
        if (s.x > w + 4) s.x = -4;
        if (s.y < -4) s.y = h + 4;
        if (s.y > h + 4) s.y = -4;
        const alpha = s.a * (0.6 + 0.4 * Math.sin(s.tw));
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(180, 220, 255, ${alpha.toFixed(3)})`;
        ctx.fill();
      }
      raf = requestAnimationFrame(draw);
    };

    resize();
    draw();
    window.addEventListener('resize', () => {
      clearTimeout(canvas.__t);
      canvas.__t = setTimeout(resize, 200);
    });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) { visible = false; cancelAnimationFrame(raf); }
      else if (!visible) { visible = true; draw(); }
    });
  }

  function initTilt() {
    if (reduceMotion || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    const mock = $('#mock');
    if (!mock) return;
    let rect = null;
    mock.addEventListener('pointerenter', () => { rect = mock.getBoundingClientRect(); });
    mock.addEventListener('pointermove', (e) => {
      if (!rect) rect = mock.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width - 0.5;
      const py = (e.clientY - rect.top) / rect.height - 0.5;
      mock.style.transform = `perspective(1100px) rotateX(${(-py * 10).toFixed(2)}deg) rotateY(${(px * 12).toFixed(2)}deg) translateZ(0)`;
      mock.style.setProperty('--glare-x', `${((px + 0.5) * 100).toFixed(1)}%`);
      mock.style.setProperty('--glare-y', `${((py + 0.5) * 100).toFixed(1)}%`);
    });
    mock.addEventListener('pointerleave', () => { mock.style.transform = ''; rect = null; });
  }

  function initMarquee() {
    const track = $('.marquee__track');
    const group = $('[data-marquee-group]');
    if (!track || !group) return;
    const clone = group.cloneNode(true);
    clone.setAttribute('data-marquee-group', '');
    track.appendChild(clone);
  }

  function initCursorGlow() {
    if (reduceMotion || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    const glow = document.createElement('div');
    glow.className = 'cursor-glow';
    glow.setAttribute('aria-hidden', 'true');
    document.body.appendChild(glow);
    let raf = null, tx = 0, ty = 0;
    window.addEventListener('pointermove', (e) => {
      tx = e.clientX; ty = e.clientY;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        glow.style.transform = `translate3d(${tx}px, ${ty}px, 0)`;
        raf = null;
      });
    }, { passive: true });
  }

  /* ---------------------------------------------------------------- */
  /*  chrome                                                           */
  /* ---------------------------------------------------------------- */
  function applyTheme(theme) {
    state.theme = theme;
    root.dataset.theme = theme;
    store.set('dxs-theme', theme);
    const meta = $('meta[name="theme-color"]:not([media])');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#05060c' : '#f4f7ff');
  }

  function setLang(lang, opts) {
    if (!I18N[lang]) lang = 'fa';
    state.lang = lang;
    const meta = I18N[lang].meta;
    root.lang = meta.htmlLang;
    root.dir = meta.dir;
    root.dataset.lang = lang;
    store.set('dxs-lang', lang);

    if (CFG.currency === 'auto' && !store.get('dxs-currency')) {
      state.currency = lang === 'fa' ? 'toman' : 'usd';
    }

    $$('[data-lang-btn]').forEach((b) => b.classList.toggle('is-active', b.dataset.langBtn === lang));
    $$('.lang').forEach((group) => {
      group.style.setProperty('--lang-index', String(LANGS.indexOf(lang)));
    });

    applyMeta();
    applyStrings();
    renderServices();
    fillServiceSelect();
    fillPlanSelect();
    renderSteps();
    renderFeatures();
    renderCompare();
    renderGuide();
    renderReviews();
    renderFaq();
    goStep(state.step, true);
    updateTotalsUI();
    syncPageLinks();
    if (window.__resetCounters) window.__resetCounters();

    if (!opts || opts.pushUrl !== false) {
      const service = document.body.dataset.servicePage || '';
      const page = LANGS.indexOf(lang) > -1 && lang !== 'fa' && !service ? '/' + lang : '/' + lang + (service ? '/' + service : '');
      const path = page;
      try { history.replaceState({ lang }, '', path); } catch (_) {}
    }
  }

  function bindLang() {
    $$('[data-lang-btn]').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (btn.dataset.langBtn === state.lang) return;
        setLang(btn.dataset.langBtn);
      });
    });
  }

  function bindTheme() {
    const toggle = $('#themeToggle');
    if (!toggle) return;
    toggle.addEventListener('click', () => applyTheme(root.dataset.theme === 'dark' ? 'light' : 'dark'));
  }

  function bindHeader() {
    const header = $('#header');
    const progress = $('#scrollProgress');
    const toTop = $('#toTop');
    const onScroll = () => {
      const y = window.scrollY || 0;
      if (header) header.classList.toggle('is-stuck', y > 24);
      if (toTop) toTop.classList.toggle('is-visible', y > 700);
      if (progress) {
        const h = document.documentElement.scrollHeight - window.innerHeight;
        progress.style.transform = `scaleX(${h > 0 ? Math.min(1, y / h) : 0})`;
      }
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    if (toTop) toTop.addEventListener('click', () => window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' }));
  }

  function bindDrawer() {
    /* mega menu (replaces the old mobile drawer) */
    const panel = $('#megaMenu');
    const triggers = ['#burger', '#megaBtn'].map((sel) => $(sel)).filter(Boolean);
    if (!panel || !triggers.length) return;

    let lastFocus = null;
    const close = () => {
      if (panel.hidden) return;
      panel.classList.remove('is-open');
      panel.hidden = true;
      triggers.forEach((t) => t.setAttribute('aria-expanded', 'false'));
      document.body.classList.remove('is-locked');
      if (lastFocus && typeof lastFocus.focus === 'function') lastFocus.focus();
    };
    const open = () => {
      lastFocus = document.activeElement;
      panel.hidden = false;
      requestAnimationFrame(() => panel.classList.add('is-open'));
      triggers.forEach((t) => t.setAttribute('aria-expanded', 'true'));
      document.body.classList.add('is-locked');
      const first = $('[data-close-mega]', panel);
      if (first && typeof first.focus === 'function') first.focus();
    };
    const toggle = () => (panel.hidden ? open() : close());

    triggers.forEach((t) => t.addEventListener('click', toggle));
    $$('[data-close-mega]').forEach((el) => el.addEventListener('click', close));
    panel.addEventListener('click', (e) => {
      if (e.target === panel) close();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') close();
    });
    window.addEventListener('resize', () => {
      if (window.innerWidth > 1280 && !panel.hidden && !$('.mega', panel)) close();
    });
  }

  /** page links (/fa/about → /ko/about …) follow the active language */
  function syncPageLinks() {
    $$('[data-page]').forEach((a) => {
      const slug = a.dataset.page;
      a.setAttribute('href', '/' + state.lang + '/' + slug);
    });
  }

  let toastTimer = null;
  function toast(msg) {
    const el = $('#toast');
    if (!el || !msg) return;
    el.textContent = msg;
    el.classList.add('is-visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-visible'), 2400);
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise((resolve, reject) => {
      try {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        resolve();
      } catch (err) { reject(err); }
    });
  }

  function bindCopy() {
    $$('.copy-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const text = btn.dataset.copy || '@' + CFG.brand.bot;
        const msgKey = btn.dataset.copyToast || 'ui.toastCopied';
        copyText(text)
          .then(() => {
            toast(t(msgKey));
            btn.classList.add('is-success');
            setTimeout(() => btn.classList.remove('is-success'), 1200);
          })
          .catch(() => toast(t('ui.toastCopyFail')));
      });
    });
  }

  function bindShare() {
    const btn = $('#shareBtn');
    const pageUrl = location.origin + '/';
    const share = () => {
      const payload = { title: document.title, text: t('cta.title'), url: pageUrl };
      if (navigator.share) return navigator.share(payload).catch(() => {});
      return copyText(pageUrl).then(() => toast(t('qr.copied')));
    };
    if (btn) btn.addEventListener('click', share);
    $$('[data-share]').forEach((el) => el.addEventListener('click', share));
  }

  function bindModals() {
    $$('[data-modal]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const dlg = $('#modal-' + btn.dataset.modal);
        if (dlg && typeof dlg.showModal === 'function') dlg.showModal();
      });
    });
    $$('[data-close-modal]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const dlg = btn.closest('dialog');
        if (dlg) dlg.close();
      });
    });
    $$('dialog.modal').forEach((dlg) => {
      dlg.addEventListener('click', (e) => {
        const rect = dlg.getBoundingClientRect();
        const outside = e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom;
        if (outside) dlg.close();
      });
    });
  }

  function bindActiveNav() {
    const links = $$('.nav a');
    if (!links.length || !('IntersectionObserver' in window)) return;
    const map = new Map();
    links.forEach((a) => {
      const sec = document.getElementById(a.getAttribute('href').slice(1));
      if (sec) map.set(sec, a);
    });
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        const link = map.get(e.target);
        if (!link || !e.isIntersecting) return;
        links.forEach((l) => l.classList.remove('is-active'));
        link.classList.add('is-active');
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    map.forEach((_, sec) => io.observe(sec));
  }

  /* ---------------------------------------------------------------- */
  /*  lead tracking (best effort, non-personal)                        */
  /* ---------------------------------------------------------------- */
  let leadSent = 0;
  function trackLead(serviceId, planId) {
    if (leadSent >= 3) return;
    leadSent += 1;
    try {
      fetch('/api/lead', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        keepalive: true,
        body: JSON.stringify({
          lang: state.lang,
          service: serviceId || state.serviceId,
          plan: planId || state.planId,
          qty: state.qty,
          note: [state.code ? 'code:' + state.code.code : '', state.payment ? 'pay:' + state.payment : '']
            .filter(Boolean).join(' ')
        })
      }).catch(() => {});
    } catch (_) { /* ignore */ }
  }

  /* ---------------------------------------------------------------- */
  /*  service landing page (/fa/premium …)                             */
  /* ---------------------------------------------------------------- */
  function initServicePage() {
    const svcId = document.body.dataset.servicePage;
    if (!svcId) return;
    const svc = CFG.services.find((s) => s.id === svcId);
    if (!svc) return;
    state.serviceId = svc.id;
    state.planId = (svc.plans.find((p) => p.best) || svc.plans[0]).id;
    renderServices();
    fillServiceSelect();
    fillPlanSelect();
    updateTotalsUI();
    const card = $(`.svc-card[data-svc="${svc.id}"]`);
    if (card) {
      setTimeout(() => {
        scrollToEl(card, { behavior: 'auto', block: 'center' });
        card.classList.add('is-pulse');
        setTimeout(() => card.classList.remove('is-pulse'), 2400);
      }, 400);
    }
  }

  /* ---------------------------------------------------------------- */
  /*  boot                                                             */
  /* ---------------------------------------------------------------- */
  function init() {
    state.lang = LANGS.indexOf(root.dataset.lang || '') > -1 ? root.dataset.lang : (LANGS.indexOf(document.body.dataset.lang || '') > -1 ? document.body.dataset.lang : 'fa');
    state.theme = root.dataset.theme === 'light' ? 'light' : 'dark';

    const savedCurrency = store.get('dxs-currency');
    if (savedCurrency === 'toman' || savedCurrency === 'usd') state.currency = savedCurrency;
    else state.currency = CFG.currency === 'toman' || CFG.currency === 'usd' ? CFG.currency : (state.lang === 'fa' ? 'toman' : 'usd');

    const year = $('#year');
    if (year) year.textContent = new Date().getFullYear();

    initReveal();
    setLang(state.lang, { pushUrl: false });

    bindLang();
    bindTheme();
    bindHeader();
    bindDrawer();
    bindCopy();
    bindShare();
    bindModals();
    bindOrder();
    bindSlider();
    bindActiveNav();
    initCounters();
    initStars();
    initMarquee();
    initOffer();
    initProof();
    initTilt();
    initCursorGlow();
    initServicePage();

    if (!reduceMotion) {
      const orbs = $$('.orb');
      window.addEventListener('pointermove', (e) => {
        const cx = e.clientX / window.innerWidth - 0.5;
        const cy = e.clientY / window.innerHeight - 0.5;
        orbs.forEach((orb, i) => {
          const depth = (i + 1) * 9;
          orb.style.transform = `translate3d(${(cx * depth).toFixed(2)}px, ${(cy * depth).toFixed(2)}px, 0)`;
        });
      }, { passive: true });
    }

    if ('serviceWorker' in navigator && location.protocol === 'https:') {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
