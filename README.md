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

</div>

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
- **سفارش‌ساز سریع**: انتخاب سرویس + پلن + تعداد → مبلغ تقریبی → پیام آماده در ربات تلگرام
  (`t.me/digitalxshagent?text=…`) با متن زبان فعلی
- راهنمای ۳/۴ مرحله‌ای خرید، چرا ما، نظرات مشتریان، سوالات متداول، باکس CTA، فوتر کامل
- مودال حریم خصوصی و قوانین، کپی آیدی ربات، دکمه شناور تلگرام، نوار پیشرفت اسکرول

**فنی**
- **بدون هیچ dependency** — فقط Node.js استاندارد (بدون `npm install`، بدون build)
- گزیپ/Brotli با کش، ETag، `Cache-Control` هوشمند، هدرهای امنیتی (CSP, HSTS, nosniff…)
- سرور `0.0.0.0`/`::` دوگانه، keep-alive، graceful shutdown، تایم‌اوت‌های تنظیم‌شده
- API کوچک: `/healthz` و `/api/health` (uptime، نسخه، حافظه)، `POST /api/lead` با ریت‌لیمیت
  که لیدها را در `data/leads.jsonl` ثبت می‌کند
- PWA (manifest + service worker با کش آفلاین)، `robots.txt`، `sitemap.xml`،
  Open Graph/Twitter Card، داده ساختاریافته Schema.org (Organization, WebSite, Service)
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
│   ├── assets/js/config.js   # ⚙️ قیمت‌ها، آیدی ربات، سرویس‌ها
│   ├── assets/js/i18n.js     # 📝 متن‌های fa / en / ar
│   ├── assets/js/app.js      # منطق سایت (i18n، سفارش‌ساز، اسلایدر، انیمیشن)
│   ├── assets/fonts/         # Vazirmatn + Manrope (self-host woff2)
│   ├── assets/img/           # لوگو، فاوآیکون، تصویر OG
│   ├── manifest.webmanifest · sw.js · robots.txt · sitemap.xml
├── install.sh                # نصب تک‌دستوری (Node + systemd + nginx + فایروال + تست)
├── update.sh · uninstall.sh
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

---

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
