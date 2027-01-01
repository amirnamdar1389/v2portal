"""۱۰۰ امکان تازهٔ نسخهٔ ۲.۰.۰ — موتور مشترک ربات، سایت، اپلیکیشن و پنل.

هر امکان یک کلید `f2_<key>` در جدول settings دارد (روشن = «1»).
برخلاف فهرست ۳۰ امکانی نسخهٔ ۱.۷، این‌ها همه «منطق واقعی» دارند:
قیمت‌گذاری، سبد، سفارش، اعلان، امنیت، سئو، اپلیکیشن و عملیات.

فقط به `Store` (sqlite) نیاز دارد تا در تست‌ها بدون شبکه اجرا شود.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import shutil
import sqlite3
import time
import zlib
from typing import Any, Callable

# ── تنظیمات پیش‌فرض (همه در جدول settings ذخیره می‌شوند) ───────────────────
DEFAULTS: dict[str, str] = {
    # قیمت‌گذاری
    "min_order_toman": "0",       # صفر = بدون حداقل
    "max_item_qty": "500",
    "round_total_to": "1000",
    "bundle_pct": "3",
    "express_fee": "15000",
    "priority_fee": "10000",
    "discount_cap_pct": "45",
    "free_over_toman": "200000",
    "night_pct": "4",
    "night_range": "1-6",
    "weekend_pct": "3",
    "first_bundle_min": "100000",
    "quote_lock_ttl": "600",
    "gift_at_qty": "5",
    "wallet_pay_pct": "2",
    "crypto_pay_pct": "1",
    "vat_pct": "0",
    "service_fee_pct": "0",
    "tier_rules2": "3:2,5:4,10:7,25:10",
    "psych_step": "1000",
    # سبد
    "dupe_window": "120",
    "stock_reserve_min": "30",
    "cart_max_items": "20",
    # سفارش
    "auto_approve_limit": "2000000",
    "eta_hours": "6",
    "sla_hours": "24",
    "warranty_days": "7",
    "satisfaction_days": "3",
    "reorder_pct": "2",
    "escalate_hours": "24",
    # اعلان
    "digest_hour2": "9",
    "milestone_step": "100",
    "weekly_day": "5",
    # امنیت
    "ip_limit_per_min": "90",
    "login_attempts": "5",
    "login_lock_min": "15",
    "device_limit": "6",
    "session_days": "14",
    "verify_code_ttl": "300",
    # سئو
    "seo_brand": "دیجیتال ایکس‌ش",
    "seo_keywords": "خرید تلگرام پریمیوم,خرید استارز تلگرام,کارت ولت تلگرام,اشتراک پریمیوم,تلگرام استارز",
    "og_image": "/assets/img/og-default.png",
    # اپ
    "app_name": "DigitalXSh",
    "app_langs": "fa,en,ar",
    "app_default_lang": "fa",
    "app_theme": "auto",
}

# ── ۱۰۰ امکان ──────────────────────────────────────────────────────────────
# hook: quote | cart | order | notify | security | content | app | ops
FEATURES: list[dict[str, Any]] = [
    # ───────────────────────────────────────────── قیمت‌گذاری (۲۰)
    {"key": "min_order", "group": "قیمت‌گذاری", "fa": "حداقل مبلغ سفارش",
     "desc": "سفارش‌های زیر سقف تعیین‌شده ثبت نمی‌شوند و خریدار پیام راهنما می‌بیند.",
     "hook": "quote", "default": 1},
    {"key": "max_item_qty", "group": "قیمت‌گذاری", "fa": "سقف تعداد هر محصول",
     "desc": "از سفارش‌های غیرواقعی (مثلاً ۵۰۰ عدد) جلوگیری می‌کند.",
     "hook": "quote", "default": 1},
    {"key": "round_total", "group": "قیمت‌گذاری", "fa": "رند کردن مبلغ نهایی",
     "desc": "مبلغ قابل پرداخت به نزدیک‌ترین هزار تومان رند می‌شود تا اشتباه واریز کم شود.",
     "hook": "quote", "default": 1},
    {"key": "psych_price", "group": "قیمت‌گذاری", "fa": "قیمت روانی (…۹۰۰)",
     "desc": "نمایش قیمت با پایان ۹۰۰ برای جذابیت بیشتر در کارت محصول.",
     "hook": "quote", "default": 0},
    {"key": "bundle_off", "group": "قیمت‌گذاری", "fa": "تخفیف خرید ترکیبی",
     "desc": "اگر سبد بیش از یک محصول داشته باشد، درصد تخفیف اضافه می‌گیرد.",
     "hook": "quote", "default": 1},
    {"key": "express_fee", "group": "قیمت‌گذاری", "fa": "تحویل فوری (کارمزد)",
     "desc": "گزینهٔ «فوری» با کارمزد مشخص، سفارش را جلو صف می‌برد.",
     "hook": "quote", "default": 1},
    {"key": "priority_fee", "group": "قیمت‌گذاری", "fa": "صف اولویت‌دار پرداختی",
     "desc": "خریدار می‌تواند با کارمزد، سفارشش را اول صف ببرد.",
     "hook": "quote", "default": 1},
    {"key": "coupon_stack", "group": "قیمت‌گذاری", "fa": "جمع کوپن با تخفیف تعداد",
     "desc": "وقتی روشن باشد کوپن و تخفیف پلکانی با هم جمع می‌شوند، وگرنه بیشترین اعمال می‌شود.",
     "hook": "quote", "default": 1},
    {"key": "discount_cap", "group": "قیمت‌گذاری", "fa": "سقف تخفیف هر سفارش",
     "desc": "جمع همهٔ تخفیف‌ها از درصد تعیین‌شده بالاتر نمی‌رود.",
     "hook": "quote", "default": 1},
    {"key": "free_over", "group": "قیمت‌گذاری", "fa": "تحویل فوری رایگان بالای سقف",
     "desc": "خریدهای بالای مبلغ مشخص، کارمزد فوری نمی‌دهند.",
     "hook": "quote", "default": 1},
    {"key": "night_discount", "group": "قیمت‌گذاری", "fa": "تخفیف شبانه",
     "desc": "در بازهٔ ۱ تا ۶ بامداد درصد تخفیف خودکار اعمال می‌شود.",
     "hook": "quote", "default": 0},
    {"key": "weekend_boost", "group": "قیمت‌گذاری", "fa": "تخفیف آخر هفته",
     "desc": "پنجشنبه و جمعه تخفیف اضافه برای افزایش فروش.",
     "hook": "quote", "default": 0},
    {"key": "first_bundle", "group": "قیمت‌گذاری", "fa": "پاداش اولین خرید بزرگ",
     "desc": "اولین سفارش بالای سقف، تخفیف بیشتری می‌گیرد.",
     "hook": "quote", "default": 1},
    {"key": "price_lock", "group": "قیمت‌گذاری", "fa": "قفل ۱۰ دقیقه‌ای قیمت",
     "desc": "قیمت لحظهٔ افزودن به سبد تا پایان پرداخت برای خریدار ثابت می‌ماند.",
     "hook": "quote", "default": 1},
    {"key": "qty_gift", "group": "قیمت‌گذاری", "fa": "هدیهٔ تعداد",
     "desc": "خرید بالای تعداد مشخص، یک عدد هدیه می‌گیرد (در تحویل ثبت می‌شود).",
     "hook": "quote", "default": 0},
    {"key": "wallet_pay_off", "group": "قیمت‌گذاری", "fa": "تخفیف پرداخت با کیف پول",
     "desc": "پرداخت از موجودی کیف پول، درصد تخفیف دارد (کارمزد درگاه کم می‌شود).",
     "hook": "quote", "default": 1},
    {"key": "crypto_pay_off", "group": "قیمت‌گذاری", "fa": "تخفیف پرداخت رمزارز",
     "desc": "پرداخت با آبان/رمزارز درصد تخفیف کوچک می‌گیرد.",
     "hook": "quote", "default": 0},
    {"key": "vat", "group": "قیمت‌گذاری", "fa": "مالیات بر ارزش افزوده",
     "desc": "درصد مالیات به فاکتور اضافه و در فاکتور چاپی جدا نشان داده می‌شود.",
     "hook": "quote", "default": 0},
    {"key": "service_fee", "group": "قیمت‌گذاری", "fa": "کارمزد خدمات",
     "desc": "درصد کارمزد خدمات روی فاکتور، برای کسب‌وکارهای دارای هزینهٔ عملیات.",
     "hook": "quote", "default": 0},
    {"key": "tier_plus", "group": "قیمت‌گذاری", "fa": "پلکان تعداد پیشرفته",
     "desc": "چهار پلهٔ تخفیف (۳/۵/۱۰/۲۵ عدد) با درصدهای قابل تنظیم.",
     "hook": "quote", "default": 1},

    # ───────────────────────────────────────────── سبد و پرداخت (۱۲)
    {"key": "server_cart", "group": "سبد و پرداخت", "fa": "سبد متصل به حساب",
     "desc": "سبد خرید در سرور ذخیره می‌شود و بین موبایل و دسکتاپ مشترک است.",
     "hook": "cart", "default": 1},
    {"key": "guest_checkout", "group": "سبد و پرداخت", "fa": "خرید مهمان",
     "desc": "خرید بدون ساخت حساب، فقط با آیدی تلگرام یا شماره تماس.",
     "hook": "cart", "default": 1},
    {"key": "phone_required", "group": "سبد و پرداخت", "fa": "شمارهٔ تماس اجباری",
     "desc": "برای پیگیری سفارش، شمارهٔ تماس معتبر لازم است.",
     "hook": "cart", "default": 0},
    {"key": "email_receipt", "group": "سبد و پرداخت", "fa": "رسید ایمیلی",
     "desc": "در صورت وارد کردن ایمیل، خلاصهٔ سفارش برای خریدار ارسال می‌شود.",
     "hook": "cart", "default": 0},
    {"key": "order_note", "group": "سبد و پرداخت", "fa": "یادداشت سفارش",
     "desc": "خریدار می‌تواند توضیح دلخواه (آیدی، ساعت تحویل…) بنویسد.",
     "hook": "cart", "default": 1},
    {"key": "terms_accept", "group": "سبد و پرداخت", "fa": "پذیرش قوانین",
     "desc": "تیک پذیرش قوانین قبل از پرداخت، برای کاهش اختلاف.",
     "hook": "cart", "default": 0},
    {"key": "dupe_guard", "group": "سبد و پرداخت", "fa": "ضد سفارش تکراری",
     "desc": "دو سفارش یکسان در بازهٔ کوتاه، دومی به‌عنوان تکراری علامت می‌خورد.",
     "hook": "cart", "default": 1},
    {"key": "stock_reserve", "group": "سبد و پرداخت", "fa": "رزرو موقت موجودی",
     "desc": "به مدت ۳۰ دقیقه موجودی برای خریدار نگه داشته می‌شود.",
     "hook": "cart", "default": 1},
    {"key": "cart_share", "group": "سبد و پرداخت", "fa": "اشتراک لینک سبد",
     "desc": "لینک سبد قابل کپی و اشتراک است؛ هر کس باز کند همان اقلام را می‌بیند.",
     "hook": "cart", "default": 1},
    {"key": "quick_reorder", "group": "سبد و پرداخت", "fa": "سفارش مجدد یک‌کلیکی",
     "desc": "از تاریخچهٔ سفارش، همان سبد با یک دکمه دوباره ساخته می‌شود.",
     "hook": "cart", "default": 1},
    {"key": "price_alert", "group": "سبد و پرداخت", "fa": "هشدار کاهش قیمت",
     "desc": "خریدار روی محصول زنگ می‌زند و با کاهش قیمت خبر می‌گیرد.",
     "hook": "cart", "default": 1},
    {"key": "cart_expiry", "group": "سبد و پرداخت", "fa": "انقضای سبد",
     "desc": "سبدهای رهاشده پس از ۷ روز پاک می‌شوند تا قیمت کهنه فروخته نشود.",
     "hook": "cart", "default": 1},

    # ───────────────────────────────────────────── سفارش (۱۶)
    {"key": "auto_approve", "group": "سفارش", "fa": "تأیید خودکار سفارش کوچک",
     "desc": "سفارش‌های زیر سقف بدون دخالت ادمین تأیید می‌شوند.",
     "hook": "order", "default": 1},
    {"key": "manual_gate", "group": "سفارش", "fa": "دروازهٔ تأیید دستی",
     "desc": "سفارش‌های بالای سقف حتماً به تأیید ادمین می‌روند.",
     "hook": "order", "default": 1},
    {"key": "auto_deliver", "group": "سفارش", "fa": "تحویل خودکار محصول دیجیتال",
     "desc": "محصولات دارای متن تحویل، بلافاصله پس از تأیید پرداخت تحویل می‌شوند.",
     "hook": "order", "default": 1},
    {"key": "eta", "group": "سفارش", "fa": "زمان تقریبی تحویل",
     "desc": "کارت سفارش زمان تقریبی تحویل را نشان می‌دهد.",
     "hook": "order", "default": 1},
    {"key": "auto_tag", "group": "سفارش", "fa": "برچسب خودکار سفارش",
     "desc": "برچسب «VIP / حجیم / فوری» بر اساس مبلغ و تعداد.",
     "hook": "order", "default": 1},
    {"key": "sla_timer", "group": "سفارش", "fa": "تایمر SLA",
     "desc": "سفارش‌های عقب‌افتاده در پنل با رنگ قرمز و هشدار نشان داده می‌شوند.",
     "hook": "order", "default": 1},
    {"key": "receipt_text", "group": "سفارش", "fa": "رسید متنی قابل کپی",
     "desc": "رسید آمادهٔ ارسال به مشتری با کد سفارش و مبلغ.",
     "hook": "order", "default": 1},
    {"key": "invoice_html", "group": "سفارش", "fa": "فاکتور چاپی",
     "desc": "صفحهٔ فاکتور ساده و قابل چاپ برای هر سفارش.",
     "hook": "order", "default": 1},
    {"key": "track_share", "group": "سفارش", "fa": "لینک عمومی پیگیری",
     "desc": "لینک `/track?code=…` که خریدار می‌تواند برای دوستش بفرستد.",
     "hook": "order", "default": 1},
    {"key": "reorder_discount", "group": "سفارش", "fa": "تخفیف سفارش مجدد",
     "desc": "خرید دوم به بعد از همان محصول، درصد تخفیف وفاداری سفارشی می‌گیرد.",
     "hook": "order", "default": 1},
    {"key": "partial_refund", "group": "سفارش", "fa": "مرجوعی جزئی",
     "desc": "امکان برگشت بخشی از مبلغ (مثلاً یک عدد از پنج عدد).",
     "hook": "order", "default": 1},
    {"key": "warranty", "group": "سفارش", "fa": "گارانتی ۷ روزه",
     "desc": "در بازهٔ گارانتی، تیکت جایگزینی/رفع مشکل خودکار اولویت می‌گیرد.",
     "hook": "order", "default": 1},
    {"key": "replacement", "group": "سفارش", "fa": "جایگزینی محصول",
     "desc": "ثبت درخواست جایگزینی با یک دکمه در کارت سفارش.",
     "hook": "order", "default": 1},
    {"key": "escalation", "group": "سفارش", "fa": "ارجاع خودکار تیکت",
     "desc": "تیکت بی‌پاسخ بعد از ۲۴ ساعت به ادمین ارشد ارجاع می‌شود.",
     "hook": "order", "default": 1},
    {"key": "satisfaction_follow", "group": "سفارش", "fa": "پیگیری رضایت",
     "desc": "۳ روز بعد از تحویل، پیام رضایت‌سنجی ارسال می‌شود.",
     "hook": "order", "default": 1},
    {"key": "bulk_import", "group": "سفارش", "fa": "ثبت گروهی سفارش",
     "desc": "آپلود CSV سفارش‌ها برای ثبت دسته‌ای در پنل.",
     "hook": "order", "default": 1},

    # ───────────────────────────────────────────── اعلان‌ها (۱۰)
    {"key": "order_push", "group": "اعلان‌ها", "fa": "اعلان وضعیت به خریدار",
     "desc": "هر تغییر وضعیت، پیام کوتاه با دکمهٔ پیگیری می‌فرستد.",
     "hook": "notify", "default": 1},
    {"key": "admin_alert", "group": "اعلان‌ها", "fa": "هشدار سفارش تازه",
     "desc": "سفارش جدید فوراً در چت ادمین ظاهر می‌شود.",
     "hook": "notify", "default": 1},
    {"key": "low_stock_push", "group": "اعلان‌ها", "fa": "هشدار موجودی کم",
     "desc": "وقتی موجودی به آستانه برسد، ادمین خبردار می‌شود.",
     "hook": "notify", "default": 1},
    {"key": "daily_report", "group": "اعلان‌ها", "fa": "گزارش روزانه",
     "desc": "خلاصهٔ فروش روز در ساعت مشخص.",
     "hook": "notify", "default": 1},
    {"key": "weekly_report", "group": "اعلان‌ها", "fa": "گزارش هفتگی",
     "desc": "روند هفته با مقایسهٔ هفتهٔ قبل.",
     "hook": "notify", "default": 1},
    {"key": "milestone", "group": "اعلان‌ها", "fa": "تبریک مایل‌استون",
     "desc": "هر ۱۰۰ سفارش موفق، پیام تبریک و آمار به ادمین.",
     "hook": "notify", "default": 1},
    {"key": "restock_push", "group": "اعلان‌ها", "fa": "اعلان شارژ موجودی",
     "desc": "به خریداران قبلی همان محصول، شارژ موجودی اطلاع داده می‌شود.",
     "hook": "notify", "default": 1},
    {"key": "price_drop_push", "group": "اعلان‌ها", "fa": "اعلان کاهش قیمت",
     "desc": "به دارندگان هشدار قیمت، کاهش قیمت اطلاع داده می‌شود.",
     "hook": "notify", "default": 1},
    {"key": "referral_notify", "group": "اعلان‌ها", "fa": "اعلان دعوت موفق",
     "desc": "به معرف و خریدار، پاداش دعوت اطلاع داده می‌شود.",
     "hook": "notify", "default": 1},
    {"key": "report_cmd", "group": "اعلان‌ها", "fa": "دستور /report",
     "desc": "خلاصهٔ درون‌ربات از فروش، سفارش‌های باز و بهترین محصول.",
     "hook": "notify", "default": 1},

    # ───────────────────────────────────────────── امنیت (۱۲)
    {"key": "rate_guard", "group": "امنیت", "fa": "محدودیت نرخ پیام",
     "desc": "حداکثر تعداد پیام/کلیک در دقیقه برای هر کاربر.",
     "hook": "security", "default": 1},
    {"key": "ip_throttle", "group": "امنیت", "fa": "محدودیت IP",
     "desc": "حداکثر درخواست در دقیقه از هر IP برای APIهای سایت.",
     "hook": "security", "default": 1},
    {"key": "login_lock", "group": "امنیت", "fa": "قفل ورود",
     "desc": "بعد از چند تلاش ناموفق، ورود موقتاً قفل می‌شود.",
     "hook": "security", "default": 1},
    {"key": "admin_code", "group": "امنیت", "fa": "کد یک‌بارمصرف ادمین",
     "desc": "عملیات حساس (حذف/برگشت وجه) کد تأیید از چت ادمین می‌خواهد.",
     "hook": "security", "default": 1},
    {"key": "signed_webhook", "group": "امنیت", "fa": "وبهوک امضاشده",
     "desc": "پرداخت بدون امضای معتبر (HMAC) پذیرفته نمی‌شود.",
     "hook": "security", "default": 1},
    {"key": "audit_trail", "group": "امنیت", "fa": "ردپای کامل ادمین",
     "desc": "هر عمل ادمین با زمان و جزئیات ثبت می‌شود.",
     "hook": "security", "default": 1},
    {"key": "daily_cap", "group": "امنیت", "fa": "سقف خرید روزانه",
     "desc": "حداکثر تعداد سفارش هر کاربر در روز.",
     "hook": "security", "default": 1},
    {"key": "word_filter", "group": "امنیت", "fa": "فیلتر کلمات نامناسب",
     "desc": "تیکت و یادداشت سفارش با فهرست کلمات مسدود بررسی می‌شود.",
     "hook": "security", "default": 1},
    {"key": "session_limit", "group": "امنیت", "fa": "محدودیت نشست هم‌زمان",
     "desc": "بیش از تعداد مشخص دستگاه، ورود جدید رد می‌شود.",
     "hook": "security", "default": 1},
    {"key": "session_expiry", "group": "امنیت", "fa": "انقضای نشست",
     "desc": "نشست‌های سایت پس از چند روز خودکار بسته می‌شوند.",
     "hook": "security", "default": 1},
    {"key": "backup_encrypt", "group": "امنیت", "fa": "پشتیبان رمزدار",
     "desc": "پشتیبان‌ها با کلید محلی فشرده و امضا می‌شوند.",
     "hook": "security", "default": 1},
    {"key": "captcha_math", "group": "امنیت", "fa": "سؤال ضد ربات",
     "desc": "فرم تیکت/تماس یک جمع ساده می‌پرسد تا اسپم کم شود.",
     "hook": "security", "default": 1},

    # ───────────────────────────────────────────── سئو و محتوا (۱۲)
    {"key": "seo_sitemap", "group": "سئو و محتوا", "fa": "نقشهٔ سایت پویا",
     "desc": "همهٔ صفحات، خدمات، محصولات و مقالات با hreflang در sitemap.xml.",
     "hook": "content", "default": 1},
    {"key": "seo_robots", "group": "سئو و محتوا", "fa": "robots.txt هوشمند",
     "desc": "اجازهٔ خزش صفحات عمومی و مسدودسازی پنل‌ها و APIها.",
     "hook": "content", "default": 1},
    {"key": "seo_jsonld_org", "group": "سئو و محتوا", "fa": "داده‌ساختاری سازمان",
     "desc": "Organization + WebSite + SearchAction برای نمایش برند در گوگل.",
     "hook": "content", "default": 1},
    {"key": "seo_jsonld_product", "group": "سئو و محتوا", "fa": "داده‌ساختاری محصول",
     "desc": "Product + Offer + قیمت تومان برای نتایج خرید گوگل.",
     "hook": "content", "default": 1},
    {"key": "seo_faq", "group": "سئو و محتوا", "fa": "FAQ Schema",
     "desc": "پرسش‌های متداول با مارک‌آپ، شانس نمایش در پاسخ‌های گوگل.",
     "hook": "content", "default": 1},
    {"key": "seo_breadcrumb", "group": "سئو و محتوا", "fa": "Breadcrumb",
     "desc": "مسیر صفحه در نتایج گوگل و درون صفحه.",
     "hook": "content", "default": 1},
    {"key": "seo_hreflang", "group": "سئو و محتوا", "fa": "hreflang چندزبانه",
     "desc": "نسخهٔ فارسی/انگلیسی/عربی با تگ متقابل معرفی می‌شود.",
     "hook": "content", "default": 1},
    {"key": "seo_og", "group": "سئو و محتوا", "fa": "تصویر اشتراک‌گذاری",
     "desc": "OG/Twitter Card با تصویر اختصاصی برای هر صفحه.",
     "hook": "content", "default": 1},
    {"key": "seo_rss", "group": "سئو و محتوا", "fa": "خروجی RSS",
     "desc": "فید مقالات برای خوانندگان و ابزارهای محتوا.",
     "hook": "content", "default": 1},
    {"key": "seo_blog", "group": "سئو و محتوا", "fa": "وبلاگ محتوایی",
     "desc": "مقالات هدفمند کلیدواژه با لینک داخلی به صفحات فروش.",
     "hook": "content", "default": 1},
    {"key": "seo_internal_links", "group": "سئو و محتوا", "fa": "لینک‌سازی داخلی",
     "desc": "هر مقاله به محصول/خدمت مرتبط لینک می‌دهد (قدرت سئو).",
     "hook": "content", "default": 1},
    {"key": "seo_audit", "group": "سئو و محتوا", "fa": "بازرسی سئوی خودکار",
     "desc": "بررسی عنوان/توضیح/canonical/H1 هر صفحه با امتیاز و پیشنهاد.",
     "hook": "content", "default": 1},

    # ───────────────────────────────────────────── اپلیکیشن و UX (۱۲)
    {"key": "app_pwa", "group": "اپلیکیشن و UX", "fa": "نصب به‌عنوان اپ (PWA)",
     "desc": "manifest + service worker؛ اپ روی گوشی نصب و آفلاین باز می‌شود.",
     "hook": "app", "default": 1},
    {"key": "app_i18n", "group": "اپلیکیشن و UX", "fa": "چندزبانه (فا/EN/AR)",
     "desc": "تعویض زبان کامل با RTL/LTR خودکار.",
     "hook": "app", "default": 1},
    {"key": "app_theme", "group": "اپلیکیشن و UX", "fa": "تم روشن/تاریک",
     "desc": "حالت خودکار بر اساس سیستم + تعویض دستی.",
     "hook": "app", "default": 1},
    {"key": "app_splash", "group": "اپلیکیشن و UX", "fa": "صفحهٔ لودینگ",
     "desc": "اسپلش با لوگو و پیشرفت، بدون پرش محتوا.",
     "hook": "app", "default": 1},
    {"key": "app_skeleton", "group": "اپلیکیشن و UX", "fa": "اسکلت بارگذاری",
     "desc": "جای‌نگهدار کارت‌ها تا رسیدن داده (حس سرعت).",
     "hook": "app", "default": 1},
    {"key": "app_toast", "group": "اپلیکیشن و UX", "fa": "اعلان‌های شناور",
     "desc": "پیام موفقیت/خطا بدون بازکردن پنجره.",
     "hook": "app", "default": 1},
    {"key": "app_install", "group": "اپلیکیشن و UX", "fa": "دعوت به نصب",
     "desc": "بنر نصب اپ در موبایل با یک ضربه.",
     "hook": "app", "default": 1},
    {"key": "app_share", "group": "اپلیکیشن و UX", "fa": "اشتراک‌گذاری بومی",
     "desc": "اشتراک محصول/سفارش با Web Share API.",
     "hook": "app", "default": 1},
    {"key": "app_deeplink", "group": "اپلیکیشن و UX", "fa": "لینک مستقیم",
     "desc": "`/app#/product/12` مستقیم همان صفحه را باز می‌کند.",
     "hook": "app", "default": 1},
    {"key": "app_suggest", "group": "اپلیکیشن و UX", "fa": "پیشنهاد جستجو",
     "desc": "پیشنهاد زندهٔ محصول/دسته هنگام تایپ.",
     "hook": "app", "default": 1},
    {"key": "app_recent", "group": "اپلیکیشن و UX", "fa": "بازدیدهای اخیر",
     "desc": "آخرین محصولات دیده‌شده در صفحهٔ اصلی اپ.",
     "hook": "app", "default": 1},
    {"key": "app_bottom_nav", "group": "اپلیکیشن و UX", "fa": "ناوبری پایین صفحه",
     "desc": "دسترسی یک‌لمسی به خانه/فروشگاه/سفارش‌ها/حساب.",
     "hook": "app", "default": 1},

    # ───────────────────────────────────────────── عملیات (۶)
    {"key": "ops_export", "group": "عملیات", "fa": "خروجی CSV سفارش‌ها",
     "desc": "دانلود کامل سفارش‌ها با کد، مبلغ، وضعیت و تاریخ.",
     "hook": "ops", "default": 1},
    {"key": "ops_integrity", "group": "عملیات", "fa": "بررسی سلامت دیتابیس",
     "desc": "PRAGMA integrity_check + شمارش جدول‌ها و گزارش.",
     "hook": "ops", "default": 1},
    {"key": "ops_vacuum", "group": "عملیات", "fa": "فشرده‌سازی دیتابیس",
     "desc": "VACUUM برای کوچک‌شدن فایل و سرعت بیشتر.",
     "hook": "ops", "default": 1},
    {"key": "ops_health", "group": "عملیات", "fa": "امتیاز سلامت فروشگاه",
     "desc": "امتیاز ۰ تا ۱۰۰ از سفارش‌های معطل، تیکت باز، موجودی و خطاها.",
     "hook": "ops", "default": 1},
    {"key": "ops_diff", "group": "عملیات", "fa": "مقایسهٔ پشتیبان‌ها",
     "desc": "تفاوت تعداد رکوردهای دو پشتیبان را نشان می‌دهد.",
     "hook": "ops", "default": 1},
    {"key": "ops_logs", "group": "عملیات", "fa": "چرخش لاگ",
     "desc": "لاگ‌های بزرگ‌تر از حد، آرشیو و پاک می‌شوند.",
     "hook": "ops", "default": 1},
]

for _i, _f in enumerate(FEATURES, 1):
    _f["n"] = _i
    _f.setdefault("default", 1)

BY_KEY: dict[str, dict[str, Any]] = {f["key"]: f for f in FEATURES}
GROUPS: list[str] = []
for _f in FEATURES:
    if _f["group"] not in GROUPS:
        GROUPS.append(_f["group"])

assert len(FEATURES) == 100, f"باید دقیقاً ۱۰۰ امکان باشد، الان {len(FEATURES)}"
assert len(BY_KEY) == 100, "کلید تکراری در فهرست امکانات"


# ── پایه‌ها ────────────────────────────────────────────────────────────────
def _s(db, key: str, default: str = "") -> str:
    try:
        val = db.setting(key, default)
    except Exception:  # noqa: BLE001
        val = default
    return (val if val not in (None, "") else default) or ""


def num(db, key: str, default: int = 0) -> int:
    raw = _s(db, key, DEFAULTS.get(key, str(default)))
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return default


def on(db, key: str) -> bool:
    if key not in BY_KEY:
        return False
    return _s(db, f"f2_{key}", str(BY_KEY[key]["default"])) == "1"


def set_feature(db, key: str, value: bool) -> bool:
    if key not in BY_KEY:
        return False
    db.set_setting(f"f2_{key}", "1" if value else "0")
    return True


def apply_many(db, values: dict[str, bool]) -> int:
    n = 0
    for key, val in values.items():
        if set_feature(db, key, bool(val)):
            n += 1
    return n


def listing(db, group: str | None = None, only_on: bool = False) -> list[dict[str, Any]]:
    out = []
    for f in FEATURES:
        if group and f["group"] != group:
            continue
        row = dict(f)
        row["enabled"] = on(db, f["key"])
        if only_on and not row["enabled"]:
            continue
        out.append(row)
    return out


def count(db) -> tuple[int, int]:
    enabled = sum(1 for f in FEATURES if on(db, f["key"]))
    return enabled, len(FEATURES)


def groups_summary(db) -> list[dict[str, Any]]:
    out = []
    for g in GROUPS:
        items = [f for f in FEATURES if f["group"] == g]
        out.append({"group": g, "total": len(items),
                    "on": sum(1 for f in items if on(db, f["key"]))})
    return out


def _tiers(db) -> list[tuple[int, int]]:
    raw = _s(db, "tier_rules2", DEFAULTS["tier_rules2"])
    out = []
    for part in raw.split(","):
        if ":" in part:
            a, b = part.split(":", 1)
            try:
                out.append((int(a), int(b)))
            except ValueError:
                continue
    return sorted(out)


# ───────────────────────────────────────────── hooks کمکی
def is_first_order(db, uid: int) -> bool:
    if not uid:
        return False
    row = db.one("SELECT COUNT(*) AS c FROM orders WHERE user_id=? AND status IN ('approved','delivered')",
                 (uid,))
    return int((row["c"] if row else 0)) == 0


def _reorders(db, uid: int, pid: int | None) -> int:
    if not uid or not pid:
        return 0
    row = db.one("SELECT COUNT(*) AS c FROM orders WHERE user_id=? AND product_id=? "
                 "AND status IN ('approved','delivered')", (uid, pid))
    return int((row["c"] if row else 0))


def _hour_range(raw: str) -> tuple[int, int]:
    try:
        a, b = raw.split("-", 1)
        return int(a), int(b)
    except ValueError:
        return 1, 6


def _in_hours(start: int, end: int, hour: int) -> bool:
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end


# ───────────────────────────────────────────── QUOTE (۱ تا ۲۰)
def quote(db, items: list[dict[str, Any]], uid: int = 0, coupon: dict[str, Any] | None = None,
          method: str = "card", express: bool = False, priority: bool = False,
          ts: float | None = None, qty_override: int = 0) -> dict[str, Any]:
    """محاسبهٔ کامل فاکتور با همهٔ قواعد فعال.

    items: [{"product_id": 1, "title": "…", "price": 200, "qty": 5}]
    """
    now = ts or time.time()
    hour = int(time.localtime(now).tm_hour)
    weekday = int(time.localtime(now).tm_wday)  # Mon=0 … Sun=6

    clean: list[dict[str, Any]] = []
    blocked: str | None = None
    for it in items or []:
        price = max(0, int(it.get("price") or 0))
        qty = max(1, int(it.get("qty") or 1))
        if on(db, "max_item_qty"):
            cap = num(db, "max_item_qty", 50)
            if qty > cap:
                qty = cap
                blocked = blocked or "qty_capped"
        clean.append({"product_id": int(it.get("product_id") or 0), "title": it.get("title") or "",
                      "price": price, "qty": qty})
    subtotal = sum(i["price"] * i["qty"] for i in clean)
    qty_total = int(qty_override) if qty_override else sum(i["qty"] for i in clean)

    min_order = num(db, "min_order_toman", 0)
    if on(db, "min_order") and min_order and clean and subtotal < min_order:
        blocked = "min_order"

    discounts: list[dict[str, Any]] = []
    fees: list[dict[str, Any]] = []
    percent_sum = 0

    if on(db, "tier_plus") and qty_total >= 3:
        best = 0
        for need, pct in _tiers(db):
            if qty_total >= need:
                best = max(best, pct)
        if best:
            discounts.append({"key": "tier_plus", "title": f"تخفیف پلکانی {qty_total} عدد",
                              "pct": best, "amount": subtotal * best // 100})
            percent_sum += best

    if on(db, "bundle_off") and len(clean) > 1:
        pct = num(db, "bundle_pct", 3)
        discounts.append({"key": "bundle_off", "title": "تخفیف خرید ترکیبی", "pct": pct,
                          "amount": subtotal * pct // 100})
        percent_sum += pct

    if on(db, "night_discount"):
        start, end = _hour_range(_s(db, "night_range", DEFAULTS["night_range"]))
        if _in_hours(start, end, hour):
            pct = num(db, "night_pct", 4)
            discounts.append({"key": "night_discount", "title": "تخفیف شبانه", "pct": pct,
                              "amount": subtotal * pct // 100})
            percent_sum += pct

    if on(db, "weekend_boost") and weekday in (3, 4):  # پنجشنبه و جمعه
        pct = num(db, "weekend_pct", 3)
        discounts.append({"key": "weekend_boost", "title": "تخفیف آخر هفته", "pct": pct,
                          "amount": subtotal * pct // 100})
        percent_sum += pct

    if on(db, "first_bundle") and is_first_order(db, uid):
        floor = num(db, "first_bundle_min", 100000)
        if subtotal >= floor:
            pct = num(db, "first_order_pct", 5)
            discounts.append({"key": "first_bundle", "title": "پاداش اولین خرید بزرگ",
                              "pct": pct, "amount": subtotal * pct // 100})
            percent_sum += pct
    elif on(db, "first_order") and is_first_order(db, uid):
        pct = num(db, "first_order_pct", 5)
        discounts.append({"key": "first_order", "title": "تخفیف اولین خرید", "pct": pct,
                          "amount": subtotal * pct // 100})
        percent_sum += pct

    if on(db, "reorder_discount") and uid and len(clean) == 1:
        if _reorders(db, uid, clean[0]["product_id"]):
            pct = num(db, "reorder_pct", 2)
            discounts.append({"key": "reorder_discount", "title": "تخفیف سفارش مجدد",
                              "pct": pct, "amount": subtotal * pct // 100})
            percent_sum += pct

    if on(db, "wallet_pay_off") and method == "wallet":
        pct = num(db, "wallet_pay_pct", 2)
        discounts.append({"key": "wallet_pay_off", "title": "تخفیف پرداخت با کیف پول",
                          "pct": pct, "amount": subtotal * pct // 100})
        percent_sum += pct

    if on(db, "crypto_pay_off") and method in ("crypto", "aban"):
        pct = num(db, "crypto_pay_pct", 1)
        discounts.append({"key": "crypto_pay_off", "title": "تخفیف پرداخت آنی", "pct": pct,
                          "amount": subtotal * pct // 100})
        percent_sum += pct

    coupon_amount = 0
    if coupon:
        cpct = max(0, min(100, int(coupon.get("percent") or 0)))
        if cpct:
            coupon_amount = subtotal * cpct // 100
            stack = on(db, "coupon_stack")
            if not stack:
                best_auto = max((d["amount"] for d in discounts), default=0)
                if coupon_amount >= best_auto:
                    discounts = [{"key": "coupon", "title": f"کوپن {coupon.get('code','')}",
                                  "pct": cpct, "amount": coupon_amount}]
                    coupon_amount = 0
                else:
                    coupon_amount = 0
            else:
                discounts.append({"key": "coupon", "title": f"کوپن {coupon.get('code','')}",
                                  "pct": cpct, "amount": coupon_amount})

    if on(db, "discount_cap"):
        cap = num(db, "discount_cap_pct", 45)
        pct_total = sum(d["pct"] for d in discounts)
        cap_amount = subtotal * cap // 100
        raw_amount = sum(d["amount"] for d in discounts)
        if pct_total > cap or raw_amount > cap_amount:
            factor = (cap_amount / raw_amount) if raw_amount else 0
            for d in discounts:
                d["amount"] = int(d["amount"] * factor)
            discounts.append({"key": "cap", "title": f"سقف تخفیف {cap}٪", "pct": 0, "amount": 0})

    discount_total = sum(int(d["amount"]) for d in discounts)

    free_over = num(db, "free_over_toman", 200000)
    express_free = on(db, "free_over") and subtotal >= free_over
    if express and on(db, "express_fee") and not express_free:
        fees.append({"key": "express_fee", "title": "تحویل فوری",
                     "amount": num(db, "express_fee", 15000)})
    if priority and on(db, "priority_fee"):
        fees.append({"key": "priority_fee", "title": "صف اولویت‌دار",
                     "amount": num(db, "priority_fee", 10000)})

    base = max(0, subtotal - discount_total)
    if on(db, "service_fee"):
        pct = num(db, "service_fee_pct", 0)
        if pct:
            fees.append({"key": "service_fee", "title": f"کارمزد خدمات {pct}٪",
                         "amount": base * pct // 100})
    fee_total = sum(int(f["amount"]) for f in fees)
    pre_tax = base + fee_total

    vat_amount = 0
    if on(db, "vat"):
        pct = num(db, "vat_pct", 0)
        if pct:
            vat_amount = pre_tax * pct // 100
            fees.append({"key": "vat", "title": f"مالیات بر ارزش افزوده {pct}٪",
                         "amount": vat_amount})
    total = pre_tax + vat_amount

    round_note = 0
    if on(db, "round_total"):
        step = max(1, num(db, "round_total_to", 1000))
        if total >= step * 10:  # فقط مبالغ بزرگ؛ سفارش‌های کوچک دست‌نخورده می‌مانند
            rounded = int(round(total / step) * step)
            round_note = rounded - total
            total = rounded

    badges: list[str] = []
    if on(db, "qty_gift") and qty_total >= num(db, "gift_at_qty", 5):
        badges.append("🎁 یک عدد هدیه در این سفارش")
    if express_free and express:
        badges.append("⚡ تحویل فوری رایگان")
    if on(db, "price_lock"):
        ttl = num(db, "quote_lock_ttl", 600)
        badges.append(f"🔒 قیمت تا {ttl // 60} دقیقه قفل است")

    pct_total = round(sum(d["pct"] for d in discounts if d["key"] != "cap"), 2)
    return {
        "subtotal": subtotal,
        "discount": discount_total,
        "pct": sub_pct(subtotal, discount_total),
        "total": int(total),
        "rounding": round_note,
        "fees": fees,
        "fee_total": fee_total,
        "discounts": discounts,
        "lines": [{"title": d["title"], "pct": d["pct"], "amount": d["amount"]} for d in discounts],
        "badges": badges,
        "qty": qty_total,
        "method": method,
        "blocked": blocked,
        "reason": BLOCK_TEXT.get(blocked or "", ""),
        "locked_until": int(now + num(db, "quote_lock_ttl", 600)) if on(db, "price_lock") else 0,
        "cashback": 0,
    }


def sub_pct(subtotal: int, discount: int) -> int:
    if not subtotal:
        return 0
    return int(round(discount * 100 / subtotal))


BLOCK_TEXT = {
    "min_order": "مبلغ سفارش از حداقل تعیین‌شده کمتر است.",
    "qty_capped": "تعداد به سقف مجاز هر محصول محدود شد.",
}


def phone_ok(value: str) -> bool:
    return bool(re.fullmatch(r"(?:\+?98|0)?9\d{9}", (value or "").strip().replace(" ", "").replace("-", "")))


def card_ok(value: str) -> bool:
    return bool(re.fullmatch(r"(?:\d{4}[ -]?){4}", (value or "").strip()))


BAD_WORDS = ("اسکم", "کلاهبردار", "حرومزاده", "fuck", "scam", "hack")


def text_clean(text: str) -> tuple[bool, str]:
    low = (text or "").lower()
    for w in BAD_WORDS:
        if w in low:
            return False, w
    return True, ""


# ───────────────────────────────────────────── CART (۲۱ تا ۳۲)
def checkout_flags(db) -> dict[str, Any]:
    return {
        "cart": on(db, "server_cart"),
        "guest": on(db, "guest_checkout"),
        "phone_required": on(db, "phone_required"),
        "email_receipt": on(db, "email_receipt"),
        "note": on(db, "order_note"),
        "terms": on(db, "terms_accept"),
        "dupe_guard": on(db, "dupe_guard"),
        "stock_reserve": on(db, "stock_reserve"),
        "share": on(db, "cart_share"),
        "reorder": on(db, "quick_reorder"),
        "price_alert": on(db, "price_alert"),
        "cart_days": 7 if on(db, "cart_expiry") else 0,
        "max_items": num(db, "cart_max_items", 20),
    }


def validate_checkout(db, payload: dict[str, Any], uid: int = 0) -> tuple[bool, str]:
    if on(db, "terms_accept") and not payload.get("terms"):
        return False, "پذیرش قوانین لازم است."
    if on(db, "phone_required") and not phone_ok(payload.get("phone", "")):
        return False, "شمارهٔ تماس معتبر وارد کنید."
    if on(db, "email_receipt") and payload.get("email"):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}", str(payload["email"])):
            return False, "ایمیل معتبر نیست."
    if on(db, "word_filter") and payload.get("note"):
        ok, w = text_clean(payload["note"])
        if not ok:
            return False, "یادداشت شامل عبارت غیرمجاز است."
    return True, ""


def duplicate_order(db, uid: int, pid: int, qty: int, ts: float | None = None) -> bool:
    if not on(db, "dupe_guard") or not uid:
        return False
    window = num(db, "dupe_window", 120)
    row = db.one("SELECT created_at FROM orders WHERE user_id=? AND product_id=? AND qty=? "
                 "ORDER BY id DESC LIMIT 1", (uid, pid, qty))
    if not row or not row["created_at"]:
        return False
    try:
        from datetime import datetime
        when = datetime.fromisoformat(str(row["created_at"])).timestamp()
    except Exception:  # noqa: BLE001
        return False
    return (ts or time.time()) - when < window


# ───────────────────────────────────────────── ORDER (۳۳ تا ۴۸)
def order_plan(db, order: dict[str, Any], user: dict[str, Any] | None = None) -> dict[str, Any]:
    total = int(order.get("total") or order.get("amount") or 0)
    qty = int(order.get("qty") or 1)
    auto = on(db, "auto_approve") and total <= num(db, "auto_approve_limit", 2000000)
    if on(db, "manual_gate") and total > num(db, "auto_approve_limit", 2000000):
        auto = False
    tags = []
    if on(db, "auto_tag"):
        if total >= 5_000_000:
            tags.append("VIP")
        if qty >= 10:
            tags.append("حجیم")
        if int(order.get("priority") or 0):
            tags.append("فوری")
    eta_hours = num(db, "eta_hours", 6) if on(db, "eta") else 0
    return {
        "auto_approve": auto,
        "auto_deliver": on(db, "auto_deliver"),
        "tags": tags,
        "eta_hours": eta_hours,
        "warranty_days": num(db, "warranty_days", 7) if on(db, "warranty") else 0,
        "track_link": f"/track?code={order.get('code', '')}" if on(db, "track_share") else "",
    }


def receipt_text(db, order: dict[str, Any]) -> str:
    if not on(db, "receipt_text"):
        return ""
    kind = order.get("status") or "pending"
    return (f"🧾 رسید سفارش {order.get('code','')}\n"
            f"محصول: {order.get('title','')} × {order.get('qty',1)}\n"
            f"مبلغ: {int(order.get('total') or 0):,} تومان\n"
            f"وضعیت: {kind}")


def sla_state(db, order: dict[str, Any], now: float | None = None) -> dict[str, Any]:
    """تایمر SLA: چند ساعت از ثبت سفارش گذشته و آیا عقب افتاده است."""
    limit = num(db, "sla_hours", 24)
    created = order.get("created_at")
    hours = 0.0
    try:
        from datetime import datetime
        if created:
            hours = max(0.0, ((now or time.time()) - datetime.fromisoformat(str(created)).timestamp()) / 3600)
    except Exception:  # noqa: BLE001
        hours = 0.0
    late = on(db, "sla_timer") and order.get("status") in ("pending", "paid") and hours > limit
    return {"hours": round(hours, 1), "late": late, "limit": limit}


def warranty_active(db, order: dict[str, Any], now: float | None = None) -> bool:
    if not on(db, "warranty"):
        return False
    days = num(db, "warranty_days", 7)
    try:
        from datetime import datetime
        when = datetime.fromisoformat(str(order.get("updated_at") or order.get("created_at"))).timestamp()
    except Exception:  # noqa: BLE001
        return False
    return (now or time.time()) - when <= days * 86400


def invoice_rows(db, order: dict[str, Any]) -> list[tuple[str, str]]:
    rows = [
        ("کد سفارش", str(order.get("code", ""))),
        ("محصول", str(order.get("title", ""))),
        ("تعداد", str(order.get("qty", 1))),
        ("مبلغ", f"{int(order.get('amount') or 0):,} تومان"),
        ("تخفیف", f"{int(order.get('discount') or 0):,} تومان"),
        ("مبلغ نهایی", f"{int(order.get('total') or 0):,} تومان"),
    ]
    if on(db, "vat"):
        pct = num(db, "vat_pct", 0)
        if pct:
            rows.append(("مالیات", f"{pct}٪"))
    if str(order.get("target") or ""):
        rows.append(("مقصد", str(order.get("target"))))
    return rows


# ───────────────────────────────────────────── NOTIFY (۴۹ تا ۵۸)
def notify_plan(db, event: str) -> dict[str, bool]:
    table = {
        "order_new": {"buyer": on(db, "order_push"), "admin": on(db, "admin_alert")},
        "order_status": {"buyer": on(db, "order_push"), "admin": False},
        "low_stock": {"buyer": False, "admin": on(db, "low_stock_push")},
        "restock": {"buyer": on(db, "restock_push"), "admin": False},
        "price_drop": {"buyer": on(db, "price_drop_push"), "admin": False},
        "referral": {"buyer": on(db, "referral_notify"), "admin": False},
        "milestone": {"buyer": False, "admin": on(db, "milestone")},
    }
    return table.get(event, {"buyer": False, "admin": False})


def milestone_hit(db) -> bool:
    if not on(db, "milestone"):
        return False
    step = max(1, num(db, "milestone_step", 100))
    row = db.one("SELECT COUNT(*) AS c FROM orders WHERE status IN ('approved','delivered')")
    done = int((row["c"] if row else 0))
    return done > 0 and done % step == 0


def weekly_due(db, ts: float | None = None) -> bool:
    if not on(db, "weekly_report"):
        return False
    t = time.localtime(ts or time.time())
    return t.tm_wday == num(db, "weekly_day", 5) and t.tm_hour == num(db, "digest_hour2", 9)


def report_text(db, now: float | None = None) -> str:
    today = time.strftime("%Y-%m-%d", time.localtime(now or time.time()))
    row = db.one("SELECT COUNT(*) AS c, COALESCE(SUM(total),0) AS s FROM orders WHERE created_at LIKE ?",
                 (today + "%",))
    open_row = db.one("SELECT COUNT(*) AS c FROM orders WHERE status='pending'")
    best = db.one("SELECT title, COUNT(*) AS c FROM orders GROUP BY title ORDER BY c DESC LIMIT 1")
    trow = db.one("SELECT COUNT(*) AS c FROM tickets WHERE status='open'")
    lines = [
        "📊 گزارش فروشگاه",
        f"امروز: {int(row['c'])} سفارش · {int(row['s']):,} تومان",
        f"سبد منتظر پرداخت: {int(open_row['c'])}",
        f"تیکت باز: {int(trow['c'])}",
    ]
    if best:
        lines.append(f"پرفروش‌ترین: {best['title']} ({int(best['c'])} سفارش)")
    return "\n".join(lines)


# ───────────────────────────────────────────── SECURITY (۵۹ تا ۷۰)
def security_check(db, uid: int, ip: str = "", kind: str = "msg", dt: float | None = None) -> tuple[bool, str]:
    if on(db, "rate_guard"):
        limit = num(db, "ip_limit_per_min", 90) if kind == "api" else None
        from . import features as f1
        if not f1.rate_ok(db, uid, kind, limit=limit):
            return False, "rate_limited"
    if on(db, "daily_cap"):
        row = db.one("SELECT COUNT(*) AS c FROM orders WHERE user_id=? AND created_at LIKE ?",
                     (uid, time.strftime("%Y-%m-%d", time.localtime(dt or time.time())) + "%"))
        cap = num(db, "fraud_daily_limit", 20)
        if int((row["c"] if row else 0)) >= cap:
            return False, "daily_cap"
    return True, ""


def login_locked(db, key: str) -> int:
    if not on(db, "login_lock"):
        return 0
    raw = _s(db, "login_fail:" + str(key), "0:0")
    try:
        fails, until = [int(x) for x in raw.split(":", 1)]
    except ValueError:
        return 0
    left = int(until - time.time())
    return left if left > 0 else 0


def login_fail(db, key: str) -> int:
    if not on(db, "login_lock"):
        return 0
    raw = _s(db, "login_fail:" + str(key), "0:0")
    try:
        fails, _ = [int(x) for x in raw.split(":", 1)]
    except ValueError:
        fails = 0
    fails += 1
    limit = num(db, "login_attempts", 5)
    until = int(time.time() + num(db, "login_lock_min", 15) * 60) if fails >= limit else 0
    db.set_setting("login_fail:" + str(key), f"{fails if until == 0 else 0}:{until}")
    return until


def admin_code(db, admin_id: int) -> str:
    code = f"{int(time.time()) % 100000:05d}" if not on(db, "admin_code") else f"{(int(time.time()) * 7 + admin_id) % 1000000:06d}"
    db.set_setting("admin_code:" + str(admin_id), f"{code}:{int(time.time() + num(db, 'verify_code_ttl', 300))}")
    return code


def admin_code_ok(db, admin_id: int, code: str) -> bool:
    if not on(db, "admin_code"):
        return True
    raw = _s(db, "admin_code:" + str(admin_id), "")
    if not raw:
        return False
    try:
        stored, until = raw.split(":", 1)
    except ValueError:
        return False
    return code.strip() == stored and int(until) >= int(time.time())


def session_limit_ok(db, uid: int) -> bool:
    if not on(db, "session_limit"):
        return True
    row = db.one("SELECT COUNT(*) AS c FROM web_sessions WHERE account_id=?", (uid,))
    limit = num(db, "device_limit", 6)
    return int((row["c"] if row else 0)) < limit


# ───────────────────────────────────────────── OPS (۹۵ تا ۱۰۰)
def export_orders_csv(db, limit: int = 5000) -> str:
    if not on(db, "ops_export"):
        return ""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "code", "user_id", "title", "qty", "total", "status", "method", "created_at"])
    for r in db.q("SELECT id,code,user_id,title,qty,total,status,method,created_at FROM orders "
                  "ORDER BY id DESC LIMIT ?", (limit,)):
        w.writerow([r["id"], r["code"], r["user_id"], r["title"], r["qty"], r["total"],
                    r["status"], r["method"], r["created_at"]])
    return buf.getvalue()


def integrity(db) -> dict[str, Any]:
    out: dict[str, Any] = {"ok": False, "tables": {}, "problem": ""}
    try:
        row = db.one("PRAGMA integrity_check")
        out["ok"] = bool(row and str(list(row)[0]).lower() == "ok")
    except Exception as exc:  # noqa: BLE001
        out["problem"] = str(exc)
        return out
    for t in ("orders", "products", "users", "payments", "tickets", "coupons"):
        try:
            row = db.one(f"SELECT COUNT(*) AS c FROM {t}")
            out["tables"][t] = int((row["c"] if row else 0))
        except Exception:  # noqa: BLE001
            out["tables"][t] = -1
    return out


def vacuum(db) -> dict[str, Any]:
    if not on(db, "ops_vacuum"):
        return {"ok": False, "reason": "off"}
    try:
        before = os.path.getsize(db.path) if getattr(db, "path", None) and os.path.exists(db.path) else 0
        db.conn.execute("VACUUM")
        db.conn.commit()
        after = os.path.getsize(db.path) if getattr(db, "path", None) and os.path.exists(db.path) else 0
        return {"ok": True, "before": before, "after": after, "saved": max(0, before - after)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": str(exc)}


def health_score(db) -> dict[str, Any]:
    score = 100
    notes: list[str] = []
    pending = db.one("SELECT COUNT(*) AS c FROM orders WHERE status='pending'")
    n_pending = int((pending["c"] if pending else 0))
    if n_pending > 5:
        score -= min(25, n_pending)
        notes.append(f"{n_pending} سفارش منتظر")
    tk = db.one("SELECT COUNT(*) AS c FROM tickets WHERE status='open'")
    n_tk = int((tk["c"] if tk else 0))
    if n_tk:
        score -= min(15, n_tk * 2)
        notes.append(f"{n_tk} تیکت باز")
    low = db.one("SELECT COUNT(*) AS c FROM products WHERE stock>=0 AND stock<=3")
    n_low = int((low["c"] if low else 0))
    if n_low:
        score -= min(10, n_low)
        notes.append(f"{n_low} محصول کم‌موجود")
    err = db.one("SELECT COUNT(*) AS c FROM logs WHERE action LIKE '%error%'")
    n_err = int((err["c"] if err else 0))
    if n_err:
        score -= min(20, n_err)
        notes.append(f"{n_err} خطای ثبت‌شده")
    score = max(0, min(100, score))
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 55 else "D"
    return {"score": score, "grade": grade, "notes": notes}


def snapshot_diff(db, dir_a: str, dir_b: str) -> dict[str, Any]:
    def size(p: str) -> int:
        try:
            return os.path.getsize(p)
        except OSError:
            return 0
    return {"a": os.path.basename(dir_a), "b": os.path.basename(dir_b),
            "a_size": size(dir_a), "b_size": size(dir_b),
            "delta": size(dir_b) - size(dir_a)}


def rotate_logs(db, keep: int = 2000) -> dict[str, Any]:
    if not on(db, "ops_logs"):
        return {"ok": False, "reason": "off"}
    row = db.one("SELECT COUNT(*) AS c FROM logs")
    total = int((row["c"] if row else 0))
    if total <= keep:
        return {"ok": True, "deleted": 0, "total": total}
    db.x("DELETE FROM logs WHERE id NOT IN (SELECT id FROM logs ORDER BY id DESC LIMIT ?)", (keep,))
    return {"ok": True, "deleted": total - keep, "total": keep}


# ───────────────────────────────────────────── گزارش برای اپ/سایت
def default_settings() -> dict[str, str]:
    """کلیدهای `f2_*` + تنظیمات عددی، برای نمایش در پنل مدیریت."""
    out = dict(DEFAULTS)
    for f in FEATURES:
        out[f"f2_{f['key']}"] = "1" if f["default"] else "0"
    return out


def flags(db) -> dict[str, bool]:
    """فهرست کامل کلید/مقدار برای اپلیکیشن (بدون متن‌های طولانی)."""
    return {f["key"]: on(db, f["key"]) for f in FEATURES}


def app_config(db) -> dict[str, Any]:
    cats = [dict(r) for r in db.q("SELECT slug,title_fa,title_en,emoji FROM categories ORDER BY sort,id")]
    return {
        "name": _s(db, "app_name", DEFAULTS["app_name"]) or "DigitalXSh",
        "langs": [x for x in _s(db, "app_langs", DEFAULTS["app_langs"]).split(",") if x],
        "default_lang": _s(db, "app_default_lang", "fa") or "fa",
        "theme": _s(db, "app_theme", "auto") or "auto",
        "categories": cats,
        "flags": flags(db),
        "quote": quote(db, [], 0),
        "cart": checkout_flags(db),
        "features": count(db),
    }


def text_list(db, group: str | None = None) -> str:
    lines: list[str] = []
    for g in GROUPS:
        if group and g != group:
            continue
        items = [f for f in FEATURES if f["group"] == g]
        lines.append(f"<b>{g}</b> ({sum(1 for f in items if on(db, f['key']))}/{len(items)})")
        for f in items:
            mark = "✅" if on(db, f["key"]) else "⛔"
            lines.append(f"{mark} {f['n']:02d}. {f['fa']}")
    return "\n".join(lines) or "—"


# ── v2.2.0 — ۳۰ قابلیت تخصصی تازه (۱۰۱ تا ۱۳۰) ────────────────────────────
# ماژول features30 هم توابع واقعی و هم کلیدهای روشن/خاموش را اضافه می‌کند؛
# بنابراین پنل، ربات و سایت خودکار ۱۳۰ امکان را می‌بینند.
from . import features30 as _f30  # noqa: E402

F30_ADDED = _f30.register(FEATURES, BY_KEY, GROUPS, DEFAULTS)


def summary(db) -> dict[str, Any]:
    c, total = count(db)
    return {"on": c, "total": total, "groups": groups_summary(db)}
