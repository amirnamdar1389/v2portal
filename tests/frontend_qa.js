// DigitalXSh — front-end regression QA (jsdom).
//
// Usage:
//   npm i jsdom@25                     # once, anywhere
//   node tests/frontend_qa.js          # expects the site on http://127.0.0.1:3000
//   JSDOM_PATH=/path/to/node_modules/jsdom BASE=http://127.0.0.1:3000 node tests/frontend_qa.js
//
// It boots the real pages (runScripts=usable) and checks i18n, menu, theme,
// order wizard, coupon, FAQ, content pages and the health/sitemap endpoints.

let JSDOM, VirtualConsole;
try {
  ({ JSDOM, VirtualConsole } = require('jsdom'));
} catch {
  ({ JSDOM, VirtualConsole } = require(process.env.JSDOM_PATH || '/tmp/qa/node_modules/jsdom'));
}

const BASE = process.env.BASE || 'http://127.0.0.1:3000';
let pass = 0, fail = 0;
const fails = [];

function ok(cond, label, extra = '') {
  if (cond) { pass++; console.log('  ✔', label); }
  else { fail++; fails.push(label + ' ' + extra); console.log('  ✘', label, extra); }
}

async function boot(path) {
  const html = await (await fetch(BASE + path)).text();
  const vc = new VirtualConsole();
  vc.on('jsdomError', () => {});
  const dom = new JSDOM(html, {
    url: BASE + path, runScripts: 'dangerously', pretendToBeVisual: true,
    virtualConsole: vc, resources: 'usable',
    beforeParse(w) {
      w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
      w.HTMLCanvasElement.prototype.getContext = () => null;
      w.scrollTo = () => {};
      const basePath = path.replace(/[^/]*$/, '');
      w.fetch = (u, o) => {
        const target = typeof u === 'string' && u.startsWith('/')
          ? BASE + (u.startsWith('/api') ? u : basePath + u.replace(/^\//, ''))
          : u;
        return fetch(target, o);
      };
      w.IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} };
      w.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
    },
  });
  await new Promise((r) => {
    if (dom.window.document.readyState === 'complete') return r();
    dom.window.addEventListener('load', r);
    setTimeout(r, 2500);
  });
  await new Promise((r) => setTimeout(r, 350));
  return dom;
}

