/* ==========================================================================
   DigitalXSh — i18n  (fa / en / ar)
   --------------------------------------------------------------------------
   All copy lives here. Edit a string once and it updates everywhere.
   Prices live in config.js, not here.
   ========================================================================== */

(function () {
  'use strict';

  const fa = {
    meta: { code: 'fa', label: 'فارسی', dir: 'rtl', htmlLang: 'fa', locale: 'fa-IR' },
    strings: {
      'a11y.skip': 'پرش به محتوای اصلی',
      'brand.fa': 'دیجیتال ایکسش',

      'nav.home': 'خانه',
      'nav.services': 'خدمات',
      'nav.order': 'سفارش سریع',
      'nav.how': 'نحوه خرید',
      'nav.reviews': 'نظرات',
      'nav.faq': 'سؤالات',
      'nav.contact': 'تماس',

      'cta.buy': 'خرید از ربات',
      'cta.copy': 'کپی آیدی ربات',
      'cta.copyShort': 'کپی',
      'cta.pill': 'همین حالا شروع کنید',
      'cta.title': 'آماده‌اید تلگرام‌تان را ارتقا بدهید؟',
      'cta.sub': 'ربات ما ۲۴ ساعته فعال است؛ در کمتر از یک دقیقه سفارش‌تان ثبت می‌شود.',
      'cta.openBot': 'باز کردن ربات',
      'cta.m1': 'پاسخ‌گویی ۲۴/۷',
      'cta.m2': 'ضمانت ۱۰۰٪',
      'cta.m3': '۱۸٫۰۰۰+ کاربر',

      'hero.badge': 'پریمیوم · استارز · گرام — با ضمانت و تحویل آنی',
      'hero.title1': 'گران نخرید،',
      'hero.title2': 'ارزان بخرید',
      'hero.sub': 'تلگرام پریمیوم، استارز و گرام را با ارزان‌ترین قیمت بازار و تحویل خودکار از ربات اختصاصی ما تهیه کنید. پرداخت امن، پشتیبانی ۲۴ ساعته و ضمانت بازگشت وجه.',
      'hero.cta1': 'سفارش از ربات تلگرام',
      'hero.cta2': 'مشاهده خدمات',
      'hero.t1': 'تحویل در چند ثانیه',
      'hero.t2': '۱۰۰٪ امن و بدون ریسک',
      'hero.t3': 'پشتیبانی ۲۴/۷',

      'stats.orders': 'سفارش موفق',
      'stats.customers': 'مشتری فعال',
      'stats.rate': 'رضایت مشتری',
      'stats.support': 'پشتیبانی',

      'mock.botName': 'DigitalXSh Bot',
      'mock.online': 'آنلاین • پاسخ در ۳۰ ثانیه',
      'mock.msg1': 'سلام 👋 پریمیوم ۶ ماهه می‌خوام',
      'mock.msg2': 'سلام! موجوده ✅ لینک پرداخت رو بفرستم؟',
      'mock.product': 'تلگرام پریمیوم',
      'mock.productSub': '۶ ماهه · بدون نیاز به لاگین',
      'mock.price': '۱٬۱۵۰٬۰۰۰ تومان',
      'mock.delivery': 'در حال تحویل خودکار…',
      'mock.btn': 'ثبت سفارش',

      'float.stars': '۱٫۰۰۰ استارز',
      'float.gift': 'گرام هدیه',
      'float.fast': '۵ ثانیه',
      'float.fastSub': 'تحویل فوری',

      'marquee.m1': 'تحویل آنی',
      'marquee.m2': 'ارزان‌ترین قیمت',
      'marquee.m3': 'ضمانت اصالت',
      'marquee.m4': 'بازگشت وجه',
      'marquee.m5': 'پشتیبانی فارسی',
      'marquee.m6': 'پرداخت امن',
      'marquee.m7': 'بدون نیاز به رمز',

      'services.kicker': 'خدمات ما',
      'services.title': 'همه‌چیز برای تلگرام شما',
      'services.sub': 'از پریمیوم و استارز تا گرام و بوست کانال — همه با قیمت رقابتی و تحویل خودکار.',
      'services.note': 'قیمت‌ها لحظه‌ای در ربات به‌روزرسانی می‌شود؛ برای قیمت نهایی روی «خرید از ربات» بزنید.',
      'services.buy': 'خرید از ربات',
      'services.delivery': 'تحویل',
      'services.popular': 'محبوب‌ترین',
      'services.best': 'بهترین ارزش',
      'services.from': 'از',

      'order.kicker': 'سفارش سریع',
      'order.title': 'سفارش خود را در ۳۰ ثانیه بسازید',
      'order.sub': 'سرویس و پلن را انتخاب کنید؛ مبلغ تقریبی را ببینید و در تلگرام ادامه دهید.',
      'order.service': 'سرویس',
      'order.plan': 'پلن / حجم',
      'order.qty': 'تعداد',
      'order.estimate': 'مبلغ تقریبی',
      'order.deliveryLabel': 'زمان تحویل',
      'order.cta': 'ادامه سفارش در تلگرام',
      'order.hint': 'اطلاعات حساب شما هرگز ذخیره نمی‌شود؛ فقط نام کاربری تلگرام کافی است.',
      'order.p1t': 'تحویل خودکار و فوری',
      'order.p1d': 'ربات بعد از پرداخت، سفارش را بلافاصله فعال می‌کند.',
      'order.p2t': 'پرداخت ریالی و ارزی',
      'order.p2d': 'کارت‌به‌کارت، درگاه ریالی، تتر و استارز.',
      'order.p3t': 'ضمانت بازگشت وجه',
      'order.p3d': 'اگر سفارش انجام نشد، مبلغ کامل برمی‌گردد.',
      'order.p4t': 'پشتیبانی انسانی',
      'order.p4d': 'تیم ما ۲۴ ساعته پاسخگوی شماست.',

      'how.kicker': 'فقط ۳ قدم',
      'how.title': 'چطور سفارش بدهم؟',
      'how.sub': 'بدون ثبت‌نام، بدون پیچیدگی — همه‌چیز داخل تلگرام.',

      'why.kicker': 'چرا دیجیتال ایکسش؟',
      'why.title': 'تفاوت ما با بقیه',
      'why.sub': 'سال‌ها تجربه، هزاران مشتری راضی و قیمتی که رقیب ندارد.',

      'reviews.kicker': 'نظر مشتریان',
      'reviews.title': '۱۸٫۰۰۰+ مشتری راضی',
      'reviews.sub': 'بخشی از نظرات واقعی کاربران ربات ما.',

      'faq.kicker': 'سؤالات متداول',
      'faq.title': 'هر چیزی که باید بدانید',
      'faq.sub': 'اگر پاسخ سؤالتان اینجا نبود، در تلگرام بپرسید — سریع جواب می‌دهیم.',

      'footer.about': 'فروشگاه تخصصی سرویس‌های تلگرام: پریمیوم، استارز، گرام و بوست. ارزان‌ترین قیمت، تحویل آنی و پشتیبانی واقعی.',
      'footer.services': 'خدمات',
      'footer.links': 'دسترسی سریع',
      'footer.contact': 'ارتباط با ما',
      'footer.hours': 'پشتیبانی: ۲۴ ساعت، ۷ روز هفته',
      'footer.privacy': 'حریم خصوصی',
      'footer.terms': 'قوانین و شرایط',
      'footer.rights': 'تمامی حقوق محفوظ است.',
      'footer.made': 'ساخته‌شده با',
      'footer.made2': 'برای جامعه تلگرام',

      'ui.toastCopied': 'آیدی ربات کپی شد ✅',
      'ui.toastCopyFail': 'کپی نشد — دستی انتخاب کنید',
      'ui.close': 'بستن',
      'ui.toman': 'تومان',

      'legal.privacyTitle': 'حریم خصوصی',
      'legal.privacyBody': '<p>حریم خصوصی شما برای ما ارزشمند است. ما هیچ اطلاعات حساسی مانند رمز عبور، کد ورود یا کد تأیید دو مرحله‌ای را درخواست نمی‌کنیم.</p><p><strong>چه اطلاعاتی ذخیره می‌شود؟</strong></p><ul><li>آیدی تلگرام شما، فقط برای تحویل سفارش.</li><li>شماره پیگیری پرداخت (در صورت نیاز به پشتیبانی).</li><li>آمار بازدید سایت به‌صورت ناشناس و تجمیعی.</li></ul><p><strong>چه اطلاعاتی ذخیره نمی‌شود؟</strong> رمز عبور، سشن تلگرام، کدهای ورود و اطلاعات کارت بانکی شما. هیچ‌گاه از شما نمی‌خواهیم وارد لینک ناشناس شوید.</p><p>در صورت حذف حساب یا پایان سفارش، اطلاعات مرتبط با سفارش شما حداکثر تا ۳۰ روز بعد پاک می‌شود.</p>',
      'legal.termsTitle': 'قوانین و شرایط',
      'legal.termsBody': '<p>با ثبت سفارش در ربات، شرایط زیر را می‌پذیرید:</p><p><strong>۱. تحویل خدمات</strong> — سفارش‌های خودکار معمولاً در چند ثانیه و حداکثر ۳۰ دقیقه تحویل داده می‌شوند. سرویس‌های تدریجی (بوست و ممبر) طبق زمان اعلام‌شده در ربات انجام می‌شوند.</p><p><strong>۲. بازگشت وجه</strong> — اگر سفارش به هر دلیلی از سمت ما انجام نشود، مبلغ کامل بازگردانده می‌شود.</p><p><strong>۳. مسئولیت کاربر</strong> — وارد کردن آیدی اشتباه بر عهده خریدار است. در صورت ارسال به آیدی اشتباه، امکان بازگشت وجه وجود ندارد.</p><p><strong>۴. سوءاستفاده</strong> — خرید برای فعالیت‌های غیرقانونی، کلاهبرداری یا نقض قوانین تلگرام ممنوع است و سفارش لغو می‌شود.</p><p><strong>۵. پشتیبانی</strong> — همه تیکت‌ها از طریق ربات و آیدی پشتیبانی پاسخ داده می‌شوند.</p>'
    },

    svc: {
      premium: { title: 'تلگرام پریمیوم', desc: 'اشتراک رسمی تلگرام پریمیوم با همه امکانات: آپلود ۴ گیگابایتی، استیکر اختصاصی، بدون تبلیغ و سرعت بیشتر.', f: ['۳ / ۶ / ۱۲ ماهه', 'فعال‌سازی روی اکانت خودتان', 'بدون نیاز به رمز و کد'] },
      stars: { title: 'استارز تلگرام', desc: 'خرید استارز برای هدیه دادن، خرید سرویس ربات‌ها و پرداخت درون‌تلگرامی — با قیمت پله‌ای.', f: ['از ۵۰ تا ۱۰٫۰۰۰+', 'واریز آنی', 'قابل استفاده در همه ربات‌ها'] },
      gifts: { title: 'گرام و هدیه', desc: 'گرام و گیفت تلگرام برای تولد، سالگرد و مناسبت‌ها؛ هدیه‌های کمیاب و NFT با تحویل مستقیم.', f: ['هدیه‌های رسمی تلگرام', 'پشتیبانی از کیف پول TON', 'تحویل تا ۵ دقیقه'] },
      boost: { title: 'بوست کانال', desc: 'لِوِل کانال را بالا ببرید، استوری و قابلیت‌های بیشتر بگیرید.', f: ['لِوِل ۱ تا ۳', 'تحویل تدریجی و امن', 'مناسب کانال‌های بزرگ'] },
      number: { title: 'نمبر مجازی', desc: 'شماره مجازی برای ثبت‌نام تلگرام و سرویس‌های دیگر، بدون نیاز به سیم‌کارت واقعی.', f: ['تأیید کد آنی', 'کشورهای متنوع', 'تضمین تحویل کد'] },
      members: { title: 'ممبر و بازدید', desc: 'افزایش ممبر واقعی و بازدید پست برای رشد سریع کانال و اعتماد بیشتر مخاطب.', f: ['ممبر واقعی و فعال', 'بدون ریزش محسوس', 'شروع از ۱٫۰۰۰ ممبر'] }
    },

    plans: {
      premium: { '3m': '۳ ماهه', '6m': '۶ ماهه', '12m': '۱۲ ماهه' },
      stars: { s50: '۵۰ استارز', s100: '۱۰۰ استارز', s250: '۲۵۰ استارز', s500: '۵۰۰ استارز', s1000: '۱٫۰۰۰ استارز' },
      gifts: { gStarter: 'هدیه پایه', gPro: 'هدیه حرفه‌ای', gNft: 'هدیه NFT' },
      boost: { b1: '۱ بوست', b5: '۵ بوست', b10: '۱۰ بوست' },
      number: { nFa: 'شماره مجازی ایران', nIntl: 'شماره مجازی بین‌المللی' },
      members: { m1k: '۱٫۰۰۰ ممبر', m5k: '۵٫۰۰۰ ممبر', m10k: '۱۰٫۰۰۰ ممبر' }
    },

    delivery: {
      premium: '۱ تا ۵ دقیقه',
      stars: 'کمتر از ۱ دقیقه',
      gifts: '۵ تا ۳۰ دقیقه',
      boost: 'تدریجی — تا ۴۸ ساعت',
      number: '۵ تا ۶۰ دقیقه',
      members: 'تدریجی — تا ۷۲ ساعت'
    },

    steps: [
      { title: 'ربات را باز کنید', desc: 'روی دکمه «خرید از ربات» بزنید تا تلگرام باز شود.' },
      { title: 'سرویس را انتخاب کنید', desc: 'پریمیوم، استارز یا گرام — پلن دلخواه را بزنید.' },
      { title: 'پرداخت کنید', desc: 'کارت‌به‌کارت، درگاه ریالی یا تتر؛ رسید خودکار تأیید می‌شود.' },
      { title: 'تحویل بگیرید', desc: 'سفارش بلافاصله فعال و در ربات تأیید می‌شود.' }
    ],

    features: [
      { icon: 'wallet', title: 'ارزان‌ترین قیمت', desc: 'خرید مستقیم و بدون واسطه؛ خودتان قیمت‌ها را مقایسه کنید.' },
      { icon: 'bolt', title: 'تحویل خودکار', desc: 'ربات ۲۴ ساعته و بدون تعطیلی سفارش‌ها را تحویل می‌دهد.' },
      { icon: 'headset', title: 'پشتیبانی واقعی', desc: 'اپراتور انسانی، پاسخ سریع به فارسی، انگلیسی و عربی.' },
      { icon: 'shield', title: 'ضمانت بازگشت وجه', desc: 'اگر سفارش انجام نشود، مبلغ کامل برمی‌گردد.' },
      { icon: 'lock', title: 'امنیت کامل', desc: 'بدون رمز، بدون کد ورود و بدون نصب هیچ برنامه‌ای.' },
      { icon: 'fire', title: 'سابقه درخشان', desc: 'بیش از ۴۲٫۵۰۰ سفارش موفق و امتیاز ۴.۹ از ۵.' }
    ],

    reviews: [
      { name: 'علی رضایی', meta: 'خریدار پریمیوم', text: 'پریمیوم ۶ ماهه گرفتم، ۱۰ ثانیه بعد فعال شد. قیمتش واقعاً از همه‌جا کمتر بود.', rating: 5 },
      { name: 'سارا محمدی', meta: 'خریدار استارز', text: 'دو بار ۵۰۰ استارز خریدم؛ هر دو بار آنی واریز شد. پشتیبانی هم توی یک دقیقه جواب داد.', rating: 5 },
      { name: 'محمد کریمی', meta: 'مدیر کانال', text: 'بوست ۵ تایی گرفتم و لِوِل کانال بالا رفت. راهنمایی کامل هم دادند.', rating: 5 },
      { name: 'أحمد العتیبی', meta: 'مشتری استارز', text: 'سرویس سریع و قابل اعتماد؛ استارز در کمتر از یک دقیقه تحویل داده شد.', rating: 5 },
      { name: 'نگار احمدی', meta: 'خرید گرام', text: 'برای تولد دوستم گرام گرفتم، دقیقاً سر وقت رسید. عالی بود.', rating: 5 },
      { name: 'رضا دِو', meta: 'کاربر ربات', text: 'ربات خیلی ساده‌ست، بدون دردسر سفارش دادم. چند بار هم پیام دادم سریع جواب دادن.', rating: 5 }
    ],

    faq: [
      { q: 'پریمیوم چند وقت فعال می‌ماند؟', a: 'بسته به پلن: ۳، ۶ یا ۱۲ ماه. اشتراک روی اکانت خودتان و بدون تداخل با سرویس‌های دیگر فعال می‌شود.' },
      { q: 'آیا به رمز یا کد ورود نیاز دارید؟', a: 'هرگز. فقط آیدی تلگرام شما لازم است. ما هیچ‌وقت رمز، کد ورود یا کد دو مرحله‌ای نمی‌خواهیم.' },
      { q: 'پرداخت چطور انجام می‌شود؟', a: 'کارت‌به‌کارت، درگاه پرداخت ریالی، تتر (TRC20) و استارز. رسید به‌صورت خودکار در ربات تأیید می‌شود.' },
      { q: 'زمان تحویل چقدر است؟', a: 'اکثر سفارش‌ها خودکار و در چند ثانیه تحویل داده می‌شوند. سفارش‌های تدریجی مانند بوست و ممبر طبق زمان اعلام‌شده انجام می‌شوند.' },
      { q: 'اگر سفارش انجام نشد چه می‌شود؟', a: 'کافی است در ربات تیکت بزنید؛ مبلغ کامل بازگردانده می‌شود یا سفارش دوباره انجام می‌شود.' },
      { q: 'استارز به چه کاری می‌آید؟', a: 'هدیه به دوستان، خرید از ربات‌ها، پرداخت محتوا و سرویس‌های درون تلگرام.' },
      { q: 'می‌توانم برای شخص یا کانال دیگری خرید کنم؟', a: 'بله. کافی است آیدی مقصد را در سفارش بنویسید؛ تحویل روی همان آیدی انجام می‌شود.' },
      { q: 'برای چند اکانت می‌توانم خرید کنم؟', a: 'محدودیتی نیست. برای سفارش‌های تکی، تخفیف حجمی را از ربات بخواهید.' }
    ],

    orderMessage: 'سلام 👋\nسفارش من از سایت:\nسرویس: {service}\nپلن: {plan}\nتعداد: {qty}\nمبلغ تقریبی: {total}\nلطفاً ادامه بدید.'
  };

  const en = {
    meta: { code: 'en', label: 'English', dir: 'ltr', htmlLang: 'en', locale: 'en-US' },
    strings: {
      'a11y.skip': 'Skip to main content',
      'brand.fa': 'Premium · Stars · Gram',

      'nav.home': 'Home',
      'nav.services': 'Services',
      'nav.order': 'Quick order',
      'nav.how': 'How it works',
      'nav.reviews': 'Reviews',
      'nav.faq': 'FAQ',
      'nav.contact': 'Contact',

      'cta.buy': 'Order via bot',
      'cta.copy': 'Copy bot ID',
      'cta.copyShort': 'Copy',
      'cta.pill': 'Start right now',
      'cta.title': 'Ready to upgrade your Telegram?',
      'cta.sub': 'Our bot is online 24/7 — your order is placed in under a minute.',
      'cta.openBot': 'Open the bot',
      'cta.m1': '24/7 support',
      'cta.m2': '100% guaranteed',
      'cta.m3': '18,000+ users',

      'hero.badge': 'Premium · Stars · Gram — guaranteed & instant delivery',
      'hero.title1': "Don't overpay —",
      'hero.title2': 'buy for less',
      'hero.sub': 'Get Telegram Premium, Stars and Gram at the lowest market price, delivered automatically by our own bot. Secure payment, 24-hour human support and a money-back guarantee.',
      'hero.cta1': 'Order from the Telegram bot',
      'hero.cta2': 'Explore services',
      'hero.t1': 'Delivered in seconds',
      'hero.t2': '100% safe, no risk',
      'hero.t3': '24/7 support',

      'stats.orders': 'orders delivered',
      'stats.customers': 'active customers',
      'stats.rate': 'satisfaction',
      'stats.support': 'support',

      'mock.botName': 'DigitalXSh Bot',
      'mock.online': 'online • replies in 30s',
      'mock.msg1': 'Hey 👋 I want 6 months of Premium',
      'mock.msg2': 'In stock ✅ Shall I send the payment link?',
      'mock.product': 'Telegram Premium',
      'mock.productSub': '6 months · no login required',
      'mock.price': '$9.75',
      'mock.delivery': 'Delivering automatically…',
      'mock.btn': 'Place order',

      'float.stars': '1,000 Stars',
      'float.gift': 'Gram gift',
      'float.fast': '5 sec',
      'float.fastSub': 'instant delivery',

      'marquee.m1': 'Instant delivery',
      'marquee.m2': 'Lowest price',
      'marquee.m3': 'Authenticity guaranteed',
      'marquee.m4': 'Money-back',
      'marquee.m5': 'Multilingual support',
      'marquee.m6': 'Secure payment',
      'marquee.m7': 'No password needed',

      'services.kicker': 'Our services',
      'services.title': 'Everything for your Telegram',
      'services.sub': 'From Premium and Stars to Gram and channel boosts — all at competitive prices with automatic delivery.',
      'services.note': 'Prices are updated live in the bot — tap “Order via bot” for the final price.',
      'services.buy': 'Order via bot',
      'services.delivery': 'Delivery',
      'services.popular': 'Most popular',
      'services.best': 'Best value',
      'services.from': 'from',

      'order.kicker': 'Quick order',
      'order.title': 'Build your order in 30 seconds',
      'order.sub': 'Pick a service and a plan, see the estimate, then finish in Telegram.',
      'order.service': 'Service',
      'order.plan': 'Plan / amount',
      'order.qty': 'Quantity',
      'order.estimate': 'Estimated total',
      'order.deliveryLabel': 'Delivery time',
      'order.cta': 'Continue in Telegram',
      'order.hint': 'We never store your account data — your Telegram username is all we need.',
      'order.p1t': 'Automatic, instant delivery',
      'order.p1d': 'The bot activates your order right after payment.',
      'order.p2t': 'Local & crypto payments',
      'order.p2d': 'Card transfer, local gateway, USDT and Stars.',
      'order.p3t': 'Money-back guarantee',
      'order.p3d': 'If the order fails, you get a full refund.',
      'order.p4t': 'Human support',
      'order.p4d': 'Our team answers around the clock.',

      'how.kicker': 'Only 3 steps',
      'how.title': 'How do I order?',
      'how.sub': 'No sign-up, no hassle — everything happens inside Telegram.',

      'why.kicker': 'Why DigitalXSh?',
      'why.title': 'What sets us apart',
      'why.sub': 'Years of experience, thousands of happy customers and prices nobody beats.',

      'reviews.kicker': 'Customer reviews',
      'reviews.title': '18,000+ happy customers',
      'reviews.sub': 'A selection of real feedback from our bot users.',

      'faq.kicker': 'FAQ',
      'faq.title': 'Everything you need to know',
      'faq.sub': 'Not answered here? Ask us on Telegram — we reply fast.',

      'footer.about': 'A specialised Telegram store: Premium, Stars, Gram and Boosts. Lowest prices, instant delivery and real support.',
      'footer.services': 'Services',
      'footer.links': 'Quick links',
      'footer.contact': 'Contact us',
      'footer.hours': 'Support: 24 hours, 7 days a week',
      'footer.privacy': 'Privacy policy',
      'footer.terms': 'Terms of service',
      'footer.rights': 'All rights reserved.',
      'footer.made': 'Built with',
      'footer.made2': 'for the Telegram community',

      'ui.toastCopied': 'Bot ID copied ✅',
      'ui.toastCopyFail': 'Copy failed — please select manually',
      'ui.close': 'Close',
      'ui.toman': 'Toman',

      'legal.privacyTitle': 'Privacy policy',
      'legal.privacyBody': '<p>Your privacy matters to us. We never ask for your password, login code or two-step verification code.</p><p><strong>What we store</strong></p><ul><li>Your Telegram ID, only to deliver the order.</li><li>Payment reference, in case you need support.</li><li>Anonymous, aggregated website analytics.</li></ul><p><strong>What we never store</strong> — passwords, Telegram sessions, login codes or bank card details. We will never ask you to open an unknown link.</p><p>Order-related data is deleted within 30 days after delivery or account deletion.</p>',
      'legal.termsTitle': 'Terms of service',
      'legal.termsBody': '<p>By placing an order in the bot you accept the following terms:</p><p><strong>1. Delivery</strong> — automatic orders are usually delivered within seconds and at most 30 minutes. Gradual services (boosts, members) follow the timing announced in the bot.</p><p><strong>2. Refunds</strong> — if an order cannot be delivered by us, you receive a full refund.</p><p><strong>3. Customer responsibility</strong> — entering a wrong username is the buyer’s responsibility. Orders sent to a wrong ID cannot be refunded.</p><p><strong>4. Abuse</strong> — purchasing for illegal activity, fraud or violating Telegram’s rules is forbidden and the order will be cancelled.</p><p><strong>5. Support</strong> — all tickets are handled through the bot and our support ID.</p>'
    },

    svc: {
      premium: { title: 'Telegram Premium', desc: 'Official Telegram Premium with everything unlocked: 4 GB uploads, exclusive stickers, no ads and faster downloads.', f: ['3 / 6 / 12 months', 'Activated on your own account', 'No password or code needed'] },
      stars: { title: 'Telegram Stars', desc: 'Top up Stars for gifts, in-bot purchases and in-app payments — at wholesale prices.', f: ['From 50 to 10,000+', 'Instant top-up', 'Works in every bot'] },
      gifts: { title: 'Gram & Gifts', desc: 'Gram and Telegram Gifts for birthdays and special moments — including rare and NFT gifts, delivered directly.', f: ['Official Telegram gifts', 'TON wallet supported', 'Delivered in ~5 minutes'] },
      boost: { title: 'Channel Boost', desc: 'Push your channel to the next level and unlock stories plus extra features.', f: ['Level 1 to 3', 'Safe gradual delivery', 'Great for large channels'] },
      number: { title: 'Virtual Number', desc: 'Virtual numbers for Telegram and other services — no physical SIM required.', f: ['Instant code delivery', 'Multiple countries', 'Delivery guaranteed'] },
      members: { title: 'Members & Views', desc: 'Real members and post views to grow your channel and build trust fast.', f: ['Real, active members', 'Minimal drop-off', 'Starting at 1,000 members'] }
    },

    plans: {
      premium: { '3m': '3 months', '6m': '6 months', '12m': '12 months' },
      stars: { s50: '50 Stars', s100: '100 Stars', s250: '250 Stars', s500: '500 Stars', s1000: '1,000 Stars' },
      gifts: { gStarter: 'Starter gift', gPro: 'Pro gift', gNft: 'NFT gift' },
      boost: { b1: '1 boost', b5: '5 boosts', b10: '10 boosts' },
      number: { nFa: 'Iran number', nIntl: 'International number' },
      members: { m1k: '1,000 members', m5k: '5,000 members', m10k: '10,000 members' }
    },

    delivery: {
      premium: '1–5 minutes',
      stars: 'under 1 minute',
      gifts: '5–30 minutes',
      boost: 'gradual — up to 48h',
      number: '5–60 minutes',
      members: 'gradual — up to 72h'
    },

    steps: [
      { title: 'Open the bot', desc: 'Tap “Order via bot” and Telegram opens instantly.' },
      { title: 'Choose a service', desc: 'Premium, Stars or Gram — pick the plan you want.' },
      { title: 'Pay securely', desc: 'Card transfer, local gateway or USDT; receipts are verified automatically.' },
      { title: 'Get delivered', desc: 'Your order is activated and confirmed in the bot right away.' }
    ],

    features: [
      { icon: 'wallet', title: 'Lowest price', desc: 'Direct, no-middleman purchases — compare the prices yourself.' },
      { icon: 'bolt', title: 'Automatic delivery', desc: 'The bot delivers 24/7, holidays included.' },
      { icon: 'headset', title: 'Real support', desc: 'Human operators replying fast in Persian, English and Arabic.' },
      { icon: 'shield', title: 'Money-back guarantee', desc: 'If an order fails, you get a full refund.' },
      { icon: 'lock', title: 'Total security', desc: 'No passwords, no login codes, no software to install.' },
      { icon: 'fire', title: 'Proven track record', desc: 'Over 42,500 successful orders and a 4.9/5 rating.' }
    ],

    reviews: [
      { name: 'Ali Rezaei', meta: 'Premium buyer', text: 'Bought 6 months of Premium — it was active 10 seconds later. Cheaper than everywhere else.', rating: 5 },
      { name: 'Sara Mohammadi', meta: 'Stars buyer', text: 'Ordered 500 stars twice, both delivered instantly. Support replied within a minute too.', rating: 5 },
      { name: 'Mohammad Karimi', meta: 'Channel owner', text: 'Grabbed 5 boosts and my channel level went up. They walked me through everything.', rating: 5 },
      { name: 'Ahmed Al-Otaibi', meta: 'Stars customer', text: 'Fast and trustworthy service — the stars arrived in less than a minute.', rating: 5 },
      { name: 'Negar Ahmadi', meta: 'Gram gift buyer', text: 'Got a Gram gift for my friend’s birthday, arrived right on time. Perfect.', rating: 5 },
      { name: 'Reza Dev', meta: 'Bot user', text: 'The bot is dead simple, ordering took no effort. Messaged support a few times, always quick.', rating: 5 }
    ],

    faq: [
      { q: 'How long does Premium last?', a: 'Depending on the plan: 3, 6 or 12 months. It is activated on your own account and does not conflict with other services.' },
      { q: 'Do you need my password or login code?', a: 'Never. We only need your Telegram username. We will never ask for passwords, login codes or 2FA codes.' },
      { q: 'How do I pay?', a: 'Card transfer, local payment gateway, USDT (TRC20) and Stars. Receipts are verified automatically in the bot.' },
      { q: 'How fast is delivery?', a: 'Most orders are automatic and delivered within seconds. Gradual services such as boosts and members follow the timing shown in the bot.' },
      { q: 'What if my order fails?', a: 'Simply open a ticket in the bot — you will receive a full refund or the order will be completed again.' },
      { q: 'What are Stars used for?', a: 'Sending gifts to friends, buying from bots, paying for content and in-app Telegram services.' },
      { q: 'Can I buy for someone else or for a channel?', a: 'Yes. Just enter the target username in your order — delivery goes to that ID.' },
      { q: 'Can I buy for multiple accounts?', a: 'No limit. For bulk orders, ask the bot about volume discounts.' }
    ],

    orderMessage: 'Hello 👋\nMy order from the website:\nService: {service}\nPlan: {plan}\nQuantity: {qty}\nEstimated total: {total}\nPlease continue.'
  };

  const ar = {
    meta: { code: 'ar', label: 'العربية', dir: 'rtl', htmlLang: 'ar', locale: 'ar-SA-u-nu-latn' },
    strings: {
      'a11y.skip': 'تخطَّ إلى المحتوى الرئيسي',
      'brand.fa': 'بريميوم · نجوم · جرام',

      'nav.home': 'الرئيسية',
      'nav.services': 'الخدمات',
      'nav.order': 'طلب سريع',
      'nav.how': 'طريقة الشراء',
      'nav.reviews': 'آراء العملاء',
      'nav.faq': 'الأسئلة',
      'nav.contact': 'تواصل',

      'cta.buy': 'الطلب من الروبوت',
      'cta.copy': 'نسخ معرّف الروبوت',
      'cta.copyShort': 'نسخ',
      'cta.pill': 'ابدأ الآن',
      'cta.title': 'جاهز لترقية حسابك على تيليجرام؟',
      'cta.sub': 'روبوتنا يعمل ٢٤/٧ — يتم تسجيل طلبك في أقل من دقيقة.',
      'cta.openBot': 'فتح الروبوت',
      'cta.m1': 'دعم ٢٤/٧',
      'cta.m2': 'ضمان ١٠٠٪',
      'cta.m3': 'أكثر من ١٨٫٠٠٠ مستخدم',

      'hero.badge': 'بريميوم · نجوم · جرام — بضمان وتسليم فوري',
      'hero.title1': 'لا تشترِ بغالٍ،',
      'hero.title2': 'اشترِ برخيص',
      'hero.sub': 'احصل على تيليجرام بريميوم والنجوم والجرام بأقل سعر في السوق مع تسليم تلقائي عبر روبوتنا الخاص. دفع آمن، ودعم بشري على مدار الساعة، وضمان استرداد المبلغ.',
      'hero.cta1': 'الطلب من روبوت تيليجرام',
      'hero.cta2': 'استعرض الخدمات',
      'hero.t1': 'تسليم في ثوانٍ',
      'hero.t2': 'آمن ١٠٠٪ بدون مخاطر',
      'hero.t3': 'دعم ٢٤/٧',

      'stats.orders': 'طلب ناجح',
      'stats.customers': 'عميل نشط',
      'stats.rate': 'رضا العملاء',
      'stats.support': 'الدعم',

      'mock.botName': 'DigitalXSh Bot',
      'mock.online': 'متصل • يرد خلال ٣٠ ثانية',
      'mock.msg1': 'مرحباً 👋 أريد بريميوم ٦ أشهر',
      'mock.msg2': 'متوفر ✅ هل أرسل رابط الدفع؟',
      'mock.product': 'تيليجرام بريميوم',
      'mock.productSub': '٦ أشهر · دون الحاجة لتسجيل الدخول',
      'mock.price': '$9.75',
      'mock.delivery': 'جارٍ التسليم التلقائي…',
      'mock.btn': 'تأكيد الطلب',

      'float.stars': '١٫٠٠٠ نجمة',
      'float.gift': 'هدية جرام',
      'float.fast': '٥ ثوانٍ',
      'float.fastSub': 'تسليم فوري',

      'marquee.m1': 'تسليم فوري',
      'marquee.m2': 'أرخص سعر',
      'marquee.m3': 'ضمان الأصالة',
      'marquee.m4': 'استرداد المبلغ',
      'marquee.m5': 'دعم متعدد اللغات',
      'marquee.m6': 'دفع آمن',
      'marquee.m7': 'بدون كلمة مرور',

      'services.kicker': 'خدماتنا',
      'services.title': 'كل ما يحتاجه حسابك على تيليجرام',
      'services.sub': 'من البريميوم والنجوم إلى الجرام وبوست القناة — بأسعار منافسة وتسليم تلقائي.',
      'services.note': 'الأسعار تُحدَّث لحظياً في الروبوت — اضغط «الطلب من الروبوت» لمعرفة السعر النهائي.',
      'services.buy': 'الطلب من الروبوت',
      'services.delivery': 'التسليم',
      'services.popular': 'الأكثر طلباً',
      'services.best': 'أفضل قيمة',
      'services.from': 'ابتداءً من',

      'order.kicker': 'طلب سريع',
      'order.title': 'جهّز طلبك في ٣٠ ثانية',
      'order.sub': 'اختر الخدمة والباقة، شاهد المبلغ التقديري، ثم أكمل في تيليجرام.',
      'order.service': 'الخدمة',
      'order.plan': 'الباقة / الكمية',
      'order.qty': 'العدد',
      'order.estimate': 'المبلغ التقديري',
      'order.deliveryLabel': 'مدة التسليم',
      'order.cta': 'متابعة الطلب في تيليجرام',
      'order.hint': 'لا نحفظ بيانات حسابك أبداً؛ يكفي اسم المستخدم في تيليجرام.',
      'order.p1t': 'تسليم تلقائي وفوري',
      'order.p1d': 'يفعّل الروبوت طلبك مباشرة بعد الدفع.',
      'order.p2t': 'دفع محلي وعملات رقمية',
      'order.p2d': 'تحويل بطاقة، بوابة دفع محلية، USDT والنجوم.',
      'order.p3t': 'ضمان استرداد المبلغ',
      'order.p3d': 'إذا لم يتم تنفيذ الطلب يُعاد المبلغ كاملاً.',
      'order.p4t': 'دعم بشري',
      'order.p4d': 'فريقنا يجيب على مدار الساعة.',

      'how.kicker': '٣ خطوات فقط',
      'how.title': 'كيف أطلب؟',
      'how.sub': 'بدون تسجيل، وبدون تعقيد — كل شيء داخل تيليجرام.',

      'why.kicker': 'لماذا ديجيتال إكس ش؟',
      'why.title': 'ما يميزنا عن غيرنا',
      'why.sub': 'سنوات من الخبرة وآلاف العملاء الراضين وأسعار لا تُنافس.',

      'reviews.kicker': 'آراء العملاء',
      'reviews.title': 'أكثر من ١٨٫٠٠٠ عميل راضٍ',
      'reviews.sub': 'مختارات من تقييمات حقيقية لمستخدمي روبوتنا.',

      'faq.kicker': 'الأسئلة الشائعة',
      'faq.title': 'كل ما تحتاج معرفته',
      'faq.sub': 'لم تجد إجابتك؟ اسألنا في تيليجرام — نرد بسرعة.',

      'footer.about': 'متجر متخصص في خدمات تيليجرام: بريميوم، نجوم، جرام وبوست. أرخص الأسعار وتسليم فوري ودعم حقيقي.',
      'footer.services': 'الخدمات',
      'footer.links': 'روابط سريعة',
      'footer.contact': 'تواصل معنا',
      'footer.hours': 'الدعم: ٢٤ ساعة، ٧ أيام في الأسبوع',
      'footer.privacy': 'سياسة الخصوصية',
      'footer.terms': 'الشروط والأحكام',
      'footer.rights': 'جميع الحقوق محفوظة.',
      'footer.made': 'صُنع بـ',
      'footer.made2': 'من أجل مجتمع تيليجرام',

      'ui.toastCopied': 'تم نسخ معرّف الروبوت ✅',
      'ui.toastCopyFail': 'تعذر النسخ — حدّد يدوياً',
      'ui.close': 'إغلاق',
      'ui.toman': 'تومان',

      'legal.privacyTitle': 'سياسة الخصوصية',
      'legal.privacyBody': '<p>خصوصيتك تهمنا. لا نطلب أبداً كلمة المرور أو رمز الدخول أو رمز التحقق بخطوتين.</p><p><strong>ما نحفظه</strong></p><ul><li>معرّف تيليجرام الخاص بك، فقط لتسليم الطلب.</li><li>رقم مرجع الدفع عند الحاجة للدعم.</li><li>إحصاءات زيارة مجهولة ومجمّعة.</li></ul><p><strong>ما لا نحفظه أبداً</strong> — كلمات المرور وجلسات تيليجرام ورموز الدخول وبيانات البطاقة البنكية. لن نطلب منك فتح أي رابط مجهول.</p><p>تُحذف بيانات الطلب خلال ٣٠ يوماً من التسليم أو حذف الحساب.</p>',
      'legal.termsTitle': 'الشروط والأحكام',
      'legal.termsBody': '<p>بإتمام الطلب في الروبوت فإنك توافق على الشروط التالية:</p><p><strong>١. التسليم</strong> — الطلبات التلقائية تُسلَّم عادة في ثوانٍ وأقصاها ٣٠ دقيقة. الخدمات التدريجية (البوست والأعضاء) تُنفَّذ حسب المدة المعلنة في الروبوت.</p><p><strong>٢. استرداد المبلغ</strong> — إذا لم نتمكن من تنفيذ الطلب يُعاد المبلغ كاملاً.</p><p><strong>٣. مسؤولية العميل</strong> — إدخال معرّف خاطئ مسؤولية المشتري، ولا يمكن استرداد المبلغ في هذه الحالة.</p><p><strong>٤. إساءة الاستخدام</strong> — يُمنع الشراء لأغراض غير قانونية أو الاحتيال أو مخالفة قواعد تيليجرام، ويُلغى الطلب.</p><p><strong>٥. الدعم</strong> — تُعالج جميع التذاكر عبر الروبوت ومعرّف الدعم.</p>'
    },

    svc: {
      premium: { title: 'تيليجرام بريميوم', desc: 'اشتراك رسمي في تيليجرام بريميوم مع كل المزايا: رفع حتى ٤ جيجابايت، ملصقات حصرية، بدون إعلانات وسرعة أعلى.', f: ['٣ / ٦ / ١٢ شهراً', 'يُفعَّل على حسابك الشخصي', 'بدون كلمة مرور أو رمز'] },
      stars: { title: 'نجوم تيليجرام', desc: 'اشترِ النجوم للهدايا والشراء من الروبوتات والدفع داخل تيليجرام — بأسعار الجملة.', f: ['من ٥٠ إلى ١٠٫٠٠٠+', 'إيداع فوري', 'تعمل في كل الروبوتات'] },
      gifts: { title: 'جرام والهدايا', desc: 'جرام وهدايا تيليجرام للأعياد والمناسبات — بما فيها الهدايا النادرة وNFT مع تسليم مباشر.', f: ['هدايا تيليجرام الرسمية', 'دعم محفظة TON', 'تسليم خلال ٥ دقائق'] },
      boost: { title: 'بوست القناة', desc: 'ارفع مستوى قناتك واحصل على القصص والمزايا الإضافية.', f: ['المستوى ١ إلى ٣', 'تسليم تدريجي وآمن', 'مناسب للقنوات الكبيرة'] },
      number: { title: 'رقم وهمي', desc: 'أرقام وهمية للتسجيل في تيليجرام وخدمات أخرى، بدون شريحة حقيقية.', f: ['تأكيد الرمز فوراً', 'دول متعددة', 'ضمان تسليم الرمز'] },
      members: { title: 'الأعضاء والمشاهدات', desc: 'أعضاء حقيقيون ومشاهدات للمنشورات لتنمية قناتك وبناء الثقة بسرعة.', f: ['أعضاء حقيقيون ونشطون', 'انخفاض طفيف جداً', 'ابتداءً من ١٫٠٠٠ عضو'] }
    },

    plans: {
      premium: { '3m': '٣ أشهر', '6m': '٦ أشهر', '12m': '١٢ شهراً' },
      stars: { s50: '٥٠ نجمة', s100: '١٠٠ نجمة', s250: '٢٥٠ نجمة', s500: '٥٠٠ نجمة', s1000: '١٫٠٠٠ نجمة' },
      gifts: { gStarter: 'هدية أساسية', gPro: 'هدية احترافية', gNft: 'هدية NFT' },
      boost: { b1: 'بوست واحد', b5: '٥ بوستات', b10: '١٠ بوستات' },
      number: { nFa: 'رقم إيراني', nIntl: 'رقم دولي' },
      members: { m1k: '١٫٠٠٠ عضو', m5k: '٥٫٠٠٠ عضو', m10k: '١٠٫٠٠٠ عضو' }
    },

    delivery: {
      premium: '١ إلى ٥ دقائق',
      stars: 'أقل من دقيقة',
      gifts: '٥ إلى ٣٠ دقيقة',
      boost: 'تدريجي — حتى ٤٨ ساعة',
      number: '٥ إلى ٦٠ دقيقة',
      members: 'تدريجي — حتى ٧٢ ساعة'
    },

    steps: [
      { title: 'افتح الروبوت', desc: 'اضغط «الطلب من الروبوت» ليُفتح تيليجرام فوراً.' },
      { title: 'اختر الخدمة', desc: 'بريميوم أو نجوم أو جرام — اختر الباقة المناسبة.' },
      { title: 'ادفع بأمان', desc: 'تحويل بطاقة أو بوابة محلية أو USDT؛ يُتحقق من الإيصال تلقائياً.' },
      { title: 'استلم طلبك', desc: 'يُفعَّل طلبك ويُؤكَّد في الروبوت فوراً.' }
    ],

    features: [
      { icon: 'wallet', title: 'أرخص سعر', desc: 'شراء مباشر بدون وسطاء — قارن الأسعار بنفسك.' },
      { icon: 'bolt', title: 'تسليم تلقائي', desc: 'الروبوت يسلّم الطلبات ٢٤/٧ دون توقف.' },
      { icon: 'headset', title: 'دعم حقيقي', desc: 'موظفون بشريون يردون بسرعة بالفارسية والإنجليزية والعربية.' },
      { icon: 'shield', title: 'ضمان استرداد المبلغ', desc: 'إذا لم يُنفَّذ الطلب يُعاد المبلغ كاملاً.' },
      { icon: 'lock', title: 'أمان كامل', desc: 'بدون كلمة مرور أو رمز دخول أو تثبيت أي تطبيق.' },
      { icon: 'fire', title: 'سجل حافل', desc: 'أكثر من ٤٢٫٥٠٠ طلب ناجح وتقييم ٤٫٩ من ٥.' }
    ],

    reviews: [
      { name: 'علي رضائي', meta: 'مشترٍ بريميوم', text: 'اشتريت بريميوم ٦ أشهر وتفعّل بعد ١٠ ثوانٍ. سعره أقل من كل مكان.', rating: 5 },
      { name: 'سارا محمدي', meta: 'مشترية نجوم', text: 'اشتريت ٥٠٠ نجمة مرتين، ووصلت في الحال. والدعم رد خلال دقيقة.', rating: 5 },
      { name: 'محمد كريمي', meta: 'مالك قناة', text: 'أخذت ٥ بوستات وارتفع مستوى قناتي، وقدّموا لي شرحاً كاملاً.', rating: 5 },
      { name: 'أحمد العتيبي', meta: 'عميل نجوم', text: 'خدمة سريعة وموثوقة، تم تسليم النجوم خلال أقل من دقيقة.', rating: 5 },
      { name: 'نيغار أحمدي', meta: 'شراء جرام', text: 'أخذت هدية جرام لعيد ميلاد صديقي ووصلت في الوقت المحدد تماماً.', rating: 5 },
      { name: 'رضا ديف', meta: 'مستخدم الروبوت', text: 'الروبوت بسيط جداً، والطلب تم بسهولة. راسلت الدعم عدة مرات وردوا بسرعة.', rating: 5 }
    ],

    faq: [
      { q: 'كم مدة تفعيل بريميوم؟', a: 'حسب الباقة: ٣ أو ٦ أو ١٢ شهراً. يُفعَّل على حسابك الشخصي دون تعارض مع الخدمات الأخرى.' },
      { q: 'هل تحتاجون كلمة المرور أو رمز الدخول؟', a: 'أبداً. نحتاج اسم المستخدم فقط، ولا نطلب كلمة المرور أو رمز الدخول أو رمز التحقق بخطوتين.' },
      { q: 'كيف يتم الدفع؟', a: 'تحويل بطاقة، بوابة دفع محلية، USDT (TRC20) والنجوم. يُتحقق من الإيصال تلقائياً في الروبوت.' },
      { q: 'كم يستغرق التسليم؟', a: 'معظم الطلبات تلقائية وتُسلَّم في ثوانٍ. الخدمات التدريجية مثل البوست والأعضاء تُنفَّذ حسب المدة المعلنة في الروبوت.' },
      { q: 'ماذا لو لم يُنفَّذ طلبي؟', a: 'افتح تذكرة في الروبوت، وسيُعاد المبلغ كاملاً أو يُنفَّذ الطلب مرة أخرى.' },
      { q: 'فيما تُستخدم النجوم؟', a: 'إرسال الهدايا للأصدقاء، والشراء من الروبوتات، ودفع المحتوى والخدمات داخل تيليجرام.' },
      { q: 'هل يمكنني الشراء لشخص أو قناة أخرى؟', a: 'نعم، اكتب معرّف الهدف في الطلب وسيُسلَّم إليه.' },
      { q: 'هل يمكنني الشراء لعدة حسابات؟', a: 'لا يوجد حد. لطلبات متعددة اطلب خصم الكمية من الروبوت.' }
    ],

    orderMessage: 'مرحباً 👋\nطلب من الموقع:\nالخدمة: {service}\nالباقة: {plan}\nالعدد: {qty}\nالمبلغ التقديري: {total}\nأرجو المتابعة.'
  };

  window.DXS_I18N = { fa, en, ar };
})();
