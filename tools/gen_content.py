#!/usr/bin/env python3
"""تولید محتوای سئو برای دیجیتال ایکس‌ش — v2.0.0

    python3 tools/gen_content.py            # ساخت همهٔ مقالات + blog.json + sitemap
    python3 tools/gen_content.py --check    # فقط بازرسی سئو

هر مقاله یک صفحهٔ HTML کامل با داده‌ساختاری Article + FAQ + Breadcrumb،
لینک داخلی به محصولات، Canonical و hreflang است. بدون وابستگی بیرونی.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
BLOG = os.path.join(PUBLIC, "blog")
DATA = os.path.join(PUBLIC, "assets", "data")
ORIGIN = os.environ.get("SITE_ORIGIN", "https://digitalxsh.com").rstrip("/")
TODAY = time.strftime("%Y-%m-%d")

POSTS = [
    {
        "slug": "member-guide",
        "title": "خرید ممبر کانال تلگرام: راهنمای کامل ۱۴۰۴ + قیمت هر ممبر",
        "h1": "خرید ممبر کانال تلگرام — چه چیزی واقعی است؟",
        "description": "ممبر کانال تلگرام چطور کار می‌کند، تفاوت ممبر واقعی و فیک، قیمت هر ممبر ۲۰۰ تومان، "
                       "تحویل تدریجی و تضمین بدون ریزش سه‌ماهه را در این راهنما بخوانید.",
        "keywords": "خرید ممبر کانال,ممبر تلگرام,ممبر واقعی,قیمت ممبر کانال",
        "category": "راهنمای خرید",
        "related": [("ممبر کانال — ۲۰۰ تومان هر عدد", "/app/#/members"),
                    ("بوست کانال", "/blog/boost-guide.html")],
        "body": [
            ("ممبر کانال چیست و چرا مهم است؟",
             "ممبر همان عضو کانال است. وقتی کسی وارد کانال می‌شود، عدد اعضا بالا می‌رود و کانال برای بازدیدکنندهٔ "
             "جدید معتبرتر دیده می‌شود. الگوریتم جست‌وجوی تلگرام هم به میزان تعامل و رشد اعضا نگاه می‌کند؛ "
             "به همین دلیل خرید ممبر وقتی ارزش دارد که ممبر «واقعی» و «ماندگار» باشد، نه رباتی که چند روز بعد حذف می‌شود."),
            ("تفاوت ممبر واقعی و ممبر فیک",
             "ممبر فیک با اکانت‌های تازه‌ساخته یا ربات ساخته می‌شود: سریع اضافه می‌شود، هیچ واکنشی به پست‌ها ندارد و "
             "معمولاً بعد از چند هفته همه با هم حذف می‌شوند. ممبر واقعی از اکانت‌هایی با تاریخچهٔ فعالیت می‌آید، "
             "تدریجی اضافه می‌شود و ریزشش کم است. در دیجیتال ایکس‌ش هر ممبر ۲۰۰ تومان است و تحویل با "
             "تضمین سه‌ماههٔ بدون ریزش انجام می‌شود."),
            ("قیمت ممبر کانال در دیجیتال ایکس‌ش",
             "قیمت هر ممبر ۲۰۰ تومان است؛ ۱۰۰ ممبر می‌شود ۲۰٬۰۰۰ تومان. برای سفارش‌های بالای ۱۰۰ عدد تخفیف پلکانی "
             "خودکار اعمال می‌شود (۳/۵/۱۰/۲۵ عدد به بالا). سفارش از اپلیکیشن یا ربات ثبت می‌شود و آیدی/لینک کانال "
             "همان لحظه از شما گرفته می‌شود."),
            ("چطور سفارش بدهیم؟",
             "۱) وارد اپلیکیشن `/app` شوید. ۲) محصول «ممبر کانال» را انتخاب کنید. ۳) تعداد و آیدی یا لینک کانال "
             "(مثل `@mychannel` یا `t.me/mychannel`) را وارد کنید. ۴) با آبان گیت وی کارت‌به‌کارت پرداخت کنید؛ "
             "تأیید واریز خودکار است. ۵) پیشرفت ممبریج را از صفحهٔ سفارش یا با کد پیگیری ببینید."),
            ("چه چیزهایی را رعایت کنیم؟",
             "کانال باید عمومی باشد یا ربات در آن ادمین باشد. لینک خصوصی باید به‌صورت دعوت معتبر باشد. "
             "در بازهٔ تحویل، تنظیمات کانال را تغییر ندهید. اگر کانال محدود (restricted) باشد، ممبریج متوقف می‌شود."),
            ("سوالات متداول",
             "پاسخ سه سؤال رایج: ممبر چند روزه تحویل می‌شود (۱۰ دقیقه تا ۲۴ ساعت بسته به تعداد)، "
             "آیا ریزش دارد (تضمین سه‌ماهه)، آیا امکان مرجوعی هست (در صورت عدم تحویل کامل، بازگشت وجه به کیف پول)."),
        ],
    },
    {
        "slug": "boost-guide",
        "title": "بوست کانال تلگرام: چطور سطح کانال را بالا ببریم؟ (راهنمای ۱۴۰۴)",
        "h1": "بوست کانال تلگرام — همه‌چیز دربارهٔ سطح و بوست",
        "description": "بوست کانال چیست، چند بوست لازم است، چه سطحی می‌گیرید و چطور بدون ریسک بلاک، "
                       "بوست قانونی بخرید. قیمت هر بوست ۹٬۵۰۰ تومان با تحویل تا ۲۴ ساعت.",
        "keywords": "بوست کانال,خرید بوست تلگرام,سطح کانال,boost telegram",
        "category": "راهنمای خرید",
        "related": [("بوست کانال — ۹٬۵۰۰ تومان", "/app/#/members"),
                    ("ممبر کانال", "/blog/member-guide.html")],
        "body": [
            ("بوست کانال دقیقاً چیست؟",
             "بوست (Boost) رأیی است که کاربران پریمیوم به کانال می‌دهند. با جمع‌شدن تعداد مشخصی بوست، کانال "
             "به سطح‌های ۱ تا ۳ می‌رسد و امکاناتی مثل استوری، لینک اختصاصی، ایموجی سفارشی و والپیپر باز می‌شود."),
            ("چند بوست لازم دارم؟",
             "آستانهٔ سطح ۱ به تعداد اعضای فعال بستگی دارد؛ برای کانال‌های کوچک معمولاً ۵ تا ۱۵ بوست کافی است. "
             "در دیجیتال ایکس‌ش هر بوست ۹٬۵۰۰ تومان است و اگر کانال شما بزرگ باشد، سطح بالاتر می‌رود."),
            ("آیا بوست ریزش دارد؟",
             "بوست تا زمانی که اکانت‌های پریمیوم فعال باشند می‌ماند؛ ما از اکانت‌های بادوام استفاده می‌کنیم. "
             "با این حال توصیه می‌کنیم همیشه چند بوست ذخیره داشته باشید تا سطح کانال ثابت بماند."),
            ("مراحل سفارش بوست",
             "محصول «بوست کانال» را انتخاب کنید، تعداد را بگذارید و لینک کانال را وارد کنید. تحویل بین ۱۰ دقیقه تا "
             "۲۴ ساعت است و از صفحهٔ سفارش قابل پیگیری است."),
            ("نکات مهم برای جلوگیری از بلاک",
             "بوست را از پنل‌های ناشناس و بدون پشتیبانی نخرید. کانال را در بازهٔ تحویل خصوصی نکنید. "
             "از خرید بوست با قیمت غیرواقعی (زیر ۵٬۰۰۰ تومان) پرهیز کنید؛ معمولاً با اکانت‌های موقت انجام می‌شود."),
        ],
    },
    {
        "slug": "aban-pay",
        "title": "پرداخت کارت‌به‌کارت با تأیید خودکار آبان گیت وی",
        "h1": "آبان گیت وی — واریز بدون ارسال رسید",
        "description": "آبان گیت وی چطور کار می‌کند، مبلغ دقیق واریز چیست، امنیت امضای وبهوک و "
                       "تفاوت آن با کارت‌به‌کارت دستی را بشناسید.",
        "keywords": "آبان گیت وی,پرداخت کارت به کارت,تایید خودکار واریز,درگاه پرداخت",
        "category": "پرداخت و امنیت",
        "related": [("همهٔ محصولات", "/app/#/shop"), ("پیگیری سفارش", "/app/#/track")],
        "body": [
            ("مشکل روش دستی چه بود؟",
             "در روش قدیمی، خریدار باید عکس رسید می‌فرستاد و ادمین دستی تأیید می‌کرد. این کار هم کند بود و هم "
             "خطای انسانی داشت. آبان گیت وی با اتصال به پیامک بانکی، واریز را خودکار تطبیق می‌دهد."),
            ("مبلغ دقیق (payable) چیست؟",
             "برای اینکه سیستم بتواند واریز شما را از واریزهای دیگر جدا کند، مبلغی چند تومان بیشتر از مبلغ سفارش "
             "تعیین می‌شود. همیشه همان مبلغی که در صفحهٔ پرداخت می‌بینید را واریز کنید؛ مابه‌التفاوت در کیف پول "
             "شما محاسبه می‌شود."),
            ("امنیت وبهوک",
             "هر اعلان پرداخت با HMAC-SHA256 و کلید اختصاصی فروشگاه امضا می‌شود؛ اعلان بدون امضای معتبر رد می‌شود. "
             "تأیید پرداخت هم یک‌بارمصرف است، بنابراین یک واریز نمی‌تواند دو سفارش را تأیید کند."),
            ("اگر تأیید نشد چه کنم؟",
             "اگر تا ۱۰ دقیقه تأیید نشد، دکمهٔ «بررسی پرداخت» را بزنید. اگر بازهم نشد، کد رهگیری واریز را در "
             "پشتیبانی بفرستید؛ بررسی انسانی در همان روز انجام می‌شود."),
        ],
    },
    {
        "slug": "safe-buy",
        "title": "خرید امن استارز و پریمیوم تلگرام: ۷ نکتهٔ کلیدی",
        "h1": "استارز و پریمیوم را امن بخرید",
        "description": "چطور فروشندهٔ معتبر تلگرام پریمیوم و استارز را تشخیص دهیم، چه اطلاعاتی نباید بدهیم و "
                       "اگر سفارش مشکل داشت چه کنیم.",
        "keywords": "خرید استارز,تلگرام پریمیوم,استارز ارزان,خرید امن",
        "category": "امنیت",
        "related": [("پریمیوم و استارز", "/app/#/shop"), ("راهنمای پرداخت", "/blog/aban-pay.html")],
        "body": [
            ("هرگز رمز یا کد ورود ندهید",
             "برای فعال‌سازی پریمیوم، هیچ فروشندهٔ واقعی به رمز دومرحله‌ای یا کد ورود نیاز ندارد. اگر کسی "
             "این را خواست، قطعاً کلاهبردار است."),
            ("قیمت غیرواقعی، پرچم قرمز",
             "قیمت‌های بسیار پایین‌تر از نرخ رسمی یا با «اکانت رایگان» معمولاً به دزدی اکانت و بلاک شدن "
             "منجر می‌شود. قیمت منصفانه، پشتیبانی و گارانتی مهم‌تر از چند هزار تومان ارزانی است."),
            ("رسید و کد پیگیری بگیرید",
             "هر سفارش باید کد داشته باشد (`DX-…`) و در صفحهٔ پیگیری قابل مشاهده باشد. سفارشی که کد ندارد، "
             "قابل پیگیری نیست."),
            ("گارانتی و مرجوعی",
             "در دیجیتال ایکس‌ش ۷ روز گارانتی و امکان مرجوعی وجود دارد. اگر محصول تحویل نشد، مبلغ به کیف پول "
             "برمی‌گردد و می‌توانید سفارش جایگزین ثبت کنید."),
            ("پشتیبانی فارسی",
             "تیکت داخل اپ، پاسخ انسانی در ساعات کاری و گزارش وضعیت سفارش، سه نشانهٔ فروشگاه واقعی است."),
        ],
    },
    {
        "slug": "web-app",
        "title": "اپلیکیشن وب اختصاصی دیجیتال ایکس‌ش: نصب، آفلاین، چندزبانه",
        "h1": "چرا وب‌اپ اختصاصی بهتر از اپ استور است؟",
        "description": "اپ /app دیجیتال ایکس‌ش با PWA روی گوشی نصب می‌شود، آفلاین باز می‌شود، "
                       "سه زبان دارد و مستقیم به ربات و فروشگاه وصل است.",
        "keywords": "اپلیکیشن دیجیتال ایکس ش,وب اپ,نصب pwa,خرید از اپ",
        "category": "محصول",
        "related": [("بازکردن اپلیکیشن", "/app/"), ("امکانات", "/app/#/features")],
        "body": [
            ("نصب بدون استور",
             "از منوی مرورگر «افزودن به صفحهٔ اصلی» را بزنید؛ اپ مثل یک برنامهٔ معمولی باز می‌شود، "
             "بدون نوار آدرس و با آیکون اختصاصی."),
            ("چندزبانه و راست‌چین",
             "فارسی، انگلیسی و عربی با تغییر کامل جهت صفحه. انتخاب زبان ذخیره می‌شود و دفعهٔ بعد همان باز می‌شود."),
            ("آفلاین و سریع",
             "پوستهٔ اپ و دارایی‌ها کش می‌شوند؛ با قطع اینترنت هم صفحه باز می‌شود و پیام واضح می‌گیرید."),
            ("اتصال به ربات",
             "ورود با ایمیل یا کد یک‌بارمصرف ربات، مشاهدهٔ سفارش‌ها، کیف پول، تیکت و پیگیری — همه در یک جا."),
        ],
    },
    {
        "slug": "seo-guide",
        "title": "سئوی فروشگاه دیجیتال: چطور در گوگل رتبه بگیریم؟",
        "h1": "سئوی فروشگاه دیجیتال به زبان ساده",
        "description": "ساختار داده، سرعت، محتوای هدفمند و لینک داخلی؛ چک‌لیست عملی برای دیده‌شدن "
                       "فروشگاه دیجیتال در نتایج گوگل.",
        "keywords": "سئو فروشگاه,رتبه گوگل,داده ساختاری,سرعت سایت",
        "category": "سئو",
        "related": [("اپلیکیشن", "/app/"), ("فروشگاه", "/app/#/shop")],
        "body": [
            ("۱) ساختار داده را جدی بگیرید",
             "Product، Offer، FAQPage و BreadcrumbList باعث می‌شوند گوگل محتوای صفحه را دقیق بفهمد و "
             "شانس نمایش نتایج غنی (قیمت، امتیاز، پرسش‌وپاسخ) بالا برود."),
            ("۲) یک کلیدواژه، یک صفحه",
             "برای هر قصد خرید یک صفحهٔ اختصاصی بسازید: «خرید ممبر کانال»، «خرید بوست» و … . "
             "عنوان، H1 و توضیح متا باید همان کلیدواژه را طبیعی داشته باشند."),
            ("۳) سرعت و Core Web Vitals",
             "فشرده‌سازی Brotli، تصاویر بهینه، CSS بحرانی و حذف اسکریپت‌های اضافه. هدف: LCP زیر ۲.۵ ثانیه."),
            ("۴) لینک داخلی و محتوای پشتیبان",
             "هر مقاله باید به صفحهٔ محصول مرتبط لینک بدهد و از محصول به مقاله. این شبکه، اعتبار صفحات "
             "فروش را بالا می‌برد."),
            ("۵) نقشهٔ سایت، robots و RSS",
             "sitemap.xml پویا با همهٔ صفحات و تاریخ آخرین تغییر، robots.txt درست و فید RSS برای "
             "کشف سریع محتوای تازه."),
            ("۶) صبر و اندازه‌گیری",
             "رتبهٔ ۱ نتیجهٔ تجمعی است: ثبت در Search Console، درخواست ایندکس، رصد کلیدواژه و بهبود مستمر. "
             "هیچ‌کس نمی‌تواند رتبه را تضمین کند، اما این چک‌لیست پایهٔ درست بازی است."),
        ],
    },
]


def page_html(post: dict) -> str:
    faq = post.get("faq") or []
    related = "".join(
        f'<a class="rel" href="{href}"><b>{title}</b><span>مشاهده ›</span></a>' for title, href in post["related"]
    )
    body = "".join(f"<h2>{h}</h2><p>{p}</p>" for h, p in post["body"])
    faq_html = ""
    if faq:
        faq_html = "<h2>سوالات متداول</h2>" + "".join(
            f'<details><summary>{q}</summary><p>{a}</p></details>' for q, a in faq
        )
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": post["title"], "description": post["description"],
             "inLanguage": "fa-IR", "datePublished": post.get("date", TODAY), "dateModified": post.get("date", TODAY),
             "author": {"@type": "Organization", "name": "دیجیتال ایکس‌ش"},
             "publisher": {"@type": "Organization", "name": "دیجیتال ایکس‌ش",
                           "logo": {"@type": "ImageObject", "url": f"{ORIGIN}/assets/img/app-icon-512.png"}},
             "mainEntityOfPage": {"@type": "WebPage", "@id": f"{ORIGIN}/blog/{post['slug']}.html"},
             "image": f"{ORIGIN}/assets/img/og-app.png"},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "خانه", "item": f"{ORIGIN}/"},
                {"@type": "ListItem", "position": 2, "name": "وبلاگ", "item": f"{ORIGIN}/blog/"},
                {"@type": "ListItem", "position": 3, "name": post["h1"], "item": f"{ORIGIN}/blog/{post['slug']}.html"},
            ]},
        ],
    }
    if faq:
        ld["@graph"].append({
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq],
        })
    return f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{post['title']} | دیجیتال ایکس‌ش</title>
<meta name="description" content="{post['description']}">
<meta name="keywords" content="{post['keywords']}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{ORIGIN}/blog/{post['slug']}.html">
<link rel="alternate" hreflang="fa" href="{ORIGIN}/blog/{post['slug']}.html">
<link rel="alternate" hreflang="x-default" href="{ORIGIN}/blog/{post['slug']}.html">
<meta property="og:type" content="article">
<meta property="og:title" content="{post['title']}">
<meta property="og:description" content="{post['description']}">
<meta property="og:url" content="{ORIGIN}/blog/{post['slug']}.html">
<meta property="og:image" content="{ORIGIN}/assets/img/og-app.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#070b16">
<link rel="icon" href="/assets/img/app-icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/app/app.css">
<style>
  body{{padding-bottom:30px}}
  article{{max-width:760px;margin:0 auto;padding:18px 16px 40px}}
  article h1{{font-size:24px;line-height:1.6;margin:10px 0 6px}}
  article h2{{font-size:17px;margin:26px 0 8px}}
  article p{{color:var(--muted);line-height:2;font-size:14.5px}}
  .meta{{color:var(--muted);font-size:12.5px}}
  .rel{{display:flex;justify-content:space-between;gap:10px;padding:13px 15px;margin-top:10px;
       background:var(--card);border:1px solid var(--stroke);border-radius:15px}}
  .rel span{{color:var(--brand);font-size:12.5px}}
  details{{background:var(--card);border:1px solid var(--stroke);border-radius:14px;padding:12px 14px;margin-top:8px}}
  summary{{cursor:pointer;font-weight:700;font-size:14px}}
  .cta{{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}}
</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<header class="topbar"><a class="brand" href="/app/"><i>DX</i><span>DigitalXSh</span></a>
<span class="spacer"></span><a class="btn sm ghost" href="/app/#/shop">فروشگاه</a></header>
<article>
  <nav class="meta"><a href="/">خانه</a> › <a href="/blog/">وبلاگ</a> › {post['category']}</nav>
  <h1>{post['h1']}</h1>
  <div class="meta">📅 {post.get('date', TODAY)} · ⏱ {max(3, len(body) // 700)} دقیقه مطالعه</div>
  <div class="cta">
    <a class="btn primary" href="/app/#/shop">خرید از اپلیکیشن</a>
    <a class="btn ghost" href="/app/#/track">پیگیری سفارش</a>
  </div>
  {body}
  {faq_html}
  <h2>پیشنهاد ما</h2>
  {related}
  <div class="cta"><a class="btn primary block" href="/app/">ورود به اپلیکیشن دیجیتال ایکس‌ش</a></div>
  <p class="meta">این مقاله توسط تیم دیجیتال ایکس‌ش نوشته شده و آخرین بازبینی آن {TODAY} است.</p>
</article>
<script src="/app/i18n.js"></script>
</body>
</html>
"""


