/* ==========================================================================
   DigitalXSh — front-end app
   Vanilla JS, no dependencies, ~no layout thrash.
   ========================================================================== */
(function () {
  'use strict';

  const CFG = window.DXS;
  const I18N = window.DXS_I18N;
  const root = document.documentElement;
  const $ = (sel, ctx) => (ctx || document).querySelector(sel);
  const $$ = (sel, ctx) => Array.from((ctx || document).querySelectorAll(sel));
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const state = {
    lang: 'fa',
    theme: 'dark',
    serviceId: CFG.services[0].id,
    planId: null,
    qty: 1,
    slide: 0,
    perView: 3
  };

  /* ---------------------------------------------------------------- */
  /*  number helpers                                                   */
  /* ---------------------------------------------------------------- */
  const FA_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];

  function toFaDigits(str) {
    return String(str).replace(/\d/g, (d) => FA_DIGITS[+d]);
  }

  function fmtNum(n) {
    const group = new Intl.NumberFormat('en-US').format(Math.round(n));
    if (state.lang === 'fa') return toFaDigits(group).replace(/,/g, '٬');
    return group;
  }

  function activeLocale() {
    return (I18N[state.lang] || I18N.fa).meta;
  }

  /** Localised price string. Persian => Toman, EN/AR => approx USD + Toman in title. */
  function priceParts(toman) {
    const lang = state.lang;
    if (lang === 'fa') {
      return { main: fmtNum(toman), unit: 'تومان' };
    }
    const usd = toman / CFG.usdRate;
    const usdStr = usd >= 100 ? '$' + Math.round(usd) : '$' + usd.toFixed(usd >= 10 ? 1 : 2);
    return { main: usdStr, unit: '' };
  }

  function priceHTML(toman) {
    const p = priceParts(toman);
    return p.unit
      ? `<span class="price__num">${p.main}</span> <span class="price__unit">${p.unit}</span>`
      : `<span class="price__num">${p.main}</span> <span class="price__unit">≈</span>`;
  }

  function deepGet(obj, path) {
    return path.split('.').reduce((acc, key) => (acc && typeof acc === 'object' ? acc[key] : undefined), obj);
  }

  /** Translate a key. Falls back to a deep lookup so keys like
   *  `svc.premium.title` or `plan.stars.s500` work too. */
  function t(key) {
    const cur = I18N[state.lang] || I18N.fa;
    const fallback = I18N.fa;
    let value = cur.strings[key];
    if (value == null) value = deepGet(cur, key);
    if (value == null) value = fallback.strings[key];
    if (value == null) value = deepGet(fallback, key);
    return typeof value === 'string' ? value : '';
  }
  function locale() {
    return I18N[state.lang] || I18N.fa;
  }
  function planLabel(serviceId, planId) {
    const plans = locale().plans[serviceId] || {};
    return plans[planId] || planId;
  }
  function svcMeta(serviceId) {
    return locale().svc[serviceId] || {};
  }
  function deliveryLabel(serviceId) {
    return (locale().delivery || {})[serviceId] || '—';
  }
  function currentService() {
    return CFG.services.find((s) => s.id === state.serviceId) || CFG.services[0];
  }
  function currentPlan() {
    const svc = currentService();
    return svc.plans.find((p) => p.id === state.planId) || svc.plans[0];
  }
  function botUrl() {
    return 'https://t.me/' + CFG.brand.bot;
  }
  function orderMessage() {
    const svc = currentService();
    const plan = currentPlan();
    const total = priceParts(plan.toman * state.qty);
    const totalStr = plan.toman ? (total.unit ? total.main + ' ' + total.unit : total.main) : '—';
    return (locale().orderMessage || '')
      .replace('{service}', svcMeta(svc.id).title || svc.id)
      .replace('{plan}', planLabel(svc.id, plan.id))
      .replace('{qty}', fmtNum(state.qty))
      .replace('{total}', totalStr);
  }
  function orderUrl() {
    return botUrl() + '?text=' + encodeURIComponent(orderMessage());
  }

  /* ---------------------------------------------------------------- */
  /*  meta / SEO                                                       */
  /* ---------------------------------------------------------------- */
  const META = {
    fa: {
      title: 'دیجیتال ایکسش | خرید تلگرام پریمیوم، استارز و گرام با بهترین قیمت',
      desc: 'دیجیتال ایکسش (DigitalXSh) — خرید تلگرام پریمیوم، استارز، گرام و بوست کانال با ارزان‌ترین قیمت و تحویل آنی. گران نخرید، ارزان بخرید. سفارش از ربات @digitalxshagent',
      url: 'https://digitalxsh.com/fa',
      ogLocale: 'fa_IR'
    },
    en: {
      title: 'DigitalXSh | Telegram Premium, Stars & Gram at the best price',
      desc: 'DigitalXSh — buy Telegram Premium, Stars, Gram and channel boosts at the lowest price with instant delivery. Don’t overpay, buy for less. Order via @digitalxshagent',
      url: 'https://digitalxsh.com/en',
      ogLocale: 'en_US'
    },
    ar: {
      title: 'ديجيتال إكس ش | تيليجرام بريميوم والنجوم والجرام بأفضل سعر',
      desc: 'ديجيتال إكس ش — اشترِ تيليجرام بريميوم والنجوم والجرام وبوست القناة بأرخص سعر مع تسليم فوري. الطلب عبر @digitalxshagent',
      url: 'https://digitalxsh.com/ar',
      ogLocale: 'ar_SA'
    }
  };

  function applyMeta() {
    const m = META[state.lang] || META.fa;
    document.title = m.title;
    const setMeta = (selector, attr, value) => {
      const el = $(selector);
      if (el) el.setAttribute(attr, value);
    };
    setMeta('meta[name="description"]', 'content', m.desc);
    setMeta('meta[property="og:title"]', 'content', m.title);
    setMeta('meta[property="og:description"]', 'content', m.desc);
    setMeta('meta[property="og:locale"]', 'content', m.ogLocale);
    setMeta('meta[name="twitter:title"]', 'content', m.title);
    setMeta('meta[name="twitter:description"]', 'content', m.desc);
    setMeta('meta[property="og:url"]', 'content', m.url);
    setMeta('link[rel="canonical"]', 'href', m.url);
  }

  /* ---------------------------------------------------------------- */
  /*  translation application                                          */
  /* ---------------------------------------------------------------- */
  function applyStrings() {
    $$('[data-i18n]').forEach((el) => {
      const key = el.dataset.i18n;
      const val = t(key);
      if (val) el.innerHTML = val;
    });
    $$('[data-i18n-html]').forEach((el) => {
      const val = t(el.dataset.i18nHtml);
      if (val) el.innerHTML = val;
    });
    $$('[data-i18n-aria]').forEach((el) => {
      const val = t(el.dataset.i18nAria);
      if (val) el.setAttribute('aria-label', val);
    });
    // Telegram links keep the bot username from config
    $$('[data-telegram-link]').forEach((a) => {
      a.href = botUrl();
    });
  }

  /* ---------------------------------------------------------------- */
  /*  services                                                         */
  /* ---------------------------------------------------------------- */
  function renderServices() {
    const grid = $('#servicesGrid');
    if (!grid) return;
    grid.innerHTML = CFG.services
      .map((svc, i) => {
        const meta = svcMeta(svc.id);
        const features = (meta.f || []).map((f) => `<li><svg class="icon"><use href="#i-check"/></svg><span>${f}</span></li>`).join('');
        const rows = svc.plans
          .map(
            (p) => `
            <div class="plan-row${p.best ? ' plan-row--best' : ''}">
              <span class="plan-row__name">${planLabel(svc.id, p.id)}</span>
              <span class="plan-row__price">${priceHTML(p.toman)}</span>
            </div>`
          )
          .join('');

        return `
        <article class="svc-card svc-card--${svc.accent}" data-reveal data-reveal-delay="${i * 60}">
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
        trackLead(id);
        e.currentTarget.href = botUrl() + '?text=' + encodeURIComponent(buildMessage(id));
      });
    });
    observeReveals(grid);
  }

  function buildMessage(serviceId) {
    const svc = CFG.services.find((s) => s.id === serviceId) || CFG.services[0];
    const plan = svc.plans.find((p) => p.best) || svc.plans[0];
    const total = priceParts(plan.toman);
    return (locale().orderMessage || '')
      .replace('{service}', svcMeta(svc.id).title || svc.id)
      .replace('{plan}', planLabel(svc.id, plan.id))
      .replace('{qty}', fmtNum(1))
      .replace('{total}', total.unit ? total.main + ' ' + total.unit : total.main);
  }

  /* ---------------------------------------------------------------- */
  /*  order builder                                                    */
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
        const price = priceParts(p.toman);
        const priceStr = price.unit ? price.main + ' ' + price.unit : price.main;
        return `<option value="${p.id}">${planLabel(svc.id, p.id)} — ${priceStr}</option>`;
      })
      .join('');
    sel.value = state.planId;
  }

  function updateOrderTotal() {
    const plan = currentPlan();
    const totalEl = $('#orderTotal');
    const deliveryEl = $('#orderDelivery');
    const cta = $('#orderCta');
    const total = plan.toman * state.qty;
    const p = priceParts(total);
    if (totalEl) totalEl.innerHTML = p.unit ? `${p.main} <small>${p.unit}</small>` : p.main;
    if (deliveryEl) deliveryEl.textContent = deliveryLabel(currentService().id);
    if (cta) cta.href = orderUrl();
  }

  function bindOrderForm() {
    const svcSel = $('#svcSelect');
    const planSel = $('#planSelect');
    const qtyInput = $('#qtyInput');

    if (svcSel) {
      svcSel.addEventListener('change', () => {
        state.serviceId = svcSel.value;
        state.planId = null;
        fillPlanSelect();
        updateOrderTotal();
      });
    }
    if (planSel) {
      planSel.addEventListener('change', () => {
        state.planId = planSel.value;
        updateOrderTotal();
      });
    }
    $$('[data-qty]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const delta = Number(btn.dataset.qty);
        state.qty = Math.min(99, Math.max(1, state.qty + delta));
        if (qtyInput) qtyInput.value = state.qty;
        updateOrderTotal();
      });
    });
    if (qtyInput) {
      qtyInput.addEventListener('input', () => {
        const v = Math.min(99, Math.max(1, Number(qtyInput.value) || 1));
        state.qty = v;
        updateOrderTotal();
      });
      qtyInput.addEventListener('blur', () => {
        qtyInput.value = state.qty;
      });
    }
    const cta = $('#orderCta');
    if (cta) {
      cta.addEventListener('click', () => {
        trackLead(state.serviceId, state.planId);
        cta.href = orderUrl();
      });
    }
  }

  /* Sends a lightweight, non-personal signal to the server log (best effort). */
  let leadSent = 0;
  function trackLead(serviceId, planId) {
    if (leadSent >= 3) return;
    leadSent += 1;
    try {
      fetch('/api/lead', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        keepalive: true,
        body: JSON.stringify({ lang: state.lang, service: serviceId || state.serviceId, plan: planId || state.planId, qty: state.qty })
      }).catch(() => {});
    } catch (_) { /* ignore */ }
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
    // LTR: the track shifts left (negative). RTL: items flow right-to-left, so it shifts right.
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

    // swipe
    let startX = null;
    let startY = null;
    if (viewport) {
      viewport.addEventListener('pointerdown', (e) => {
        startX = e.clientX;
        startY = e.clientY;
      });
      viewport.addEventListener('pointerup', (e) => {
        if (startX === null) return;
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;
        startX = null;
        if (Math.abs(dx) < 45 || Math.abs(dx) < Math.abs(dy)) return;
        const forward = state.lang === 'en' ? dx < 0 : dx > 0;
        goSlide(state.slide + (forward ? 1 : -1));
      });
      viewport.addEventListener('mouseenter', () => { autoplay.pause(); });
      viewport.addEventListener('mouseleave', () => { autoplay.resume(); });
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
  /*  reveal on scroll + counters                                      */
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
    const setFinal = (el) => {
      const target = Number(el.dataset.count);
      el.textContent = fmtNum(target) + (el.dataset.suffix && state.lang === 'fa' ? el.dataset.suffix.replace('+', '+') : el.dataset.suffix || '');
    };

    if (reduceMotion || !('IntersectionObserver' in window)) {
      nums.forEach(setFinal);
      return;
    }

    const animate = (el) => {
      const target = Number(el.dataset.count);
      const rawSuffix = el.dataset.suffix || '';
      const suffix = state.lang === 'fa' ? toFaDigits(rawSuffix) : rawSuffix;
      const dur = 1500;
      const t0 = performance.now();
      const tick = (now) => {
        const p = Math.min(1, (now - t0) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = fmtNum(target * eased) + suffix;
        if (p < 1) requestAnimationFrame(tick);
        else el.textContent = fmtNum(target) + suffix;
      };
      requestAnimationFrame(tick);
    };

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            animate(e.target);
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.5 }
    );
    nums.forEach((n) => io.observe(n));

    // keep counters correct after a language switch
    window.__resetCounters = () =>
      nums.forEach((n) => {
        const raw = n.dataset.suffix || '';
        n.textContent = fmtNum(Number(n.dataset.count)) + (state.lang === 'fa' ? toFaDigits(raw) : raw);
      });
  }

  /* ---------------------------------------------------------------- */
  /*  theme + language                                                 */
  /* ---------------------------------------------------------------- */
  function applyTheme(theme) {
    state.theme = theme;
    root.dataset.theme = theme;
    try { localStorage.setItem('dxs-theme', theme); } catch (_) {}
    const meta = $('meta[name="theme-color"]:not([media])') || $('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#05060c' : '#f4f7ff');
  }

  function setLang(lang, opts) {
    if (!I18N[lang]) lang = 'fa';
    state.lang = lang;
    const meta = I18N[lang].meta;
    root.lang = meta.htmlLang;
    root.dir = meta.dir;
    root.dataset.lang = lang;
    try { localStorage.setItem('dxs-lang', lang); } catch (_) {}

    $$('[data-lang-btn]').forEach((b) => b.classList.toggle('is-active', b.dataset.langBtn === lang));
    $$('.lang').forEach((group) => {
      const idx = ['fa', 'en', 'ar'].indexOf(lang);
      group.style.setProperty('--lang-index', String(idx));
    });

    applyMeta();
    applyStrings();
    renderServices();
    fillServiceSelect();
    fillPlanSelect();
    updateOrderTotal();
    renderSteps();
    renderFeatures();
    renderReviews();
    renderFaq();
    if (window.__resetCounters) window.__resetCounters();

    if (!opts || opts.pushUrl !== false) {
      const path = lang === 'fa' ? '/fa' : '/' + lang;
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

  /* ---------------------------------------------------------------- */
  /*  UI chrome                                                        */
  /* ---------------------------------------------------------------- */
  function bindTheme() {
    const toggle = $('#themeToggle');
    if (toggle) {
      toggle.addEventListener('click', () => {
        applyTheme(root.dataset.theme === 'dark' ? 'light' : 'dark');
      });
    }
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

    if (toTop) {
      toTop.addEventListener('click', () => {
        window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
      });
    }
  }

  function bindDrawer() {
    const burger = $('#burger');
    const menu = $('#mobileMenu');
    const scrim = $('#drawerScrim');
    if (!burger || !menu) return;

    const close = () => {
      menu.hidden = true;
      if (scrim) scrim.hidden = true;
      burger.setAttribute('aria-expanded', 'false');
      document.body.classList.remove('is-locked');
    };
    const open = () => {
      menu.hidden = false;
      if (scrim) scrim.hidden = false;
      burger.setAttribute('aria-expanded', 'true');
      document.body.classList.add('is-locked');
    };
    burger.addEventListener('click', () => (menu.hidden ? open() : close()));
    if (scrim) scrim.addEventListener('click', close);
    $$('a', menu).forEach((a) => a.addEventListener('click', close));
    window.addEventListener('resize', () => { if (window.innerWidth > 940) close(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  }

  function toast(msg) {
    const el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('is-visible');
    clearTimeout(el.__timer);
    el.__timer = setTimeout(() => el.classList.remove('is-visible'), 2400);
  }

  function bindCopy() {
    $$('.copy-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const text = btn.dataset.copy || '@' + CFG.brand.bot;
        try {
          if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(text);
          } else {
            const ta = document.createElement('textarea');
            ta.value = text;
            ta.style.position = 'fixed';
            ta.style.opacity = '0';
            document.body.appendChild(ta);
            ta.select();
            document.execCommand('copy');
            document.body.removeChild(ta);
          }
          toast(t('ui.toastCopied'));
          btn.classList.add('is-success');
          setTimeout(() => btn.classList.remove('is-success'), 1200);
        } catch (_) {
          toast(t('ui.toastCopyFail'));
        }
      });
    });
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
      const id = a.getAttribute('href').slice(1);
      const sec = document.getElementById(id);
      if (sec) map.set(sec, a);
    });
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          const link = map.get(e.target);
          if (!link) return;
          if (e.isIntersecting) {
            links.forEach((l) => l.classList.remove('is-active'));
            link.classList.add('is-active');
          }
        });
      },
      { rootMargin: '-45% 0px -50% 0px' }
    );
    map.forEach((_, sec) => io.observe(sec));
  }

  /* ---------------------------------------------------------------- */
  /*  visuals: stars canvas, tilt, counters                            */
  /* ---------------------------------------------------------------- */
  function initStars() {
    const canvas = $('#starsCanvas');
    if (!canvas || reduceMotion) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let w = 0;
    let h = 0;
    let dpr = 1;
    let stars = [];
    let raf = null;
    let visible = true;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      dpr = Math.min(2, window.devicePixelRatio || 1);
      w = rect.width;
      h = rect.height;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.min(120, Math.round((w * h) / 16000));
      stars = Array.from({ length: count }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        r: Math.random() * 1.5 + 0.35,
        a: Math.random() * 0.5 + 0.12,
        vx: (Math.random() - 0.5) * 0.08,
        vy: (Math.random() - 0.5) * 0.08,
        tw: Math.random() * Math.PI * 2
      }));
    };

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      for (const s of stars) {
        s.x += s.vx;
        s.y += s.vy;
        s.tw += 0.015;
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
      if (document.hidden) {
        visible = false;
        cancelAnimationFrame(raf);
      } else if (!visible) {
        visible = true;
        draw();
      }
    });
  }

  function initTilt() {
    if (reduceMotion || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    const mock = $('#mock');
    if (!mock) return;
    let rect = null;
    mock.addEventListener('pointerenter', () => {
      rect = mock.getBoundingClientRect();
    });
    mock.addEventListener('pointermove', (e) => {
      if (!rect) rect = mock.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width - 0.5;
      const py = (e.clientY - rect.top) / rect.height - 0.5;
      const rx = (-py * 10).toFixed(2);
      const ry = (px * 12).toFixed(2);
      mock.style.transform = `perspective(1100px) rotateX(${rx}deg) rotateY(${ry}deg) translateZ(0)`;
      mock.style.setProperty('--glare-x', `${((px + 0.5) * 100).toFixed(1)}%`);
      mock.style.setProperty('--glare-y', `${((py + 0.5) * 100).toFixed(1)}%`);
    });
    mock.addEventListener('pointerleave', () => {
      mock.style.transform = '';
      rect = null;
    });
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
    let raf = null;
    let tx = 0;
    let ty = 0;
    window.addEventListener('pointermove', (e) => {
      tx = e.clientX;
      ty = e.clientY;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        glow.style.transform = `translate3d(${tx}px, ${ty}px, 0)`;
        raf = null;
      });
    }, { passive: true });
  }

  /* ---------------------------------------------------------------- */
  /*  boot                                                             */
  /* ---------------------------------------------------------------- */
  function init() {
    state.lang = /^(fa|en|ar)$/.test(root.dataset.lang || '') ? root.dataset.lang : 'fa';
    state.theme = root.dataset.theme === 'light' ? 'light' : 'dark';

    const year = $('#year');
    if (year) year.textContent = new Date().getFullYear();

    initReveal();
    setLang(state.lang, { pushUrl: false });
    bindLang();
    bindTheme();
    bindHeader();
    bindDrawer();
    bindCopy();
    bindModals();
    bindOrderForm();
    bindSlider();
    bindActiveNav();
    initCounters();
    initStars();
    initMarquee();
    initTilt();
    initCursorGlow();

    // subtle parallax on the hero orbs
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

    // PWA
    if ('serviceWorker' in navigator && location.protocol === 'https:') {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
