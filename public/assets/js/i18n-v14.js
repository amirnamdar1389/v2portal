/* ==========================================================================
   DigitalXSh — i18n v1.4.0 additions (live prices)
   Loaded after i18n-v12.js; adds the "live rates" strings for all 5 languages.
   ========================================================================== */
(function () {
  'use strict';

  const I = window.DXS_I18N;
  if (!I) return;

  const FA = {
    'live.title': 'نرخ لحظه‌ای',
    'live.gram': 'نرخ استارز',
    'live.star': 'استارز',
    'live.hint': 'نرخ استارز از API زنده خوانده می‌شود و هر ۵ دقیقه به‌روز می‌شود.',
    'live.badge': 'نرخ زنده',
    'live.updated': 'به‌روزرسانی',
    'live.stale': 'نرخ موقتاً از حافظه — اتصال بازار در حال بازیابی است',
    'order.paymentStars': 'استارز (غیرفعال)'
  };

  const EN = {
    'live.title': 'Live rates',
    'live.gram': 'Stars rate',
    'live.star': 'Stars',
    'live.hint': 'Gram and Stars prices are read from a live API and refresh every 5 minutes.',
    'live.badge': 'live price',
    'live.updated': 'updated',
    'live.stale': 'temporarily cached — reconnecting to the market feed',
    'order.paymentStars': 'Stars (disabled)'
  };

  const AR = {
    'live.title': 'السعر المباشر',
    'live.gram': 'سعر النجوم',
    'live.star': 'نجوم',
    'live.hint': 'تُقرأ أسعار الجرام والنجوم من واجهة مباشرة وتُحدَّث كل ٥ دقائق.',
    'live.badge': 'سعر مباشر',
    'live.updated': 'آخر تحديث',
    'live.stale': 'سعر مؤقت من الذاكرة — جارٍ إعادة الاتصال',
    'order.paymentStars': 'النجوم (معطّل)'
  };

  const KO = {
    'live.title': '실시간 시세',
    'live.gram': '스타 시세',
    'live.star': '스타',
    'live.hint': '그램과 스타 가격은 실시간 API에서 읽으며 5분마다 갱신됩니다.',
    'live.badge': '실시간 가격',
    'live.updated': '업데이트',
    'live.stale': '일시적으로 캐시된 시세 — 시장 연결 복구 중',
    'order.paymentStars': '스타 (사용 안 함)'
  };

  const ZH = {
    'live.title': '实时价格',
    'live.gram': 'STARS',
    'live.star': '星星',
    'live.hint': 'GRAM 与星星价格来自实时 API，每 5 分钟刷新一次。',
    'live.badge': '实时价格',
    'live.updated': '更新',
    'live.stale': '暂时使用缓存价格 — 正在重新连接行情',
    'order.paymentStars': '星星（已停用）'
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
