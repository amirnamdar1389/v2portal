/* ==========================================================================
   DigitalXSh — site configuration  (v2.2.0)
   --------------------------------------------------------------------------
   ⚙️  همه‌چیز از همین فایل کنترل می‌شود — بدون نیاز به build یا ری‌استارت.
   ⚙️  Everything is driven by this single file — no build step, no restart.

   1) آیدی ربات / کانال را اینجا عوض کنید.
   2) قیمت‌ها به «تومان» است (عدد خالص). برای نمایش دلاری از usdRate استفاده
      می‌شود؛ کاربر می‌تواند با دکمه «تومان / دلار» واحد را عوض کند.
   3) از نسخهٔ ۲.۲.۰ فقط سه سرویس رسمی تلگرام فروخته می‌شود:
      پریمیوم · استارز · کارت ولت تلگرام (ممبر، بوست، نمبر و گروه‌عضو حذف شدند).
   4) تخفیف حجمی و کدهای تخفیف در بخش discounts قابل تنظیم است.
   ========================================================================== */

window.DXS = {
  version: '2.2.0',

  brand: {
    name: 'DigitalXSh',
    nameFa: 'دیجیتال ایکسش',
    bot: 'digitalxshagent',      // @digitalxshagent  (سفارش)
    channel: 'digitalxsh',       // @digitalxsh        (کانال اطلاع‌رسانی)
    support: 'digitalxshagent'   // پشتیبانی
  },

  /* نرخ تبدیل برای نمایش دلاری (تقریبی) */
  usdRate: 205000,

  /* نمایش قیمت: 'auto' = فارسی تومان، انگلیسی/عربی دلار */
  currency: 'auto',

  /* ── تخفیف حجمی ─────────────────────────────────────────────── */
  discounts: {
    volume: [
      { min: 3, percent: 5 },
      { min: 5, percent: 10 }
    ],
    codes: [
      { code: 'DIGITAL10', percent: 10 },
      { code: 'STARS5',    percent: 5 },
      { code: 'PREMIUM15', percent: 15 }
    ]
  },

  /* ── پیشنهاد امروز (شمارش معکوس تا نیمه‌شب) ────────────────── */
  offer: {
    enabled: true,
    code: 'DIGITAL10',
    percent: 10
  },

  /* ── اعلان‌های خرید (Social proof) ─────────────────────────── */
  socialProof: {
    enabled: true,
    intervalMs: 16000
  },

  services: [
    {
      id: 'premium',
      icon: 'crown',
      accent: 'premium',
      popular: true,
      plans: [
        { id: '3m',  toman: 3800000 },
        { id: '6m',  toman: 4950000, best: true },
        { id: '12m', toman: 9000000 }
      ]
    },
    {
      id: 'stars',
      icon: 'star',
      accent: 'stars',
      popular: true,
      live: 'stars',
      plans: [
        { id: 's100', stars: 100, toman: 200000 },
        { id: 's200', stars: 200, toman: 400000, best: true },
        { id: 's500', stars: 500, toman: 1000000 }
      ]
    },
    {
      id: 'wallet',
      icon: 'wallet',
      accent: 'wallet',
      plans: [{ id: 'card', toman: 37000 }]
    }
  ]
};
