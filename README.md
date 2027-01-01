<div align="center">

<img src="public/assets/img/og-cover.png" alt="DigitalXSh — Premium · Stars · Gram" width="100%" />

# DigitalXSh · دیجیتال ایکسش

**پریمیوم | استارز | گرام** — «گران نخرید، ارزان بخرید»

سایت فروش خدمات تلگرام، سه‌زبانه (فارسی / English / العربية)، تمام‌صفحه‌ی واکنش‌گرا،
با انیمیشن‌های اختصاصی، تم روشن و تاریک، PWA و نصب تک‌دستوری روی سرور دبیان.

[![Node](https://img.shields.io/badge/Node.js-%E2%89%A518-339933?logo=node.js&logoColor=white)](#)
[![Zero deps](https://img.shields.io/badge/dependencies-0-4dc3ff)](#)
[![Debian](https://img.shields.io/badge/Debian%20%7C%20Ubuntu-ready-A81D33?logo=debian&logoColor=white)](#نصب-یک-خطی)
[![Cloudflare](https://img.shields.io/badge/Cloudflare-no%20521-F38020?logo=cloudflare&logoColor=white)](#کلادفلر-و-خطای-521)
[![Bot](https://img.shields.io/badge/Telegram-@digitalxshagent-2AABEE?logo=telegram&logoColor=white)](https://t.me/digitalxshagent)
[![Version](https://img.shields.io/badge/version-2.0.0-5b8bff)](#تغییرات-نسخه-۲۰۰)
[![Bot](https://img.shields.io/badge/Python%20bot-%2Fbot-3776AB?logo=python&logoColor=white)](BOT.md)
[![Languages](https://img.shields.io/badge/languages-5%20FA%20EN%20AR%20KO%20ZH-b478ff)](#زبانها)

</div>

---

## 🚀 نسخه ۲.۲.۰ — چه چیزی تازه است؟

| | |
|---|---|
| 🛒 **کاتالوگ رسمی و باریک** | فقط سه سرویس رسمی تلگرام: **پریمیوم**، **استارز** و **کارت ولت تلگرام**. ممبر، بوست، ممبر کانال/گروه، نمبر مجازی و گرام حذف شدند — در ربات، سایت، `/app`، پنل، داده‌ها، سئو و تست‌ها |
| 💳 **درگاه‌های تازه** | **پارس‌پال** (ریال) و **وندار** (تومان) کنار آبان گیت وی؛ بدون کلید به‌صورت خودکار غیرفعال، تأیید فقط server-to-server، سقف و واحد مبلغ قابل تنظیم از تب «درگاه‌ها» در `/manage` |
| ✨ **۳۰ قابلیت تخصصی تازه** | ۱۳۰ امکان فعال (۱۰۰ + ۳۰): پالت فرمان، آفلاین، قفل قیمت، اقساط، سفارش گروهی، تایم‌لاین سفارش، سفارش مجدد، گارانتی، بازگشت وجه، یادداشت هدیه، ماکرو پشتیبانی، بینش فروش، پیش‌بینی موجودی، تولدها، ۲FA، لیست IP، CSV گروهی، رهگیری لینک، رفرال، کوپن هوشمند و … (`bot/features30.py`) |
| 🖥 **پنل حرفه‌ای‌تر** | صفحهٔ **بینش فروش** (`/bot/insights`)، صفحهٔ **ابزارها** (`/bot/tools`)، جست‌وجوی Audit، خروجی/ورودی فلگ‌ها، تغییر گروهی قیمت، بررسی سلامت بکاپ، ورود دو مرحله‌ای و محدودسازی IP |
| 🏛 **اینماد در فوتر** | نماد اعتماد (id=9598470) در فوتر همهٔ صفحات عمومی، اپ `/app`، وبلاگ و صفحات محتوایی — همراه عنوان موقت و متاتگ مالکیت |
| 🎨 **UI/UX** | بازطراحی فوتر/مگامنو، کارت سرویس‌ها با آیکون ولت، تب‌های `/manage`، رنگ و فاصله‌گذاری تازه، حالت آفلاین و صفحهٔ لودینگ اپ |

```bash
# آپدیت به نسخه ۲.۲.۰
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
```

مسیرهای تازه: `/bot/insights` · `/bot/tools` · `/site/admin/gateways` · `/site/parspal/*` · `/site/vandar/*`

---

## 🗂 نسخه ۲.۰.۰ (تاریخچه)

| | |
|---|---|
| ✨ **۱۰۰ امکان جدید** | موتور `bot/features100.py` با ۸ گروه (قیمت‌گذاری، سبد، سفارش، اعلان، امنیت، سئو، اپ، عملیات) — از `/features100`، صفحهٔ **`/bot/features`** و تب «۱۰۰ امکانات» در `/manage` روشن/خاموش می‌شود |
| 👥 **ممبر و بوست** | ممبر ۳ ماهه **۲۰۰ تومان هر عدد**، ممبر گروه ۲۰۰ ت، **بوست کانال ۹٬۵۰۰ ت**، کارت گرام ۳۷٬۰۰۰ ت — با ثبت آیدی/لینک کانال روی سفارش |
| 📱 **اپلیکیشن `/app`** | PWA سه‌زبانه با صفحهٔ لودینگ، ناوبری پایین، سبد ذخیره‌شده، پرداخت، سفارش‌ها و پشتیبانی — متصل به همان API ربات |
| 🔎 **سئو** | وبلاگ ۶ مقاله‌ای، RSS، `sitemap.xml` با ۹۲ آدرس، JSON-LD کامل، `hreflang` و بازرس سئوی خودکار |
| 🧹 **حذف‌ها** | باشگاه وفاداری و همهٔ «لیست‌ها» (انتظار/علاقه‌مندی/لیست سیاه) پاک شدند — جای علاقه‌مندی، **هشدار کاهش قیمت** آمد |
| 🩺 **خودترمیمی و عیب‌یابی** | watchdog polling · سرویس هرگز نمی‌میرد · WAL برای SQLite · صفحهٔ `/bot/selfcheck` · دستور `/doctor` · `selfcheck_ok` در `/bot/health` |
| 🏛 **تأیید اینماد** | هر سه مرحله با یک آپدیت: فایل `78485136.txt` در ریشه · عنوان `78485136` برای ۱۰ دقیقه که **از لحظهٔ آپدیت** شمرده می‌شود و خودکار به «دیجیتال ایکسش» برمی‌گردد · متاتگ `<meta name="enamad" content="78485136" />` — چک‌لیست ۳ مرحله در خروجی `update.sh`، اجرای دوباره با `--title-window` |

```bash
# آپدیت به نسخه ۲.۰.۰
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
```

مسیرهای تازه: `/app` · `/blog` · `/rss.xml` · `/bot/features` · `/site/quote` · `/site/app/config` ·
`/site/admin/features100` · `/site/admin/ops`

---

## 🤖 ربات تلگرام (نسخه ۲.۰.۰)

ربات فروش و پشتیبانی با **۵۰ قابلیت**، نوشته‌شده با **پایتون** و بدون وابستگی بیرونی:

```bash
# نصب/آپدیت + راه‌اندازی خودکار سرویس ربات
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
```

سپس `https://<دامنه>/bot` را باز کنید و در اولین ورود **توکن ربات** و **آیدی مدیر** را وارد کنید.
پنل ربات بعد از آن با رمز محافظت می‌شود. راهنمای کامل: [`BOT.md`](BOT.md)

- پرداخت‌ها: **Stars (XTR)** · **کارت به کارت** · **Gram (TON)** · **USDT (TRC20)** · کیف پول
- پنل مدیریت **درون ربات** با `/admin`: آمار، سفارش‌ها، دسته، محصول، کوپن، Broadcast، تیکت، تنظیمات
- عضویت اجباری کانال، کد تخفیف، پاداش دعوت، دو زبانه فارسی/انگلیسی
- سرویس `digitalxsh-bot` (پورت داخلی ۳۰۱۰، از بیرون بسته) — توکن هرگز در مرورگر قرار نمی‌گیرد

---

## رفع خطای Cloudflare 521

اگر سایت «Web server is down / Error 521» داد، روی سرور این دستور را اجرا کنید:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/doctor.sh) --domain yourdomain.com --yes
```

`doctor.sh` به‌ترتیب سرویس systemd، پورت، پاسخ محلی، nginx، فایروال، IP عمومی و DNS را بررسی می‌کند،
کانفیگ nginx را در صورت نیاز بازمی‌سازد و در پایان می‌گوید در پنل Cloudflare چه چیزی را عوض کنید
(رکورد A + حالت SSL). بررسی دستی: `journalctl -u digitalxsh -n 50`.

**از نسخه ۱.۳.۱:** `update.sh` خودش در پایان همین doctor را اجرا می‌کند و اگر اوریجین روی **۴۴۳** گوش ندهد
(شایع‌ترین علت ۵۲۱) بلوک `listen 443 ssl` + گواهی را می‌سازد. جزئیات در [`BOT.md`](BOT.md) بخش ۴٫۵.

---

## زبان‌ها

| زبان | کد | جهت | مسیر |
|---|---|---|---|
| فارسی | `fa` | RTL | `/fa` |
| English | `en` | LTR | `/en` |
| العربية | `ar` | RTL | `/ar` |
| 한국어 | `ko` | LTR | `/ko` |
| 中文 | `zh` | LTR | `/zh` |

هر صفحه و هر سرویس در هر ۵ زبان آدرس اختصاصی دارد: `/ko/premium` · `/zh/stars` · `/fa/about` …

---

## صفحات سایت (۱۰ صفحه جدید)

`/about` درباره ما (امیرسام نامدار حاجی خانلو) · `/team` همکاران (AI AGENT, ARENA) · `/contact` تماس
· `/faq-all` سوالات کامل · `/guides` آموزش خرید · `/track` پیگیری سفارش · `/status` وضعیت زنده سرویس
· `/refund` ضمانت · `/terms` قوانین · `/privacy` حریم خصوصی

---

## جدول قیمت‌ها (نسخه ۲.۲.۰)

> قیمت‌ها در `public/assets/js/config.js` و `bot/store.py` هستند؛ برای تغییر فقط همان دو فایل را ویرایش کنید.

| سرویس | پلن | قیمت (تومان) |
|---|---|---|
| 💎 تلگرام پریمیوم | ۳ ماهه | ۳٬۸۰۰٬۰۰۰ |
| 💎 تلگرام پریمیوم | **۶ ماهه** ✅ بهترین ارزش | **۴٬۹۵۰٬۰۰۰** |
| 💎 تلگرام پریمیوم | ۱۲ ماهه | ۹٬۰۰۰٬۰۰۰ |
| ⭐ استارز تلگرام | ۱۰۰ استارز | ۲۰۰٬۰۰۰ |
| ⭐ استارز تلگرام | **۲۰۰ استارز** ✅ پرفروش | **۴۰۰٬۰۰۰** |
| ⭐ استارز تلگرام | ۵۰۰ استارز | ۱٬۰۰۰٬۰۰۰ |
| 💳 کارت ولت تلگرام | هر کارت | ۳۷٬۰۰۰ |

> هیچ محصولی آیدی/لینک کانال نمی‌خواهد؛ همه روی اکانت خودِ خریدار فعال یا تحویل می‌شوند.
> ممبر، بوست، ممبر کانال/گروه و نمبر مجازی به‌طور کامل حذف شده‌اند.

---

## 💳 درگاه‌های پرداخت (۲.۲.۰)

| درگاه | واحد | کلیدها | وضعیت |
|---|---|---|---|
| آبان گیت وی | ریال | `aban_api_key` | فعال از قبل |
| پارس‌پال | ریال | `parspal_api_key` + `parspal_sandbox` | تازه |
| وندار | تومان | `vandar_api_key` | تازه |
| کارت به کارت | تومان | — | همیشه |

بدون کلید، درگاه در سایت و ربات **نمایش داده نمی‌شود** (fail-closed) و تأیید پرداخت فقط سمت سرور
با درخواست مستقیم به API انجام می‌شود؛ مبلغ از سفارش خوانده می‌شود نه از مرورگر.

---

## نصب یک‌خطی

روی سرور دبیان (یا اوبونتو) با کاربر root:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/install.sh)
```

با دامنه (پیشنهادی) و گواهی SSL خودکار:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/install.sh) --domain digitalxsh.com --ssl-email you@gmail.com
```

بعد از حدود ۳۰ ثانیه، آدرس سایت و همه دستورهای مدیریت روی صفحه چاپ می‌شود.

### گزینه‌های نصب

| گزینه | پیش‌فرض | توضیح |
|---|---|---|
| `--domain example.com` | _ | دامنه سایت (برای `server_name` و SSL) |
| `--port 3000` | `3000` | پورت داخلی برنامه (پشت nginx) |
| `--dir /opt/digitalxsh` | `/opt/digitalxsh` | مسیر نصب |
| `--no-nginx` | – | بدون nginx؛ Node مستقیم روی پورت داده‌شده |
| `--ssl-email you@mail.com` | – | دریافت خودکار گواهی Let's Encrypt |
| `--repo owner/name` | `amirnamdar1389/v2portal` | مخزن مبدأ |
| `--branch main` | `main` | برنچ مبدأ |
| `--yes` | – | بدون پرسش |

### دستورهای روزمره

```bash
systemctl status digitalxsh        # وضعیت
journalctl -u digitalxsh -f        # لاگ زنده
systemctl restart digitalxsh       # ری‌استارت
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)   # آپدیت
bash uninstall.sh                  # حذف (با --purge داده‌ها هم پاک می‌شوند)
```

---

## کلادفلر و خطای 521

خطای **521 = «Web Server Is Down»** یعنی کلادفلر به سرور شما وصل شده اما پاسخی نگرفته است.
این پروژه از سه طرف جلوی آن را می‌گیرد:

1. **سرویس همیشه روشن** — سرویس systemd با `Restart=always` و `RestartSec=2`؛ اگر Node کرش کند
   در ۲ ثانیه برمی‌گردد (`StartLimitIntervalSec=0` هم یعنی هیچ‌وقت قفل نمی‌شود).
2. **شنود دوگانه IPv4 + IPv6** — برنامه روی `HOST=::` گوش می‌دهد و nginx هم
   `listen 80;` و `listen [::]:80;` دارد. بیشترین دلیل ۵۲۱، پاسخ‌ندادن روی IPv6 است.
3. **فایروال و پورت درست** — `install.sh` پورت‌های ۸۰ و ۴۴۳ را در ufw/firewalld باز می‌کند و
   nginx را روی پورت ۸۰ به برنامه وصل می‌کند.

تنظیمات Cloudflare (Dash → DNS / SSL):

| مورد | مقدار |
|---|---|
| رکورد A دامنه | IP سرور، **Proxied** (ابر نارنجی) |
| SSL/TLS → Overview | **Flexible** اگر SSL نصب نکرده‌اید · **Full (strict)** اگر `--ssl-email` زده‌اید |
| SSL/TLS → Edge Certificates | Always Use HTTPS = On، Minimum TLS 1.2 |
| پورت‌های باز سرور | 80 و 443 (+ پورت داخلی فقط اگر `--no-nginx`) |

تست سلامت (باید `200` بدهد):

```bash
curl -I http://YOUR_DOMAIN/healthz
curl -s  https://YOUR_DOMAIN/healthz
```

اگر ۵۲۱ گرفتید: `systemctl status digitalxsh` → `nginx -t` → `ss -ltnp | grep -E ':(80|3000)'` →
`ufw status` → مطمئن شوید SSL mode روی Flexible/Full است (نه «Full» بدون گواهی روی سرور).

---

## چه چیزهایی داخل سایت است؟

**طراحی**
- UI اختصاصی با تم فضایی/شیشه‌ای، گرادیان‌های نئونی، گلو و آرورا، ذرات ستاره روی Canvas
- انیمیشن‌های ورود با IntersectionObserver، شمارنده‌های متحرک، تیلت سه‌بعدی روی موبایل‌فیک،
  پارالاکس، مارکی بی‌نهایت، اسلایدر نظرات با سوایپ، آکاردئون سوالات، دکمه‌های مگنتیک و شیمر
- تم **تاریک/روشن** با ذخیره‌سازی انتخاب کاربر و احترام به `prefers-color-scheme`
- کاملاً واکنش‌گرا (۳۲۰px تا ۴K) با نوار پایین چسبان در موبایل

**محتوا و تجربه**
- سه زبان کامل: `fa` (RTL)، `en` (LTR)، `ar` (RTL) + مسیرهای `/fa`, `/en`, `/ar` و `hreflang`
- کارت ۶ سرویس (پریمیوم، استارز، گرام، بوست، نمبر مجازی، ممبر و بازدید) با جدول قیمت
- **سفارش‌ساز دو مرحله‌ای**: انتخاب سرویس/پلن/تعداد و کد تخفیف → آیدی مقصد، روش پرداخت و توضیح →
  خلاصه سفارش و پیام آماده در ربات (`t.me/digitalxshagent?text=…`) با متن زبان فعلی
- **تخفیف حجمی و کد تخفیف** با محاسبه لحظه‌ای و نمایش «سود شما»
- **سوییچ تومان/دلار** + نرخ دلار قابل تنظیم
- **پیشنهاد امروز** با شمارش معکوس تا نیمه‌شب و کپی یک‌کلیکی کد
- **QR اختصاصی ربات** در مودال + دکمه اشتراک‌گذاری بومی، **اعلان خرید (social proof)**
- **جدول مقایسه با رقبا** (۶ شاخص) و **چک‌لیست راهنمای خرید** (۴ گام)
- **صفحه اختصاصی هر سرویس** (`/fa/premium`, `/en/stars`, `/ar/gifts` …) با متای اختصاصی و JSON-LD
- **پنل مدیریت لیدها** در `/admin?token=…` با آمار و خروجی CSV
- **مگا منو** تمام‌صفحه، نوار اعتماد، ۵ زبان و ۱۰ صفحه محتوایی مستقل
- راهنمای خرید، چرا ما، نظرات مشتریان، سوالات متداول، باکس CTA، فوتر کامل
- مودال حریم خصوصی و قوانین، کپی آیدی ربات، دکمه شناور تلگرام، نوار پیشرفت اسکرول

**فنی**
- **بدون هیچ dependency** — فقط Node.js استاندارد (بدون `npm install`، بدون build)
- گزیپ/Brotli با کش، ETag، `Cache-Control` هوشمند، هدرهای امنیتی (CSP, HSTS, nosniff…)
- سرور `0.0.0.0`/`::` دوگانه، keep-alive، graceful shutdown، تایم‌اوت‌های تنظیم‌شده
- API کوچک: `/healthz` و `/api/health` (uptime، نسخه، حافظه)، `POST /api/lead` با ریت‌لیمیت
  که لیدها را در `data/leads.jsonl` ثبت می‌کند
- **`sitemap.xml` داینامیک** (از `config.js` + `seo.json`) و ریدایرکت ۳۰۱ از `/premium` به `/fa/premium`
- **بکاپ خودکار روزانه** (`backup.sh` + systemd timer، ۷ نسخه در `/var/backups/digitalxsh`)
- PWA (manifest + service worker با کش آفلاین + صفحه `/offline.html`)، `robots.txt`،
  Open Graph/Twitter Card، داده ساختاریافته Schema.org (Organization, WebSite, Service, Product)
- فونت‌های **Vazirmatn** و **Manrope** به‌صورت self-host (بدون CDN، سازگار با ایران)

---

## شخصی‌سازی

| چه چیزی | کجا |
|---|---|
| آیدی ربات، آیدی کانال، **قیمت‌ها**، لیست سرویس‌ها | `public/assets/js/config.js` |
| همه متن‌ها در ۳ زبان | `public/assets/js/i18n.js` |
| رنگ‌ها، فاصله‌ها، فونت‌ها (توکن‌های CSS) | `public/assets/css/main.css` (بخش `:root`) |
| تصویر اشتراک‌گذاری در شبکه‌های اجتماعی | `public/assets/img/og-cover.png` |
| دامنه در متا/سایت‌مپ | `public/index.html` و `public/sitemap.xml` |

بعد از تغییر فایل‌ها: `systemctl restart digitalxsh` (برای JS/CSS حتماً نسخه `?v=` را در
`index.html` بالا ببرید یا کش مرورگر/سرویس‌ورکر را پاک کنید).

> 💡 قیمت‌ها در `config.js` به **تومان** هستند. در نسخه انگلیسی/عربی به‌صورت تقریبی
> با `usdRate` به دلار نمایش داده می‌شوند؛ نرخ را در همان فایل به‌روز کنید.

---

## ساختار پروژه

```
.
├── server.js                 # سرور HTTP صفر-وابستگی (bre/gzip, cache, api, health)
├── public/
│   ├── index.html            # پوسته سایت + آیکون‌های SVG inline + متا/SEO
│   ├── assets/css/main.css   # تمام استایل‌ها (تم، انیمیشن، ریسپانسیو)
│   ├── assets/js/config.js   # ⚙️ قیمت‌ها، آیدی ربات، سرویس‌ها، تخفیف‌ها
│   ├── assets/js/i18n.js     # 📝 متن‌های fa / en / ar
│   ├── assets/js/i18n-extra.js # ✨ متن‌ها و محتوای نسخه ۱.۱ (روی i18n سوار می‌شود)
│   ├── assets/js/i18n-langs.js  # 🇰🇷🇨🇳 کره‌ای + چینی (از ساختار EN کلون می‌شود)
│   ├── assets/js/i18n-v12.js    # 🧭 متن منو، صفحات و «قیمت توافقی»
│   ├── assets/data/pages.json   # 🗂 محتوای ۱۰ صفحه در ۵ زبان
│   ├── assets/css/pages.css     # 🎨 استایل صفحه‌های محتوایی
│   ├── assets/js/app.js      # منطق سایت (i18n، سفارش‌ساز، تخفیف، مقایسه، انیمیشن)
│   ├── assets/data/seo.json  # 🔎 تایتل/دیسکریپشن هر سرویس در هر زبان
│   ├── assets/fonts/         # Vazirmatn + Manrope (self-host woff2)
│   ├── assets/img/           # لوگو، فاوآیکون، تصویر OG، QR ربات
│   ├── account.html          # 🛒 فروشگاه/حساب کاربری سایت (سبد، چک‌اوت، سفارش‌ها)
│   ├── pay.html              # 💳 نتیجهٔ پرداخت آبان
│   ├── track.html            # 🔎 پیگیری سفارش با کد
│   ├── manage.html           # 🛠 پنل مدیریت فروش سایت (آمار، سفارش، محصول، کاربر، تنظیمات)
│   ├── app/                  # 📱 اپلیکیشن اختصاصی: index.html · app.css · app.js · i18n.js · sw.js · manifest
│   ├── blog/                 # 📝 وبلاگ سئو: index.html + ۶ مقالهٔ فارسی
│   ├── offline.html          # صفحه آفلاین PWA
│   ├── manifest.webmanifest · sw.js · robots.txt · sitemap.xml
├── bot/                       # 🤖 ربات تلگرام (پایتون، stdlib-only)
│   ├── api.py                 # کلاینت Telegram (urllib) + اینوویس Stars
│   ├── store.py               # SQLite: کاربران، محصولات، سفارش‌ها، کوپن، تیکت
│   ├── ui.py                  # متون fa/en + کیبوردهای شیشه‌ای
│   ├── app.py                 # روتر، جریان خرید، پرداخت‌ها، پنل ادمین
│   ├── panel.py               # پنل وب /bot (setup + dashboard) + API مشترک سایت (/site/*)
│   ├── site.py                # 🌐 پل سایت↔ربات: حساب‌ها (scrypt)، چک‌اوت، گزارش‌ها
│   ├── aban.py                # 💳 کلاینت آبان گیت وی: فاکتور/تأیید/امضای وبهوک
│   ├── features100.py         # ✨ موتور ۱۳۰ امکان (۱۰۰ پایه + ۳۰ تخصصی نسخهٔ ۲.۲)
│   ├── features30.py          # 🧠 ۳۰ قابلیت تخصصی: قفل قیمت، اقساط، تایم‌لاین، ۲FA، بینش فروش …
│   ├── gateways.py            # 💳 آبان گیت وی + پارس‌پال + وندار (flags/summary/verify)
│   ├── features.py            # 🧩 موتور ۳۰ امکان اختصاصی
│   ├── app_features.py        # 🧩 گلوگاه ربات: درگاه آبان + امکانات
│   └── run.py                 # نقطه ورود سرویس digitalxsh-bot
├──          # 🧪 ۱۲۵ سنجه آفلاین ربات
├── tests/test_site.py        # 🧪 ۱۰۳ سنجه حساب/سفارش/پنل سایت
├── tests/test_features100.py # 🧪 ۹۲ سنجه موتور امکانات
├── tests/test_features30.py  # 🧪 ۱۰۱ سنجه ۳۰ قابلیت تخصصی
├── tests/test_gateways.py    # 🧪 ۳۷ سنجه درگاه‌ها (پارس‌پال/وندار/آبان)
├── tools/gen_content.py      # 🔎 ساخت وبلاگ + بازرسی سئو (--check)
├── tools/make_icons.py       # 🖼 ساخت آیکون‌های اپ و تصویر OG
├── tests/test_aban.py        # 🧪 ۴۵ سنجه درگاه آبان
├── BOT.md                    # 📘 راهنمای کامل ربات + ۵۰ قابلیت
├── install.sh                # نصب تک‌دستوری (Node + systemd + nginx + فایروال + تست)
├── update.sh · uninstall.sh · backup.sh · doctor.sh   # 🩺 عیب‌یابی 521
├── CHANGELOG.md
├── deploy/                   # نمونه nginx.conf و systemd unit برای نصب دستی
├── Dockerfile · docker-compose.yml · .env.example
└── data/                     # (خودکار) لیدها — در گیت ذخیره نمی‌شود
```

### اجرای محلی

```bash
node server.js          # http://localhost:3000
# یا
docker compose up -d --build
```

---

## API

| مسیر | توضیح |
|---|---|
| `GET /healthz` · `GET /api/health` | وضعیت، نسخه، uptime، حافظه، نود |
| `POST /api/lead` | ثبت لید سفارش (JSON: `lang, service, plan, qty, phone, note`) — ریت‌لیمیت ۸ در ۱۰ دقیقه |
| `GET /sitemap.xml` · `GET /rss.xml` | سایت‌مپ داینامیک (۹۲ آدرس) و خوراک RSS وبلاگ |
| `GET /app` · `GET /app/*` | اپلیکیشن PWA اختصاصی (اسپلش، فروشگاه، سبد، پرداخت، سفارش‌ها) |
| `GET /blog` · `/blog/<slug>` | وبلاگ سئو با `Article`/`Breadcrumb` JSON-LD |
| `GET /site/app/config` | تنظیمات و ۱۰۰ فلگ امکان برای اپ |
| — | پنجرهٔ عنوان موقت: `public/assets/data/title-window.json` (`title`, `seconds`, `start`) + وضعیت در `data/title-window.json` |
| `POST /site/quote` · `GET /site/product?id=` | پیش‌فاکتور سروری و جزئیات محصول |
| `POST /site/price-alert` | فعال/غیرفعال هشدار کاهش قیمت |
| `GET/POST /site/admin/features100` | خواندن/تغییر ۱۳۰ امکان (`{key,value}` یا `{tune:{…}}`) |
| `GET/POST /site/admin/gateways` | وضعیت/ذخیرهٔ درگاه‌ها (پارس‌پال، وندار، آبان) |
| `POST /site/parspal/callback` · `/site/vandar/callback` | تأیید پرداخت سمت سرور (مبلغ از سفارش) |
| `GET/POST /site/admin/ops` | `export` (CSV سفارش‌ها) · `integrity` · `vacuum` · `logs` · `health` |
| `GET /fa/premium` · `/en/stars` · `/ar/gifts` … | صفحه اختصاصی هر سرویس (متا + JSON-LD) |
| `GET /admin?token=…` | پنل لیدها (آمار + جدول) · `/admin/leads.csv?token=…` خروجی CSV |
| `GET /account` | فروشگاه + سبد خرید + سفارش‌های سایت + پروفایل (ورود با ایمیل/رمز یا کد ربات) |
| `GET /manage` | **پنل مدیریت فروش سایت** (سفارش‌ها، محصولات، کاربران، کیف پول، کد تخفیف، تنظیمات، پیام همگانی) |
| `GET /api/shop/catalog` | کاتالوگ محصولات با قیمت و موجودی (کش ۳۰ ثانیه‌ای) |
| `POST /api/shop/register` · `/login` · `/botcode` · `/logout` | حساب سایت (scrypt + نشست HttpOnly؛ کد ۶ رقمی ربات) |
| `GET /api/shop/me` · `/orders` · `POST /api/shop/checkout` | پروفایل، تاریخچهٔ سفارش و ثبت سفارش از سایت |
| `POST /api/shop/admin/login` + `/api/shop/admin/*` | پنل مدیریت فروش (نشست HMAC، همان رمز پنل ربات) |
| `GET/POST /api/pay/aban` | کال‌بک آبان گیت وی (بازگشت خریدار + وبهوک امضاشده) — تأیید سمت سرور |
| `GET /track` + `/api/shop/track` | پیگیری سفارش با کد (بدون ورود) |
| `GET /pay/result` | نتیجهٔ پرداخت (موفق/در انتظار/منقضی) |

نمونه:

```bash
curl -s http://localhost:3000/api/health
curl -s -X POST http://localhost:3000/api/lead -H 'content-type: application/json' \
     -d '{"lang":"fa","service":"premium","plan":"6m","qty":1}'
```

---

## امنیت و حریم خصوصی

- هیچ رمز/کد ورودی از کاربر گرفته نمی‌شود؛ فقط آیدی تلگرام
- CSP سخت‌گیرانه، `nosniff`، `Referrer-Policy`، HSTS، حذف هدر `Server`
- سرویس با کاربر غیر root (`digitalxsh`) و `ProtectSystem=full`, `PrivateTmp`, `NoNewPrivileges`
- اعتبارسنجی و پاک‌سازی ورودی‌های API + محدودیت حجم بدنه
- مسیرهای فایل با jail داخل `public/` (جلوگیری از path traversal)
- پنل `/admin` فقط با `ADMIN_TOKEN` (مقایسه زمان‌ثابت) و هدر `X-Robots-Tag: noindex` — توکن در
  `/etc/digitalxsh.env` (دسترسی ۶۰۰) نگه‌داری می‌شود

---

## تغییرات نسخه ۲.۰.۰

- **۱۰۰ امکان تازه** (`bot/features100.py`) در ۸ گروه، با صفحهٔ `/bot/features`، دستور `/features100`،
  تب «۱۰۰ امکانات» در `/manage`، و API `/site/admin/features100` + `/site/admin/ops`
- **فروش ممبر و بوست کانال**: ممبر ۲۰۰ ت/عدد، بوست ۹٬۵۰۰ ت/عدد، با ثبت و اعتبارسنجی آیدی کانال
- **اپلیکیشن `/app`**: PWA سه‌زبانه، صفحهٔ لودینگ، ناوبری پایین، سبد ذخیره‌شده، پرداخت و سفارش‌ها
- **سئو**: وبلاگ ۶ مقاله‌ای، RSS، sitemap با `/app/` و مقاله‌ها، JSON-LD سازمان/محصول/FAQ/Article،
  `hreflang` و بازرس `tools/gen_content.py --check`
- **حذف** باشگاه وفاداری و لیست‌ها (انتظار/علاقه‌مندی/لیست سیاه)
- تست‌ها: `test_bot` ۲۳۹ · `test_site` ۱۰۳ · `test_panel` ۴۶ · `test_features100` ۹۱ ·
  `test_proxy` ۱۶ · `frontend_qa.js` ۱۰۴ سنجه
- پراکسی `server.js`: مسیرهای GET `/api/shop/admin/features100` و `/api/shop/admin/ops?action=…`
  (خروجی CSV به‌صورت دانلود)

## تغییرات نسخه ۱.۷.۰

- **درگاه آبان گیت وی (تأیید خودکار کارت‌به‌کارت)**: `bot/aban.py` طبق مستندات رسمی — ساخت فاکتور،
  تأیید یک‌بارمصرف، لغو، رمزارز و بررسی امضای وبهوک (`X-Signature`)؛ **پی‌اکسا کامل حذف شد**
- ربات مبلغ **دقیق** واریز را با دکمه‌های «کپی کارت/کپی مبلغ» می‌دهد؛ بازگشت خریدار با
  `/start pay_<invoice_id>`؛ کال‌بک `/api/pay/aban` در `server.js` (بازگشت خریدار + وبهوک امضاشده)
- تب **«درگاه آبان»** در `/manage` با تست اتصال، کلید امضا و جدول پرداخت‌ها
- **فروش ممبر: هر عدد ۲۰۰ تومان** (۳ ماهه، بدون ریزش) + پرسیدن و اعتبارسنجی **آیدی/لینک کانال یا گروه**
  در ربات و سایت؛ کارت گرام ۳۷٬۰۰۰ تومان
- **۳۰ امکان اختصاصی** با خاموش/روشن مستقل از پنل ربات (`/features`) و `/manage`:
  تخفیف پلکانی، سطح مشتری، ساعت طلایی، اولین خرید، کش‌بک، پاداش شارژ، کوپن انبوه، کارت هدیه،
  خرید هدیه، پورسانت دو سطحی، پیگیری سفارش، اعلان وضعیت، ارسال مجدد تحویل، مرجوعی، تحویل مرحله‌ای،
  صف اولویت‌دار، تیکت، نظرسنجی، لیست انتظار، هشدار موجودی، گزارش روزانه، ضد اسپم، لیست سیاه،
  لاگ ادمین، سقف خرید روزانه، پشتیبان نسخه‌دار، علاقه‌مندی، خرید سریع، جستجو و رصد ریزش ممبر
- صفحهٔ تازهٔ **`/track`** برای پیگیری سفارش با کد (بدون ورود)
- تست‌ها: `test_aban` **۴۵** (جدید) · `test_bot` **۲۴۴** · `test_site` **۷۶** · `test_panel` **۴۲** ·
  `test_rates` ۲۵ · `test_runtime` ۱۶ · jsdom **۶۴** → مجموع **۵۱۲ سنجه**

## تغییرات نسخه ۱.۶.۰

- **درگاه پرداخت با تأیید خودکار (پی‌اکسا)**: `bot/pexn.py` طبق مستندات رسمی — ایجاد پرداخت، تأیید
  با `first_verification`، استعلام، کارمزد و بررسی امضای وبهوک؛ تحویل سفارش فقط یک‌بار
- روش پرداخت «تأیید خودکار» در **ربات** و **سایت**؛ بازگشت خریدار با `/start pay_<payment_id>` و صفحهٔ
  `/pay/result`؛ کال‌بک `/api/pay/pexn` برای هر دو حالت (مرورگر و سرور‌به‌سرور)
- تنظیمات کامل در پنل `/bot` و تب جدید **«درگاه پی‌اکسا»** در `/manage` (کلید، sandbox، کال‌بک، تست اتصال،
  جدول پرداخت‌ها)
- محصولات تازه: **ممبر ۳ ماهه بدون ریزش** (۲۰۰٬۰۰۰ تومان هر عدد) و **کارت گرام** (۳۷٬۰۰۰ تومان هر اکانت)
- **رفع خطای عضویت اجباری**: شناسایی درست `@name`/`t.me/…`/`-100…`/لینک دعوت، fail-open امن، کش نتایج مثبت،
  دکمهٔ «تأیید عضویت» تازه، اطلاع به ادمین و دستور `/fixjoin`
- قابلیت‌های تخصصی: **انقضای خودکار سفارش‌های پرداخت‌نشده**، **پشتیبان خودکار** دیتابیس، کارت وضعیت درگاه
  در پنل ادمین، ترجمهٔ فارسی خطاهای درگاه و لاگ هر پرداخت
- تست‌ها: `test_pexn` **۲۸** (جدید) · `test_bot` **۱۶۹** · `test_site` **۵۴** · `test_panel` **۴۶** ·
  `test_rates` ۲۵ · `test_runtime` ۱۶ · jsdom **۵۵** → مجموع **۳۹۳ سنجه**

## تغییرات نسخه ۱.۵.۰

- **خرید از سایت**: `/account` با ثبت‌نام/ورود ایمیل+رمز (هش scrypt) یا **کد ۶ رقمی ربات** (`/website`)؛
  سبد خرید، چک‌اوت (کارت/کیف پول/رمزارز) و سفارش واقعی در همان جدول ربات با `source='site'`
- **پنل مدیریت فروش سایت** در `/manage`: آمار زنده، تأیید/رد سفارش، قیمت و موجودی محصولات، کاربران و کیف پول،
  کد تخفیف، تنظیمات (گروه گزارشات، کارت، حالت تعمیرات) و پیام همگانی — با نشست HMAC و کوکی HttpOnly
- **فرم سفارش ربات**: «برای خودم | برای دوستم» با اعتبارسنجی `@username`/آیدی و ذخیرهٔ گیرندهٔ هدیه
- **شناسهٔ خریدار** (`@username`) در پیام ادمین و **گروه گزارشات خرید** (`report_chat_id`) برای همهٔ رویدادها
- **امکانات تازه**: باشگاه مشتریان (۲/۴/۷٪)، کارت من (`/me`)، علاقه‌مندی (`/fav`)، جست‌وجو (`/search`)،
  سفارش مجدد، تایم‌لاین سفارش، شارژ کیف پول، FAQ، `/send` تکی و همگانی، `/backup`، کیف پول ±،
  تغییر درصدی قیمت‌ها، موجودی کم، حالت تعمیرات و اطلاعات سایت
- **ایموجی**: کاتالوگ پرمیوم ۷۶ شناسه، حذف خودکار اموجی ساده و دکمه‌های شیشه‌ای رنگی در همه‌جای ربات
- لینک «پنل فروش ربات» از فوتر حذف شد و «حساب کاربری و سفارش‌های سایت» جایش آمد
- تست‌ها: `test_bot` ۲۴۶ · `test_site` ۱۱۴ · `test_panel` ۷۲ · `test_features30` ۱۰۱ · `test_features100` ۹۲ · `test_gateways` ۳۷ · `test_proxy` ۳۴ · `test_rates` ۲۵ · `test_runtime` ۱۶ ·
  فرانت‌اند jsdom ۵۵ → مجموع **۳۰۶ سنجه**

## تغییرات نسخه ۱.۴.۰

- **قیمت زنده از API**: نرخ گرام (TON) و استارز به‌صورت لحظه‌ای از منابع عمومی گرفته می‌شود
  (والکس/نوبیتکس برای دلار، بایننس/OKX/کوین‌گکو برای TON) و بسته‌های نرخ‌محور خودکار قیمت می‌خورند
- **سایت**: نوار شیشه‌ای «نرخ لحظه‌ای» در هیرو + `/api/prices` (پروکسی سمت سرور) و قیمت زندهٔ استارز در ویزارد
- **درگاه استارز غیرفعال شد** — خرید استارز فقط با کارت‌به‌کارت، گرام یا کیف پول
- **ایموجی پرمیوم** با ۴۶ شناسهٔ تأییدشده در همهٔ پیام‌ها و دکمه‌ها (با تنزل خودکار اگر مالک ربات پریمیوم نداشته باشد)
- دکمه‌های **شیشه‌ای** با رنگ‌های Bot API 9.4 و **message effects** برای لحظه‌های مهم
- قابلیت‌های تازه: `/rates`، `/calc`، هشدار قیمت، `/track`، `/top`، `/status`، کارت نرخ‌ها و مدیریت ایموجی در پنل
- تست‌های جدید: `tests/test_rates.py` (۲۵ سنجه) — مجموع تست‌ها به **۱۹۰ سنجه** رسید

## تغییرات نسخه ۱.۳.۲

- **رفع «ربات نصب می‌شود ولی جواب نمی‌دهد»**: پنل نمی‌توانست سرویس را ری‌استارت کند (polkit) و ربات در
  حالت ویزارد می‌ماند؛ حالا `run.py` یک سوپروایزر است و **بدون ری‌استارت** polling را شروع می‌کند
- `deleteWebhook` خودکار (رفع `409 Conflict`) + بک‌آف تدریجی + `heartbeat`/`bot_ready`/`last_error`
- `/bot/health` وضعیت زندهٔ polling را برمی‌گرداند و دکمه **🧪 تست ربات** در پنل اضافه شد
- تست جدید `tests/test_runtime.py` (۱۶ سنجه) همین سناریو را پوشش می‌دهد

## تغییرات نسخه ۱.۳.۱

- **رفع خطای نصب ربات**: تنظیمات به `/var/lib/digitalxsh/bot` (قابل نوشتن برای سرویس hardened) منتقل شد؛
  پنل دیگر اتصال را قطع نمی‌کند (صفحه خطای خوانا + لاگ در journald) و کارت «سلامت نصب» اضافه شد
- **رفع قطعی ۵۲۱**: ساخت خودکار `listen 443 ssl` + گواهی، تست `--resolve` روی ۸۰/۴۴۳،
  تشخیص AAAA/A-record، و اجرای خودکار `doctor.sh --yes` در پایان هر آپدیت
- نصب خودکار `python3` و تعمیر خودکار سرویس ربات در doctor
- تست جدید `tests/test_panel.py` (۳۰ سنجه)

## تغییرات نسخه ۱.۳.۰

- **ربات پایتون با ۵۰ قابلیت** + پنل وب `/bot` (راه‌اندازی اولیه با توکن و آیدی مدیر) → [`BOT.md`](BOT.md)
- پرداخت **Stars / کارت / Gram / USDT / کیف پول**، کد تخفیف، کیف پول، پاداش دعوت
- پنل مدیریت درون ربات: آمار، سفارش‌ها، دسته، محصول، کوپن، Broadcast، تیکت، تنظیمات، CSV
- `update.sh` بازنویسی شد: اعتبارسنجی، اسنپ‌شات، **تست سلامت**، **rollback خودکار** و **اجرای خودکار `doctor.sh`** برای رفع ۵۲۱
- `/api/health` فیلد `bot` را برمی‌گرداند؛ `/bot` در `robots.txt` مسدود است

## تغییرات نسخه ۱.۲.۰

۵ زبان (افزودن کره‌ای و چینی)، مگا منو، ۱۰ صفحه جدید (درباره ما، همکاران، وضعیت، پیگیری و …)،
برچسب «قیمت توافقی» برای سرویس‌های متغیر و اسکریپت `doctor.sh` برای رفع خطای 521 — جزئیات در
[CHANGELOG.md](CHANGELOG.md).

## تغییرات نسخه ۱.۱.۰

۲۰ آپدیت این نسخه (قیمت‌های جدید، سفارش‌ساز دو مرحله‌ای، کد تخفیف، سوییچ دلار، صفحه‌های سرویس،
پنل لیدها، بکاپ روزانه و …) در [CHANGELOG.md](CHANGELOG.md) فهرست شده است.

---

## 🤖 Telegram bot

The v1.3.0 bot is written in **Python** (stdlib only) and lives at `/opt/digitalxsh/bot`.
It is served behind `/bot` by the Node server (internal port `127.0.0.1:3010`, never exposed).
First visit to `/bot` asks for the **bot token** and **admin id**, then locks the panel behind a password.
Full guide: [`BOT.md`](BOT.md) · `systemctl status digitalxsh-bot` · `journalctl -u digitalxsh-bot -f`

## English quick start

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/install.sh) --domain yourdomain.com --ssl-email you@mail.com
```

A zero-dependency Node.js storefront for Telegram Premium / Stars / Gram: trilingual
(fa/en/ar with RTL), dark & light themes, custom animations, instant Telegram-bot ordering,
PWA, health endpoints, and a Debian installer that configures systemd + nginx + firewall
so Cloudflare never returns **521** again.

Edit prices → `public/assets/js/config.js` · Edit copy → `public/assets/js/i18n.js`.

---

<div align="center">

**سفارش از ربات:** [@digitalxshagent](https://t.me/digitalxshagent) · **کانال:** [@digitalxsh](https://t.me/digitalxsh)

گران نخرید، ارزان بخرید ✨

</div>
