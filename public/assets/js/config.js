/* ==========================================================================
   DigitalXSh — site configuration
   --------------------------------------------------------------------------
   ⚙️  همه‌چیز از همین فایل کنترل می‌شود — بدون نیاز به build یا ری‌استارت.
   ⚙️  Everything is driven by this single file — no build step, no restart.

   1) آیدی ربات / کانال را اینجا عوض کنید.
   2) قیمت‌ها به «تومان» است (عدد خالص). برای نسخه انگلیسی/عربی به‌صورت
      خودکار بر اساس usdRate به دلار تقریبی تبدیل می‌شود.
   3) برای افزودن سرویس جدید، یک آبجکت به آرایه services اضافه کنید و متن‌های
      آن را در assets/js/i18n.js تحت کلید svc.<id> و plan.<id>.<planId> بنویسید.
   ========================================================================== */

window.DXS = {
  version: '1.0.0',

  brand: {
    name: 'DigitalXSh',
    nameFa: 'دیجیتال ایکسش',
    bot: 'digitalxshagent',      // @digitalxshagent  (سفارش)
    channel: 'digitalxsh',       // @digitalxsh        (کانال اطلاع‌رسانی)
    support: 'digitalxshagent'   // پشتیبانی
  },

  /* نرخ تقریبی دلار برای نمایش قیمت در نسخه انگلیسی/عربی */
  usdRate: 118000,

  services: [
    {
      id: 'premium',
      icon: 'crown',
      accent: 'premium',
      popular: true,
      hit: 'hero.premiumBadge',
      plans: [
        { id: '3m',  toman: 690000 },
        { id: '6m',  toman: 1150000, best: true },
        { id: '12m', toman: 1990000 }
      ]
    },
    {
      id: 'stars',
      icon: 'star',
      accent: 'stars',
      popular: true,
      plans: [
        { id: 's50',   toman: 129000 },
        { id: 's100',  toman: 249000 },
        { id: 's250',  toman: 599000 },
        { id: 's500',  toman: 1150000, best: true },
        { id: 's1000', toman: 2250000 }
      ]
    },
    {
      id: 'gifts',
      icon: 'gift',
      accent: 'gift',
      plans: [
        { id: 'gStarter', toman: 99000 },
        { id: 'gPro',     toman: 249000, best: true },
        { id: 'gNft',     toman: 690000 }
      ]
    },
    {
      id: 'boost',
      icon: 'boost',
      accent: 'boost',
      plans: [
        { id: 'b1',  toman: 189000 },
        { id: 'b5',  toman: 880000, best: true },
        { id: 'b10', toman: 1650000 }
      ]
    },
    {
      id: 'number',
      icon: 'phone',
      accent: 'number',
      plans: [
        { id: 'nFa', toman: 390000 },
        { id: 'nIntl', toman: 590000, best: true }
      ]
    },
    {
      id: 'members',
      icon: 'users',
      accent: 'members',
      plans: [
        { id: 'm1k',  toman: 180000 },
        { id: 'm5k',  toman: 790000, best: true },
        { id: 'm10k', toman: 1390000 }
      ]
    }
  ]
};
