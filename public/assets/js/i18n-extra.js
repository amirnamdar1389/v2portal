/* ==========================================================================
   DigitalXSh — i18n v1.1 additions (fa / en / ar)
   --------------------------------------------------------------------------
   این فایل پس از i18n.js بارگذاری می‌شود و فقط چیزهای نسخه ۱.۱ را اضافه/
   جایگزین می‌کند: قیمت‌های جدید، برچسب «قیمت در ربات»، کد تخفیف، جدول مقایسه،
   راهنمای خرید، اعلان‌های خرید و ۴ سؤال متداول تازه.
   ========================================================================== */
(function () {
  'use strict';

  const I = window.DXS_I18N;
  if (!I) return;

  /* ───────────────────────────── فارسی ───────────────────────────── */
  const faStrings = {
    'services.priceInBot': 'قیمت در ربات',
    'services.quote': 'استعلام قیمت',
    'currency.label': 'واحد قیمت',
    'currency.toman': 'تومان',
    'currency.usd': 'دلار',

    'offer.pill': 'پیشنهاد امروز',
    'offer.title': '٪۱۰ تخفیف روی همه سفارش‌ها',
    'offer.code': 'کد تخفیف',
    'offer.ends': 'پایان فرصت تا',
    'offer.copy': 'کپی کد',

    'order.step1': 'انتخاب سرویس',
    'order.step2': 'اطلاعات تحویل',
    'order.next': 'مرحله بعد',
    'order.back': 'بازگشت',
    'order.target': 'آیدی تلگرام مقصد (اختیاری)',
    'order.targetPh': '@username',
    'order.payment': 'روش پرداخت',
    'order.paymentCard': 'کارت‌به‌کارت',
    'order.paymentGateway': 'درگاه ریالی',
    'order.paymentUsdt': 'تتر (TRC20)',
    'order.paymentStars': 'استارز',
    'order.note': 'توضیح (اختیاری)',
    'order.notePh': 'مثلاً: تا ساعت ۱۰ شب فعال شود',
    'order.code': 'کد تخفیف',
    'order.codePh': 'مثلاً DIGITAL10',
    'order.codeApply': 'اعمال',
    'order.codeOk': 'کد تخفیف اعمال شد ✅',
    'order.codeBad': 'این کد معتبر نیست',
    'order.codeHint': 'کد تخفیف را از کانال @digitalxsh بگیرید.',
    'order.subtotal': 'جمع',
    'order.volume': 'تخفیف حجمی',
    'order.discount': 'کد تخفیف',
    'order.totalLabel': 'مبلغ نهایی (تقریبی)',
    'order.savings': 'سود شما',
    'order.inBot': 'قیمت این سرویس لحظه‌ای است و در ربات اعلام می‌شود.',

    'compare.kicker': 'مقایسه',
    'compare.title': 'چرا دیجیتال ایکسش؟',
    'compare.sub': 'همان سرویس، با قیمت و تحویل بهتر.',
    'compare.us': 'دیجیتال ایکسش',
    'compare.others': 'فروشگاه‌های دیگر',

    'qr.title': 'اسکن کن، سفارش بده',
    'qr.sub': 'دوربین موبایل را روی کد بگیر تا ربات مستقیم باز شود.',
    'qr.share': 'اشتراک‌گذاری',
    'qr.copied': 'لینک کپی شد ✅',
    'qr.open': 'باز کردن ربات',

    'guide.title': 'قبل از خرید',
    'guide.sub': 'فقط چهار چیز لازم داری — همین!',

    'ui.totalAria': 'مبلغ نهایی سفارش',
    'proof.justNow': 'همین حالا',
    'proof.ago': 'دقیقه پیش',
    'offer.copied': 'کد تخفیف کپی شد ✅',
    'order.codeApplied': 'کد اعمال‌شده',
    'order.recap': 'خلاصه سفارش'
  };

  const fa = {
    strings: faStrings,
    plans: {
      premium: { '1m': '۱ ماهه', '3m': '۳ ماهه', '6m': '۶ ماهه', '12m': '۱۲ ماهه' },
      stars: { s50: '۵۰ استارز', s100: '۱۰۰ استارز', s200: '۲۰۰ استارز' },
      gifts: { quote: 'استعلام قیمت' },
      boost: { quote: 'استعلام قیمت' },
      number: { quote: 'استعلام قیمت' },
      members: { quote: 'استعلام قیمت' }
    },
    premiumFeatures: ['۱ / ۳ / ۶ / ۱۲ ماهه', 'فعال‌سازی روی اکانت خودتان', 'بدون نیاز به رمز و کد'],
    starsFeatures: ['از ۵۰ تا ۲۰۰ استارز', 'واریز آنی', 'قابل استفاده در همه ربات‌ها'],
    mockPrice: '۴٬۹۵۰٬۰۰۰ تومان',
    orderMessage: 'سلام 👋\nسفارش من از سایت:\nسرویس: {service}\nپلن: {plan}\nتعداد: {qty}\nمبلغ: {total}\n{extra}',
    compare: [
      { label: 'قیمت', us: 'ارزان‌ترین، بدون واسطه', them: 'متوسط تا گران' },
      { label: 'تحویل', us: 'خودکار در چند ثانیه', them: 'دستی، چند ساعت' },
      { label: 'پشتیبانی', us: '۲۴/۷ با اپراتور انسانی', them: 'ساعت کاری و کند' },
      { label: 'امنیت', us: 'بدون رمز و کد ورود', them: 'گاهی رمز می‌خواهند' },
      { label: 'ضمانت', us: 'بازگشت ۱۰۰٪ وجه', them: 'محدود یا بدون ضمانت' },
      { label: 'شفافیت قیمت', us: 'همه پلن‌ها روی سایت', them: 'قیمت مخفی تا پرداخت' }
    ],
    guide: [
      { title: 'آیدی تلگرام', desc: 'فقط نام کاربری، برای تحویل سفارش.' },
      { title: 'روش پرداخت', desc: 'کارت، درگاه یا تتر — هر کدام راحت‌تر است.' },
      { title: 'بدون رمز', desc: 'هرگز رمز یا کد ورود نمی‌خواهیم.' },
      { title: 'پلن دلخواه', desc: 'اگر پلن مورد نظرت نبود، از ربات استعلام بگیر.' }
    ],
    proof: [
      { name: 'مهدی', city: 'تهران', item: 'پریمیوم ۶ ماهه' },
      { name: 'سارا', city: 'اصفهان', item: '۲۰۰ استارز' },
      { name: 'حسین', city: 'شیراز', item: 'پریمیوم ۳ ماهه' },
      { name: 'نازنین', city: 'تبریز', item: '۱۰۰ استارز' },
      { name: 'علی', city: 'مشهد', item: 'پریمیوم ۱۲ ماهه' },
      { name: 'أحمد', city: 'دبی', item: 'استعلام بوست کانال' }
    ],
    faqExtra: [
      { q: 'مبلغ سایت با مبلغ نهایی ربات یکی است؟', a: 'قیمت سایت به‌روز و تقریبی است؛ مبلغ نهایی لحظه‌ای در ربات اعلام و پیش از پرداخت تأیید می‌شود.' },
      { q: 'کد تخفیف چطور کار می‌کند؟', a: 'کد را در سفارش‌ساز وارد کن و «اعمال» را بزن؛ مبلغ کم می‌شود و همان کد در پیام ربات هم ثبت می‌گردد.' },
      { q: 'اشتراک روی اکانت خودم فعال می‌شود؟', a: 'بله، دقیقاً روی اکانت خودت. فقط آیدی مقصد را درست وارد کن.' },
      { q: 'پرداخت و رسید چطور بررسی می‌شود؟', a: 'رسید به‌صورت خودکار در ربات بررسی می‌شود و پشتیبانی تا لحظه تحویل همراه توست.' }
    ]
  };

  /* ───────────────────────────── English ───────────────────────────── */
  const enStrings = {
    'services.priceInBot': 'Price in bot',
    'services.quote': 'Request a quote',
    'currency.label': 'Currency',
    'currency.toman': 'Toman',
    'currency.usd': 'USD',

    'offer.pill': 'Today’s offer',
    'offer.title': '10% off every order',
    'offer.code': 'Discount code',
    'offer.ends': 'Ends in',
    'offer.copy': 'Copy code',

    'order.step1': 'Choose a service',
    'order.step2': 'Delivery details',
    'order.next': 'Next step',
    'order.back': 'Back',
    'order.target': 'Target Telegram ID (optional)',
    'order.targetPh': '@username',
    'order.payment': 'Payment method',
    'order.paymentCard': 'Card transfer',
    'order.paymentGateway': 'Local gateway',
    'order.paymentUsdt': 'USDT (TRC20)',
    'order.paymentStars': 'Stars',
    'order.note': 'Note (optional)',
    'order.notePh': 'e.g. activate before 10 pm',
    'order.code': 'Discount code',
    'order.codePh': 'e.g. DIGITAL10',
    'order.codeApply': 'Apply',
    'order.codeOk': 'Discount applied ✅',
    'order.codeBad': 'That code is not valid',
    'order.codeHint': 'Get codes from the @digitalxsh channel.',
    'order.subtotal': 'Subtotal',
    'order.volume': 'Volume discount',
    'order.discount': 'Discount code',
    'order.totalLabel': 'Estimated total',
    'order.savings': 'You save',
    'order.inBot': 'This service is priced live inside the bot.',

    'compare.kicker': 'Comparison',
    'compare.title': 'Why DigitalXSh?',
    'compare.sub': 'Same service, better price and delivery.',
    'compare.us': 'DigitalXSh',
    'compare.others': 'Other stores',

    'qr.title': 'Scan to order',
    'qr.sub': 'Point your phone camera at the code and the bot opens instantly.',
    'qr.share': 'Share',
    'qr.copied': 'Link copied ✅',
    'qr.open': 'Open the bot',

    'guide.title': 'Before you buy',
    'guide.sub': 'Only four things needed — that’s it!',

    'ui.totalAria': 'Order total',
    'proof.justNow': 'just now',
    'proof.ago': 'min ago',
    'offer.copied': 'Discount code copied ✅',
    'order.codeApplied': 'Applied code',
    'order.recap': 'Order summary'
  };

  const en = {
    strings: enStrings,
    plans: {
      premium: { '1m': '1 month', '3m': '3 months', '6m': '6 months', '12m': '12 months' },
      stars: { s50: '50 Stars', s100: '100 Stars', s200: '200 Stars' },
      gifts: { quote: 'Request a quote' },
      boost: { quote: 'Request a quote' },
      number: { quote: 'Request a quote' },
      members: { quote: 'Request a quote' }
    },
    premiumFeatures: ['1 / 3 / 6 / 12 months', 'Activated on your own account', 'No password or code needed'],
    starsFeatures: ['From 50 to 200 Stars', 'Instant top-up', 'Works in every bot'],
    mockPrice: '$24.15',
    orderMessage: 'Hello 👋\nMy order from the website:\nService: {service}\nPlan: {plan}\nQuantity: {qty}\nTotal: {total}\n{extra}',
    compare: [
      { label: 'Price', us: 'Lowest — direct, no middlemen', them: 'Average to expensive' },
      { label: 'Delivery', us: 'Automatic, within seconds', them: 'Manual, hours' },
      { label: 'Support', us: '24/7 human operators', them: 'Business hours, slow' },
      { label: 'Security', us: 'No password, no login code', them: 'Sometimes ask for password' },
      { label: 'Guarantee', us: '100% money-back', them: 'Limited or none' },
      { label: 'Price transparency', us: 'Every plan listed on site', them: 'Hidden until payment' }
    ],
    guide: [
      { title: 'Telegram ID', desc: 'Just your username — that’s all we need.' },
      { title: 'Payment method', desc: 'Card, local gateway or USDT — your choice.' },
      { title: 'No password', desc: 'We never ask for passwords or login codes.' },
      { title: 'Any plan', desc: 'Not listed? Ask the bot for a custom quote.' }
    ],
    proof: [
      { name: 'Mehdi', city: 'Tehran', item: '6 months Premium' },
      { name: 'Sara', city: 'Isfahan', item: '200 Stars' },
      { name: 'Hossein', city: 'Shiraz', item: '3 months Premium' },
      { name: 'Nazanin', city: 'Tabriz', item: '100 Stars' },
      { name: 'Ali', city: 'Mashhad', item: '12 months Premium' },
      { name: 'Ahmed', city: 'Dubai', item: 'Channel boost quote' }
    ],
    faqExtra: [
      { q: 'Is the website price the final price?', a: 'The site shows a live estimate; the final price is confirmed inside the bot before you pay.' },
      { q: 'How do discount codes work?', a: 'Enter the code in the order builder and press Apply — the total drops and the code is attached to your bot message.' },
      { q: 'Is it activated on my own account?', a: 'Yes, on your own account. Just make sure the target username is correct.' },
      { q: 'How are payments verified?', a: 'Receipts are verified automatically in the bot and support stays with you until delivery.' }
    ]
  };

  /* ───────────────────────────── العربية ───────────────────────────── */
  const arStrings = {
    'services.priceInBot': 'السعر في الروبوت',
    'services.quote': 'استعلام عن السعر',
    'currency.label': 'العملة',
    'currency.toman': 'تومان',
    'currency.usd': 'دولار',

    'offer.pill': 'عرض اليوم',
    'offer.title': 'خصم ١٠٪ على كل الطلبات',
    'offer.code': 'كود الخصم',
    'offer.ends': 'ينتهي بعد',
    'offer.copy': 'نسخ الكود',

    'order.step1': 'اختيار الخدمة',
    'order.step2': 'بيانات التسليم',
    'order.next': 'الخطوة التالية',
    'order.back': 'رجوع',
    'order.target': 'معرّف تيليجرام المستهدف (اختياري)',
    'order.targetPh': '@username',
    'order.payment': 'طريقة الدفع',
    'order.paymentCard': 'تحويل بطاقة',
    'order.paymentGateway': 'بوابة محلية',
    'order.paymentUsdt': 'تيثر (TRC20)',
    'order.paymentStars': 'نجوم',
    'order.note': 'ملاحظة (اختياري)',
    'order.notePh': 'مثلاً: التفعيل قبل الساعة ١٠',
    'order.code': 'كود الخصم',
    'order.codePh': 'مثلاً DIGITAL10',
    'order.codeApply': 'تطبيق',
    'order.codeOk': 'تم تطبيق الخصم ✅',
    'order.codeBad': 'هذا الكود غير صالح',
    'order.codeHint': 'احصل على الأكواد من قناة @digitalxsh.',
    'order.subtotal': 'المجموع',
    'order.volume': 'خصم الكمية',
    'order.discount': 'كود الخصم',
    'order.totalLabel': 'المبلغ النهائي (تقديري)',
    'order.savings': 'توفيرك',
    'order.inBot': 'سعر هذه الخدمة لحظي ويُعلن في الروبوت.',

    'compare.kicker': 'مقارنة',
    'compare.title': 'لماذا ديجيتال إكس ش؟',
    'compare.sub': 'نفس الخدمة بسعر وتسليم أفضل.',
    'compare.us': 'ديجيتال إكس ش',
    'compare.others': 'متاجر أخرى',

    'qr.title': 'امسح واطلب',
    'qr.sub': 'وجّه كاميرا هاتفك إلى الكود ليُفتح الروبوت فوراً.',
    'qr.share': 'مشاركة',
    'qr.copied': 'تم نسخ الرابط ✅',
    'qr.open': 'فتح الروبوت',

    'guide.title': 'قبل الشراء',
    'guide.sub': 'أربعة أشياء فقط — لا أكثر!',

    'ui.totalAria': 'إجمالي الطلب',
    'proof.justNow': 'الآن',
    'proof.ago': 'دقيقة',
    'offer.copied': 'تم نسخ كود الخصم ✅',
    'order.codeApplied': 'الكود المطبق',
    'order.recap': 'ملخص الطلب'
  };

  const ar = {
    strings: arStrings,
    plans: {
      premium: { '1m': 'شهر واحد', '3m': '٣ أشهر', '6m': '٦ أشهر', '12m': '١٢ شهراً' },
      stars: { s50: '٥٠ نجمة', s100: '١٠٠ نجمة', s200: '٢٠٠ نجمة' },
      gifts: { quote: 'استعلام عن السعر' },
      boost: { quote: 'استعلام عن السعر' },
      number: { quote: 'استعلام عن السعر' },
      members: { quote: 'استعلام عن السعر' }
    },
    premiumFeatures: ['١ / ٣ / ٦ / ١٢ شهراً', 'يُفعَّل على حسابك الشخصي', 'بدون كلمة مرور أو رمز'],
    starsFeatures: ['من ٥٠ إلى ٢٠٠ نجمة', 'إيداع فوري', 'تعمل في كل الروبوتات'],
    mockPrice: '$24.15',
    orderMessage: 'مرحباً 👋\nطلب من الموقع:\nالخدمة: {service}\nالباقة: {plan}\nالعدد: {qty}\nالمبلغ: {total}\n{extra}',
    compare: [
      { label: 'السعر', us: 'الأرخص، بدون وسطاء', them: 'متوسط إلى مرتفع' },
      { label: 'التسليم', us: 'تلقائي في ثوانٍ', them: 'يدوي، ساعات' },
      { label: 'الدعم', us: '٢٤/٧ مع موظفين حقيقيين', them: 'أوقات العمل وبطيء' },
      { label: 'الأمان', us: 'بدون كلمة مرور أو رمز', them: 'قد يطلبون كلمة المرور' },
      { label: 'الضمان', us: 'استرداد كامل ١٠٠٪', them: 'محدود أو غير موجود' },
      { label: 'شفافية السعر', us: 'كل الباقات على الموقع', them: 'السعر مخفي حتى الدفع' }
    ],
    guide: [
      { title: 'معرّف تيليجرام', desc: 'اسم المستخدم فقط، وهذا كل شيء.' },
      { title: 'طريقة الدفع', desc: 'بطاقة أو بوابة محلية أو USDT.' },
      { title: 'بدون كلمة مرور', desc: 'لا نطلب كلمة المرور أو رمز الدخول أبداً.' },
      { title: 'أي باقة', desc: 'إن لم تجد باقتك، اطلب عرضاً من الروبوت.' }
    ],
    proof: [
      { name: 'مهدي', city: 'طهران', item: 'بريميوم ٦ أشهر' },
      { name: 'سارة', city: 'أصفهان', item: '٢٠٠ نجمة' },
      { name: 'حسين', city: 'شيراز', item: 'بريميوم ٣ أشهر' },
      { name: 'نازنين', city: 'تبريز', item: '١٠٠ نجمة' },
      { name: 'علي', city: 'مشهد', item: 'بريميوم ١٢ شهراً' },
      { name: 'أحمد', city: 'دبي', item: 'استعلام بوست قناة' }
    ],
    faqExtra: [
      { q: 'هل سعر الموقع هو السعر النهائي؟', a: 'الموقع يعرض سعراً تقديرياً محدثاً، ويُؤكَّد السعر النهائي داخل الروبوت قبل الدفع.' },
      { q: 'كيف يعمل كود الخصم؟', a: 'أدخل الكود في منشئ الطلب واضغط «تطبيق» — ينخفض المبلغ ويُرفق الكود برسالة الروبوت.' },
      { q: 'هل يُفعَّل على حسابي؟', a: 'نعم على حسابك الشخصي، فقط تأكد من صحة المعرّف المستهدف.' },
      { q: 'كيف يُتحقق من الدفع؟', a: 'يُتحقق من الإيصال تلقائياً في الروبوت ويبقى الدعم معك حتى التسليم.' }
    ]
  };

  const packs = { fa, en, ar };

  Object.keys(packs).forEach((lang) => {
    const target = I[lang];
    const src = packs[lang];
    if (!target) return;

    /* strings */
    target.strings = Object.assign(target.strings || {}, src.strings);

    /* plan labels (price list changed in v1.1) */
    target.plans = target.plans || {};
    Object.keys(src.plans).forEach((svcId) => {
      target.plans[svcId] = Object.assign(target.plans[svcId] || {}, src.plans[svcId]);
    });

    /* service feature bullets + mock price + order message */
    if (target.svc && target.svc.premium) target.svc.premium.f = src.premiumFeatures;
    if (target.svc && target.svc.stars) target.svc.stars.f = src.starsFeatures;
    target.strings['mock.price'] = src.mockPrice;
    target.orderMessage = src.orderMessage;

    /* new sections */
    target.compare = src.compare;
    target.guide = src.guide;
    target.proof = src.proof;

    /* extra FAQ (v1.1) appended once */
    if (Array.isArray(target.faq) && !target.faq.__v11) {
      target.faq = target.faq.concat(src.faqExtra);
      Object.defineProperty(target.faq, '__v11', { value: true, enumerable: false });
    }
  });
})();