BLOG_INDEX = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>وبلاگ دیجیتال ایکس‌ش — راهنمای خرید ممبر، بوست و پریمیوم</title>
<meta name="description" content="مقالات آموزشی دیجیتال ایکس‌ش: خرید ممبر کانال، بوست، پریمیوم، پرداخت امن با آبان گیت وی و سئوی فروشگاه دیجیتال.">
<link rel="canonical" href="{origin}/blog/">
<link rel="alternate" type="application/rss+xml" href="{origin}/rss.xml">
<script type="application/ld+json">{ld}</script>
<meta property="og:type" content="website">
<meta property="og:title" content="وبلاگ دیجیتال ایکس‌ش">
<meta property="og:description" content="راهنمای خرید و امنیت در فروشگاه دیجیتال تلگرام.">
<meta property="og:image" content="{origin}/assets/img/og-app.png">
<meta name="theme-color" content="#070b16">
<link rel="stylesheet" href="/app/app.css">
</head>
<body>
<header class="topbar"><a class="brand" href="/app/"><i>DX</i><span>DigitalXSh</span></a>
<span class="spacer"></span><a class="btn sm ghost" href="/app/#/shop">فروشگاه</a></header>
<main>
  <div class="page-head"><h1>وبلاگ دیجیتال ایکس‌ش</h1><p>راهنمای خرید، پرداخت و امنیت</p></div>
  <div class="list">{cards}</div>
