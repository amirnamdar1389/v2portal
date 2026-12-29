/* ==========================================================================
   DigitalXSh — v1.2.0 strings overlay
   منو، نوار اعتماد، معرفی سرویس‌ها در مگامنو و عنوان صفحه‌های جدید
   (روی DXS_I18N هر ۵ زبان سوار می‌شود؛ فایل‌های قبلی دست‌نخورده می‌مانند)
   ========================================================================== */
(function () {
  'use strict';
  const I = window.DXS_I18N;
  if (!I) return;

  const FA = {
    'services.priceInBot': 'قیمت توافقی — در ربات',
    'services.quote': 'استعلام قیمت توافقی',
    'nav.menu': 'منو',
    'nav.pages': 'صفحات',
    'nav.company': 'شرکت',
    'trust.official': 'فعال‌سازی رسمی',
    'trust.officialSub': 'بدون ریسک محدودیت',
    'trust.instant': 'تحویل آنی',
    'trust.instantSub': 'چند ثانیه تا فعال‌سازی',
    'trust.refund': 'ضمانت بازگشت وجه',
    'trust.refundSub': 'اگر انجام نشد، پول برمی‌گردد',
    'trust.langs': '۵ زبان',
    'trust.langsSub': 'فارسی · EN · AR · KO · 中文',
    'mega.premiumSub': '۱ تا ۱۲ ماهه — روی اکانت خودتان',
    'mega.starsSub': '۵۰ تا ۲۰۰ استار — لحظه‌ای',
    'mega.giftsSub': 'قیمت توافقی — در ربات',
    'mega.boostSub': 'قیمت توافقی — در ربات',
    'mega.numberSub': 'قیمت توافقی — در ربات',
    'mega.membersSub': 'قیمت توافقی — در ربات',
    'page.about.title': 'درباره ما',
    'page.about.nav': 'درباره ما',
    'page.team.title': 'همکاران و تیم',
    'page.guides.title': 'آموزش خرید',
    'page.faq.title': 'سوالات متداول',
    'page.track.title': 'پیگیری سفارش',
    'page.status.title': 'وضعیت سرویس',
    'page.refund.title': 'ضمانت و بازگشت وجه',
    'page.terms.title': 'قوانین و مقررات',
    'page.privacy.title': 'حریم خصوصی',
    'page.contact.title': 'تماس با ما'
  };

  const EN = {
    'services.priceInBot': 'Negotiable — in the bot',
    'services.quote': 'Ask for a quote',
    'nav.menu': 'Menu',
    'nav.pages': 'Pages',
    'nav.company': 'Company',
    'trust.official': 'Official activation',
    'trust.officialSub': 'No restriction risk',
    'trust.instant': 'Instant delivery',
    'trust.instantSub': 'Seconds to activate',
    'trust.refund': 'Money-back guarantee',
    'trust.refundSub': 'Refunded if we fail',
    'trust.langs': '5 languages',
    'trust.langsSub': 'FA · EN · AR · KO · 中文',
    'mega.premiumSub': '1–12 months — on your own account',
    'mega.starsSub': '50 to 200 Stars — instantly',
    'mega.giftsSub': 'Negotiable — inside the bot',
    'mega.boostSub': 'Negotiable — inside the bot',
    'mega.numberSub': 'Negotiable — inside the bot',
    'mega.membersSub': 'Negotiable — inside the bot',
    'page.about.title': 'About us',
    'page.about.nav': 'About',
    'page.team.title': 'Team & collaborators',
    'page.guides.title': 'Buying guide',
    'page.faq.title': 'FAQ',
    'page.track.title': 'Track order',
    'page.status.title': 'Service status',
    'page.refund.title': 'Guarantee & refunds',
    'page.terms.title': 'Terms of service',
    'page.privacy.title': 'Privacy policy',
    'page.contact.title': 'Contact us'
  };

  const AR = {
    'services.priceInBot': 'سعر بالاتفاق — في البوت',
    'services.quote': 'اطلب عرض سعر',
    'nav.menu': 'القائمة',
    'nav.pages': 'الصفحات',
    'nav.company': 'الشركة',
    'trust.official': 'تنشيط رسمي',
    'trust.officialSub': 'بدون خطر الحظر',
    'trust.instant': 'تسليم فوري',
    'trust.instantSub': 'ثوانٍ حتى التنشيط',
    'trust.refund': 'ضمان استرداد المال',
    'trust.refundSub': 'إن لم ننجح يُعاد المال',
    'trust.langs': 'خمسة لغات',
    'trust.langsSub': 'الفارسية · EN · AR · KO · 中文',
    'mega.premiumSub': 'من شهر إلى ۱۲ شهراً — على حسابك',
    'mega.starsSub': 'من ٥٠ إلى ٢٠٠ نجمة — فوراً',
    'mega.giftsSub': 'سعر بالاتفاق — داخل البوت',
    'mega.boostSub': 'سعر بالاتفاق — داخل البوت',
    'mega.numberSub': 'سعر بالاتفاق — داخل البوت',
    'mega.membersSub': 'سعر بالاتفاق — داخل البوت',
    'page.about.title': 'من نحن',
    'page.about.nav': 'من نحن',
    'page.team.title': 'الفريق والمتعاونون',
    'page.guides.title': 'دليل الشراء',
    'page.faq.title': 'الأسئلة الشائعة',
    'page.track.title': 'تتبع الطلب',
    'page.status.title': 'حالة الخدمة',
    'page.refund.title': 'الضمان واسترداد المال',
    'page.terms.title': 'الشروط والأحكام',
    'page.privacy.title': 'سياسة الخصوصية',
    'page.contact.title': 'اتصل بنا'
  };

  const KO = {
    'nav.menu': '메뉴',
    'nav.pages': '페이지',
    'nav.company': '회사',
    'trust.official': '공식 활성화',
    'trust.officialSub': '제한 위험 없음',
    'trust.instant': '즉시 전달',
    'trust.instantSub': '몇 초 안에 활성화',
    'trust.refund': '환불 보장',
    'trust.refundSub': '실패 시 전액 환불',
    'trust.langs': '5개 언어',
    'trust.langsSub': 'FA · EN · AR · KO · 中文',
    'mega.premiumSub': '1~12개월 — 본인 계정에',
    'mega.starsSub': '50~200 스타 — 즉시',
    'mega.giftsSub': '협의 가격 — 봇에서',
    'mega.boostSub': '협의 가격 — 봇에서',
    'mega.numberSub': '협의 가격 — 봇에서',
    'mega.membersSub': '협의 가격 — 봇에서',
    'page.about.title': '회사 소개',
    'page.about.nav': '회사 소개',
    'page.team.title': '팀과 협력사',
    'page.guides.title': '구매 가이드',
    'page.faq.title': '자주 묻는 질문',
    'page.track.title': '주문 조회',
    'page.status.title': '서비스 상태',
    'page.refund.title': '보장 및 환불',
    'page.terms.title': '이용약관',
    'page.privacy.title': '개인정보 처리방침',
    'page.contact.title': '문의하기'
  };

  const ZH = {
    'nav.menu': '菜单',
    'nav.pages': '页面',
    'nav.company': '公司',
    'trust.official': '官方激活',
    'trust.officialSub': '无封号风险',
    'trust.instant': '即时发货',
    'trust.instantSub': '数秒内激活',
    'trust.refund': '退款保障',
    'trust.refundSub': '失败即全额退款',
    'trust.langs': '5 种语言',
    'trust.langsSub': 'FA · EN · AR · KO · 中文',
    'mega.premiumSub': '1–12 个月 — 激活到你的账户',
    'mega.starsSub': '50–200 星星 — 即时',
    'mega.giftsSub': '协议价 — 机器人内',
    'mega.boostSub': '协议价 — 机器人内',
    'mega.numberSub': '协议价 — 机器人内',
    'mega.membersSub': '协议价 — 机器人内',
    'page.about.title': '关于我们',
    'page.about.nav': '关于我们',
    'page.team.title': '团队与合作伙伴',
    'page.guides.title': '购买指南',
    'page.faq.title': '常见问题',
    'page.track.title': '订单查询',
    'page.status.title': '服务状态',
    'page.refund.title': '保障与退款',
    'page.terms.title': '服务条款',
    'page.privacy.title': '隐私政策',
    'page.contact.title': '联系我们'
  };

  const apply = (code, dict) => {
    if (!I[code]) return;
    I[code].strings = Object.assign({}, I[code].strings || {}, dict);
  };

  apply('fa', FA);
  apply('en', EN);
  apply('ar', AR);
  apply('ko', KO);
  apply('zh', ZH);
})();