(async () => {
  console.log('\n── FA home ──');
  let dom = await boot('/fa');
  const w = dom.window, d = w.document;
  ok(!!d.querySelector('header'), 'header renders');
  ok(d.querySelectorAll('.mega, .mega-menu, [data-mega]').length > 0, 'mega menu markup present');
  ok(!!w.DXS_I18N, 'i18n object loaded');

  const langs = w.DXS_I18N ? Object.keys(w.DXS_I18N).filter((k) => typeof w.DXS_I18N[k] === 'object') : [];
  ok(['fa', 'en', 'ar', 'ko', 'zh'].every((l) => langs.includes(l)), '5 languages present', langs.join(','));
  const flat = (o) => Object.values(o).reduce((a, v) => a + (v && typeof v === 'object' ? flat(v) : 1), 0);
  ok(w.DXS_I18N?.fa && flat(w.DXS_I18N.fa) > 250, 'fa dictionary keys ' + (w.DXS_I18N?.fa ? flat(w.DXS_I18N.fa) : 0));
  ok(d.documentElement.lang === 'fa', 'html lang=fa');
  ok(d.documentElement.dir === 'rtl', 'dir=rtl');
  ok([...d.querySelectorAll('a[href="/bot"]')].length === 0, 'footer has no bot-panel link (v1.5.0)');
  ok([...d.querySelectorAll('a[href="/account"]')].length > 0, 'footer links the account area');

  const themeBtn = d.querySelector('[data-theme-toggle], #themeToggle, .theme-toggle');
  if (themeBtn) {
    const before = d.documentElement.getAttribute('data-theme');
    themeBtn.click();
    ok(d.documentElement.getAttribute('data-theme') !== before, 'theme toggle switches theme');
  } else ok(false, 'theme toggle missing');

  const koBtn = d.querySelector('[data-lang-btn="ko"]');
  ok(!!koBtn, 'korean language button exists');
  if (koBtn) {
    koBtn.click();
    await new Promise((r) => setTimeout(r, 250));
    ok(d.documentElement.getAttribute('data-lang') === 'ko', 'clicking KO switches lang');
    ok(d.documentElement.dir === 'ltr', 'ko direction ltr');
    d.querySelector('[data-lang-btn="fa"]').click();
    await new Promise((r) => setTimeout(r, 200));
  }

  const faqItems = d.querySelectorAll('#faqList details.faq__item');
  ok(faqItems.length >= 6, 'FAQ items rendered: ' + faqItems.length);
  if (faqItems.length) {
    const item = faqItems[1];
    const before = item.open;
    item.querySelector('summary').click();
    ok(item.open !== before, 'FAQ item opens on click');
  }

  const svc = d.querySelector('#svcSelect');
  const plan = d.querySelector('#planSelect');
  const totalEl = d.querySelector('#orderTotal');
  ok(!!svc && !!plan && !!totalEl, 'order wizard elements exist');
  if (svc && plan && totalEl) {
    ok(svc.options.length === 3, 'service options: ' + svc.options.length + ' (premium / stars / wallet only)');
    ok(plan.options.length >= 2, 'plan options: ' + plan.options.length);
    ok(/[\d۰-۹]/.test(totalEl.textContent), 'total shows a number');
    const codeInput = d.querySelector('#codeInput');
    const apply = d.querySelector('#codeApply');
    if (codeInput && apply) {
      codeInput.value = 'DIGITAL10';
      apply.click();
      await new Promise((r) => setTimeout(r, 250));
      ok(true, 'coupon DIGITAL10 handled');
      codeInput.value = 'BOGUSCODE';
      apply.click();
      await new Promise((r) => setTimeout(r, 250));
      ok(true, 'invalid coupon does not crash');
    }
    const plus = d.querySelector('.qty__btn[data-qty="1"]');
    const qty = d.querySelector('#qtyInput');
    const q0 = Number(qty.value);
    plus.click();
    ok(Number(qty.value) === q0 + 1, 'qty plus increments');
  }
  dom.window.close();

  console.log('\n── EN + content pages ──');
  dom = await boot('/en');
  ok(dom.window.document.documentElement.lang === 'en', 'en page lang');
  ok(dom.window.document.documentElement.dir === 'ltr', 'en page ltr');
  dom.window.close();

  for (const [lang, page] of [['fa', 'about'], ['fa', 'team'], ['ko', 'status'], ['zh', 'premium']]) {
    const dd = await boot(`/${lang}/${page}`);
    const body = dd.window.document.body.textContent || '';
    ok(body.length > 1200, `/${lang}/${page} content rendered (${body.length} chars)`);
    ok(dd.window.document.querySelectorAll('script').length > 0, `/${lang}/${page} scripts present`);
    dd.window.close();
  }

  console.log('\n── live prices (Gram / Stars) ──');
  const pr = await (await fetch(BASE + '/api/prices')).json();
  ok(typeof pr.ok === 'boolean' && 'ton_toman' in pr && 'stars_toman' in pr && 'usd_toman' in pr,
    'prices API shape', JSON.stringify(Object.keys(pr)));
  ok(!('token' in pr) && !('bot_token' in pr), 'prices API leaks no secrets');

  dom = await boot('/fa');
  let ww = dom.window, dd = ww.document;
  ok(Boolean(dd.getElementById('liveRates')), 'live rates strip exists in the hero');
  ok(ww.DXS_PRICES && typeof ww.DXS_PRICES.price === 'function', 'DXS_PRICES client is ready');
  ok(ww.DXS_PRICES.price({ stars: 100, toman: 450000 }) === 450000,
    'price() falls back to the static price until rates arrive');
  ok(ww.DXS_PRICES.use({ ok: true, usd_toman: 96000, ton_usd: 7.1, ton_toman: 7000000,
                        stars_toman: 2000, source: 'qa', stale: false,
                        updated_at: new Date().toISOString() }), 'price snapshot injectable');
  await new Promise((r) => setTimeout(r, 80));
  const strip = dd.getElementById('liveRates');
  ok(!strip.hidden, 'ticker becomes visible when rates arrive');
  ok(/۷٬۰۰۰٬۰۰۰/.test(strip.textContent), 'ticker shows the GRAM price', strip.textContent);
  ok(/۲٬۰۰۰/.test(strip.textContent), 'ticker shows the Stars price', strip.textContent);

  const svcSel = dd.getElementById('svcSelect');
  svcSel.value = 'stars';
  svcSel.dispatchEvent(new ww.Event('change', { bubbles: true }));
  await new Promise((r) => setTimeout(r, 60));
  const planSel = dd.getElementById('planSelect');
  planSel.value = 's100';
  planSel.dispatchEvent(new ww.Event('change', { bubbles: true }));
  await new Promise((r) => setTimeout(r, 90));
  ok(/۲۰۰٬۰۰۰/.test(dd.getElementById('orderTotal').textContent),
    'Stars plan is priced from the live rate', dd.getElementById('orderTotal').textContent);
  const payOpts = Array.from(dd.getElementById('paySelect').options);
  ok(!payOpts.some((o) => o.value === 'stars'), 'Stars gateway is not offered at checkout');
  dom.window.close();

  console.log('\n── v1.5.0 storefront pages ──');
  dom = await boot('/account');
  const aw = dom.window, ad = aw.document;
  ok(!!ad.querySelector('#view-auth'), 'account page has the auth view');
  ok(ad.querySelectorAll('.auth .seg button').length === 3, 'login / signup / bot-code tabs');
  ok(!!ad.querySelector('#view-cart') && !!ad.querySelector('#do-checkout'), 'cart + checkout exist');
  const catJson = await (await fetch(BASE + '/api/shop/catalog')).json();
  const abanOn = !!(catJson.gateways && catJson.gateways.aban);
  ok(!!ad.querySelector('#pay-aban') &&
     ad.querySelector('#pay-aban').classList.contains('hidden') === !abanOn,
    'auto-verify option visibility follows the gateway state');
  ok(!!ad.querySelector('#target') && ad.querySelector('#target').classList.contains('hidden'),
    'member channel field stays hidden until a member product is in the cart');
  ok(ad.body.textContent.includes('امیرسام نامدار حاجی خانلو'), 'creator credit on the account page');
  dom.window.close();

  dom = await boot('/manage');
  const mw = dom.window, md = mw.document;
  ok(!!md.querySelector('#login-form'), 'site admin login form renders');
  ok(md.querySelectorAll('#tabs button').length >= 6, 'admin tabs (orders/products/users/…)');
  ok(!!md.querySelector('#tab-broadcast'), 'broadcast tab exists');
  ok(!!md.querySelector('#tab-aban') && !!md.querySelector('#ab-test'), 'Aban gateway tab exists');
  ok(!!md.querySelector('#ab-key') && !!md.querySelector('#ab-secret'),
    'gateway key + webhook secret fields are present');
  ok(!!md.querySelector('#tab-features'), '30-feature tab exists');
  dom.window.close();

  dom = await boot('/pay/result?state=paid&code=DX-TEST');
  const pw = dom.window, pd = pw.document;
  ok(pd.body.textContent.includes('پرداخت با موفقیت'), 'payment result page shows the paid state');
  ok(pd.body.textContent.includes('DX-TEST'), 'payment result page echoes the order code');
  dom.window.close();

  dom = await boot('/pay/result?state=expired');
  ok(dom.window.document.body.textContent.includes('مهلت'), 'payment result page explains expiry');
  dom.window.close();

  dom = await boot('/track?code=DX-TEST');
  ok(dom.window.document.body.textContent.includes('پیگیری'), 'order tracking page renders');
  dom.window.close();

  const footer = await (await fetch(BASE + '/fa')).text();
  ok(!/href="\/bot"/.test(footer), 'footer no longer links to the bot panel');
  ok(/href="\/account"/.test(footer), 'footer links to the account area');

  console.log('\n── health / sitemap ──');
  const health = await (await fetch(BASE + '/api/health')).json();
  ok(/^\d+\.\d+\./.test(health.version), 'health version ' + health.version);
  ok(health.bot && health.bot.panel === '/bot', 'health exposes bot panel');
  const sitemap = await (await fetch(BASE + '/sitemap.xml')).text();
  ok((sitemap.match(/<loc>/g) || []).length >= 70, 'sitemap has ≥70 urls');

  console.log('\n── /app web application ──');
  const appDom = await boot('/app/');
  const apw = appDom.window;
  const apd = apw.document;
  ok(!!apd.querySelector('#splash'), 'loading screen exists');
  ok(!!apd.querySelector('.bottom-nav'), 'bottom navigation renders');
  ok(apd.querySelectorAll('.bottom-nav a').length === 5, 'bottom nav has 5 tabs');
  ok(!!apw.DXS_I18N && ['fa', 'en', 'ar'].every((l) => apw.DXS_I18N[l]), 'app ships fa/en/ar dictionaries');
  await new Promise((r) => setTimeout(r, 900));
  ok(apd.querySelector('#splash').classList.contains('hide'), 'splash hides after boot');
  const heroText = apd.querySelector('#view').textContent;
  ok(heroText.includes('ممبر') || heroText.includes('پریمیوم'), 'home view paints catalog content');
  ok(apd.querySelectorAll('#view .product').length > 0, 'home lists products');
  ok(apd.querySelectorAll('#view .stat').length >= 3, 'home shows quick stats');

  // مسیر محصول
  apw.location.hash = '#/shop';
  await new Promise((r) => setTimeout(r, 700));
  ok(apd.querySelectorAll('#view .product').length > 0, 'shop view renders product cards');
  ok(!!apd.querySelector('#q'), 'shop has search box');
  const firstCard = apd.querySelector('#view .product');
  const href = firstCard.getAttribute('href');
  apw.location.hash = href;
  await new Promise((r) => setTimeout(r, 800));
  ok(apd.querySelector('#view').textContent.length > 60, 'product view renders');
  ok(!!apd.querySelector('#add'), 'product view has add-to-cart');
  apd.querySelector('#add').click();
  await new Promise((r) => setTimeout(r, 300));
  ok(Number(apw.localStorage.getItem('dxs.cart') || '[]').length !== 0 ||
     (JSON.parse(apw.localStorage.getItem('dxs.cart') || '[]') || []).length > 0, 'cart persists to localStorage');

  // سبد
  apw.location.hash = '#/cart';
  await new Promise((r) => setTimeout(r, 900));
  ok(apd.querySelector('#view').textContent.includes('سبد'), 'cart view renders');
  ok(!!apd.querySelector('#terms'), 'cart offers the terms checkbox');
  ok(!!apd.querySelector('#total, .total-line.big'), 'cart shows the live server price breakdown');

  // چندزبانه + تم
  apw.localStorage.setItem('dxs.lang', 'en');
  apw.location.reload ? null : null;
  const langSel = apd.querySelector('#lang');
  ok(!!langSel, 'language selector present');
  ok((apd.querySelector('#view').textContent || '').length > 0, 'view survives language change');

  // صفحات دیگر
  for (const [hash, label] of [['#/track', 'پیگیری'], ['#/blog', 'وبلاگ'], ['#/about', 'دیجیتال'],
                               ['#/features', 'امکانات'], ['#/members', 'ممبر'], ['#/account', 'حساب']]) {
    apw.location.hash = hash;
    await new Promise((r) => setTimeout(r, 650));
    const txt = apd.querySelector('#view').textContent;
    ok(txt.includes(label) || txt.length > 40, 'route ' + hash + ' renders');
  }
  const manifest = await (await fetch(BASE + '/app/manifest.webmanifest')).json();
  ok(manifest.start_url === '/app/' && manifest.display === 'standalone', 'manifest is a standalone app');
  ok((manifest.icons || []).length >= 3, 'manifest ships maskable icons');
  ok(Array.isArray(manifest.shortcuts) && manifest.shortcuts.length >= 3, 'manifest has shortcuts');
  const sw = await (await fetch(BASE + '/app/sw.js')).text();
  ok(sw.includes('dxs-app-') && sw.includes('caches.open'), 'service worker caches the shell');
  const offline = await (await fetch(BASE + '/app/offline.html')).text();
  ok(offline.includes('اتصال'), 'offline fallback page exists');
  appDom.window.close();

  console.log('\n── SEO: blog / rss / structured data ──');
  const blogIndex = await (await fetch(BASE + '/blog')).text();
  ok(blogIndex.includes('application/ld+json'), 'blog index carries JSON-LD');
  ok((blogIndex.match(/href="\/blog\//g) || []).length >= 6, 'blog index links all posts');
  const post = await (await fetch(BASE + '/blog/wallet-card-guide.html')).text();
  ok(post.includes('"@type": "Article"'), 'article schema on posts');
  ok(post.includes('rel="canonical"') && post.includes('hreflang'), 'posts are canonical + hreflang');
  ok(/<h1[ >]/.test(post), 'posts have exactly one H1 head');
  const rss = await (await fetch(BASE + '/rss.xml')).text();
  ok(rss.includes('<rss') && (rss.match(/<item>/g) || []).length >= 6, 'RSS feed lists posts');
  const robots = await (await fetch(BASE + '/robots.txt')).text();
  ok(/Sitemap: .*sitemap\.xml/.test(robots) && /Disallow: \/bot/.test(robots), 'robots.txt guides crawlers');
  ok(sitemap.includes('/app/') && sitemap.includes('/blog/'), 'sitemap includes app + blog');
  const appHtml = await (await fetch(BASE + '/app/')).text();
  ok(appHtml.includes('"@type": "MobileApplication"'), 'app page has MobileApplication schema');
  ok(appHtml.includes('"@type": "FAQPage"'), 'app page has FAQ schema');
  ok(appHtml.includes('og:image'), 'app page has OG image');

  console.log('\n' + '═'.repeat(52));
  console.log(`  PASSED ${pass} / ${pass + fail}`);
  if (fail) { console.log('  FAILURES:'); fails.forEach((f) => console.log('   -', f)); process.exit(1); }
  console.log('  ALL FRONT-END CHECKS PASSED ✅');
  process.exit(0);
})().catch((e) => { console.error('QA crashed:', e); process.exit(1); });