</main>
</body>
</html>
"""


def build() -> None:
    os.makedirs(BLOG, exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    meta = []
    for post in POSTS:
        post.setdefault("date", TODAY)
        with open(os.path.join(BLOG, post["slug"] + ".html"), "w", encoding="utf-8") as fh:
            fh.write(page_html(post))
        meta.append({
            "slug": post["slug"], "title": post["title"], "h1": post["h1"],
            "description": post["description"], "keywords": post["keywords"],
            "category": post["category"], "date": post["date"],
        })
        print("blog →", post["slug"] + ".html")

    cards = "\n".join(
        f'<a class="row" href="/blog/{p["slug"]}.html"><span>📄</span>'
        f'<span class="grow"><h4>{p["title"]}</h4><small>{p["description"][:90]}…</small></span>'
        f'<span class="chev">›</span></a>' for p in meta
    )
    with open(os.path.join(BLOG, "index.html"), "w", encoding="utf-8") as fh:
        ld = json.dumps({
            "@context": "https://schema.org",
            "@type": "Blog",
            "name": "وبلاگ دیجیتال ایکس‌ش",
            "url": f"{ORIGIN}/blog/",
            "inLanguage": "fa-IR",
            "publisher": {"@type": "Organization", "name": "دیجیتال ایکس‌ش"},
            "blogPost": [{"@type": "BlogPosting", "headline": p["title"],
                          "url": f"{ORIGIN}/blog/{p['slug']}.html",
                          "datePublished": p["date"]} for p in meta],
        }, ensure_ascii=False)
        fh.write(BLOG_INDEX.replace("{origin}", ORIGIN).replace("{cards}", cards).replace("{ld}", ld))
    print("blog → index.html")

    with open(os.path.join(DATA, "blog.json"), "w", encoding="utf-8") as fh:
        json.dump({"updated": TODAY, "origin": ORIGIN, "posts": meta}, fh, ensure_ascii=False, indent=2)
    print("data → blog.json")


def check() -> int:
    """بازرسی سئو: عنوان، توضیح، canonical، H1 و داده‌ساختاری در همهٔ صفحات عمومی."""
    targets = []
    for base, _dirs, files in os.walk(PUBLIC):
        rel = os.path.relpath(base, PUBLIC)
        if rel.startswith(("assets", "app/assets")):
            continue
        for f in files:
            if f.endswith(".html") and f not in ("offline.html",):
                targets.append(os.path.join(base, f))
    problems = []
    for path in sorted(targets):
        rel = os.path.relpath(path, PUBLIC)
        if rel.startswith(("manage", "pay", "account", "track")):
            continue  # صفحات خصوصی، noindex
        html = open(path, encoding="utf-8").read()
        low = html.lower()
        checks = {
            "title": re.search(r"<title>.{10,95}</title>", html, re.S),
            "description": re.search(r'name="description" content=".{40,}"', html),
            "canonical": re.search(r'rel="canonical"', html),
            "h1": re.search(r"<h1[ >]", html),
            "jsonld": "application/ld+json" in low,
            "viewport": "width=device-width" in low,
        }
        missing = [k for k, v in checks.items() if not v]
        if missing:
            problems.append((rel, missing))
    if problems:
        print("\n⚠️  صفحات نیازمند اصلاح:")
        for rel, missing in problems:
            print(f"  - {rel}: {', '.join(missing)}")
        return 1
    print(f"\n✅ بازرسی سئو: {len(targets)} صفحه سالم (title/description/canonical/H1/JSON-LD/viewport)")
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(check())
    build()
    check()
