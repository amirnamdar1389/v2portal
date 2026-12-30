#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — updater v1.3
#  کد را از گیت‌هاب به‌روزرسانی می‌کند، تنظیمات شما را حفظ می‌کند، سرویس را
#  تست می‌کند و در صورت خرابی به نسخه قبلی برمی‌گردد (رفع ۵۲۱).
#
#   Usage:
#     bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
#     bash update.sh --dir /opt/digitalxsh --branch main --yes
#     bash update.sh --title-window    # مسلح‌کردن دوبارهٔ عنوان موقت ۱۰ دقیقه‌ای
# =============================================================================
set -Eeuo pipefail

REPO="amirnamdar1389/v2portal"
BRANCH="main"
APP_DIR="/opt/digitalxsh"
DATA_DIR="/var/lib/digitalxsh"
SERVICE_NAME="digitalxsh"
BOT_SERVICE="digitalxsh-bot"
BOT_PORT="3010"
ASSUME_YES="0"
RUN_DOCTOR="1"
DOMAIN_ARG=""
TITLE_WINDOW="0"

C_RESET=$'\033[0m'; C_G=$'\033[38;5;42m'; C_C=$'\033[38;5;45m'; C_Y=$'\033[38;5;220m'; C_R=$'\033[38;5;203m'
log()  { printf '%s▸%s %s\n' "$C_C" "$C_RESET" "$*"; }
ok()   { printf '%s✔%s %s\n' "$C_G" "$C_RESET" "$*"; }
warn() { printf '%s!%s %s\n' "$C_Y" "$C_RESET" "$*"; }
die()  { printf '%s✖%s %s\n' "$C_R" "$C_RESET" "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dir) APP_DIR="${2:-}"; shift 2 ;;
    --branch) BRANCH="${2:-}"; shift 2 ;;
    --repo) REPO="${2:-}"; shift 2 ;;
    --yes|-y) ASSUME_YES="1"; shift ;;
    --domain) DOMAIN_ARG="${2:-}"; shift 2 ;;
    --no-doctor) RUN_DOCTOR="0"; shift ;;
    --title-window) TITLE_WINDOW="1"; shift ;;
    --help|-h) sed -n '6,11p' "$0"; exit 0 ;;
    *) die "گزینه ناشناخته: $1" ;;
  esac
done

[[ "${EUID}" -eq 0 ]] || exec sudo -E bash "$0" "$@"
[[ -d "$APP_DIR" ]] || die "مسیر نصب پیدا نشد: $APP_DIR (اول install.sh را اجرا کنید)"

TMP="$(mktemp -d /tmp/dxs-update.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

# ─────────────────────────────── 1. دانلود ──────────────────────────────────
log "دانلود آخرین نسخه ($REPO@$BRANCH)…"
curl -fsSL --retry 3 --max-time 120 \
  "https://codeload.github.com/${REPO}/tar.gz/refs/heads/${BRANCH}" -o "$TMP/app.tar.gz" \
  || die "دانلود ناموفق بود — اتصال سرور به گیت‌هاب را بررسی کنید"
mkdir -p "$TMP/src" && tar -xzf "$TMP/app.tar.gz" -C "$TMP/src" --strip-components=1
[[ -f "$TMP/src/server.js" ]] || die "بسته دانلودشده معتبر نیست"

NEW_VERSION="$(sed -n "s/^const VERSION = '\(.*\)';/\1/p" "$TMP/src/server.js" | head -1)"
ok "نسخه جدید: ${NEW_VERSION:-unknown}"

# پایتون برای سرویس ربات لازم است
if ! command -v python3 >/dev/null 2>&1; then
  warn "python3 نصب نیست — نصب می‌شود"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 >/dev/null 2>&1 || true
fi
PYTHON_BIN="$(command -v python3 || true)"
[[ -n "$PYTHON_BIN" ]] && ok "Python $("$PYTHON_BIN" -c 'import sys;print(".".join(map(str,sys.version_info[:3])))')" \
  || warn "python3 در دسترس نیست — ربات بالا نمی‌آید (apt install python3)"

# ─────────────────────── 2. صحت‌سنجی قبل از تغییر ───────────────────────────
if command -v node >/dev/null 2>&1; then
  node --check "$TMP/src/server.js" >/dev/null 2>&1 || die "server.js جدید خطای سینتکس دارد — آپدیت لغو شد"
  for f in "$TMP/src/public/assets/js/"*.js; do
    node --check "$f" >/dev/null 2>&1 || die "خطای سینتکس در $(basename "$f") — آپدیت لغو شد"
  done
  ok "بررسی سینتکس JS پاس شد"
fi
if command -v python3 >/dev/null 2>&1 && [[ -d "$TMP/src/bot" ]]; then
  python3 -m py_compile "$TMP/src/bot/"*.py 2>/dev/null || warn "کامپایل پایتون ربات هشدار داد (ادامه می‌دهیم)"
fi

# ───────────────────────── 3. پشتیبان و تنظیمات ─────────────────────────────
BACKUP="$TMP/backup"; mkdir -p "$BACKUP"
for f in public/assets/js/config.js public/assets/js/i18n.js public/assets/js/i18n-extra.js public/assets/css/main.css; do
  [[ -f "$APP_DIR/$f" ]] && cp -a "$APP_DIR/$f" "$BACKUP/$(basename "$f")"
done
log "ساخت اسنپ‌شات از نصب فعلی…"
tar czf "$TMP/prev.tgz" -C "$APP_DIR" --exclude=node_modules . 2>/dev/null || warn "اسنپ‌شات ناقص است"
ok "پشتیبان‌گیری انجام شد"

# پنجرهٔ عنوان اینماد — یک‌بار به‌ازای هر نصب، یا به‌صورت دستی با --title-window
arm_title_window() {
  local mode="${1:-auto}" info
  mkdir -p "$APP_DIR/data"
  info="$("${PYTHON_BIN:-python3}" -c 'import json,sys,os,time
cfg_path, state_path, marker, mode = sys.argv[1:5]
try:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
except Exception:
    cfg = {}
if mode != "force":
    if cfg.get("enabled") is False:
        sys.exit(0)
    if os.path.exists(marker):
        sys.exit(0)
title = str(cfg.get("title") or "78485136")
seconds = max(30, min(3600, int(cfg.get("seconds") or 600)))
now = int(time.time())
os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
json.dump({"title": title, "started": now, "until": now + seconds},
          open(state_path, "w", encoding="utf-8"))
open(marker, "w", encoding="utf-8").write(str(now))
print(title, seconds)' "$APP_DIR/public/assets/data/title-window.json" \
    "$APP_DIR/data/title-window.json" "$APP_DIR/data/enamad-window.armed" "$mode" 2>/dev/null || true)"
  if [[ -n "$info" ]]; then
    ok "پنجرهٔ عنوان اینماد فعال شد → «${info%% *}» به مدت ${info##* } ثانیه (سپس خودکار به «دیجیتال ایکسش» برمی‌گردد)"
    warn "همین حالا در پنل اینماد سه دکمهٔ «تایید بارگذاری»، «تایید عنوان» و «تایید متانگ» را بزنید"
  fi
}

# ─────────────────────────────── 4. استقرار ────────────────────────────────
systemctl stop "$SERVICE_NAME" >/dev/null 2>&1 || true
systemctl stop "$BOT_SERVICE" >/dev/null 2>&1 || true

rm -rf "$APP_DIR/public" "$APP_DIR/deploy" "$APP_DIR/bot" "$APP_DIR/bot" 2>/dev/null || true
cp -a "$TMP/src/." "$APP_DIR/"

# بازگرداندن فایل‌های شخصی‌سازی‌شده
for name in config.js i18n.js i18n-extra.js; do
  if [[ -f "$BACKUP/$name" ]] && ! cmp -s "$BACKUP/$name" "$TMP/src/public/assets/js/$name"; then
    cp -a "$BACKUP/$name" "$APP_DIR/public/assets/js/$name"
    warn "$name شخصی‌سازی‌شده بود و حفظ شد (نسخه جدید: ${name}.new)"
    cp -a "$TMP/src/public/assets/js/$name" "$APP_DIR/public/assets/js/$name.new" 2>/dev/null || true
  fi
done
if [[ -f "$BACKUP/main.css" ]] && ! cmp -s "$BACKUP/main.css" "$TMP/src/public/assets/css/main.css"; then
  cp -a "$BACKUP/main.css" "$APP_DIR/public/assets/css/main.css"
  warn "main.css شخصی‌سازی‌شده بود و حفظ شد"
fi

chmod +x "$APP_DIR"/*.sh 2>/dev/null || true
chown -R digitalxsh:digitalxsh "$APP_DIR" 2>/dev/null || true
ok "فایل‌ها مستقر شدند"

# ───────────────────────── 5. توکن ادمین + بکاپ ─────────────────────────────
if [[ ! -f /etc/digitalxsh.env ]]; then
  printf '# DigitalXSh runtime secrets (created by update.sh)\nADMIN_TOKEN=%s\n' \
    "$(head -c 32 /dev/urandom | sha256sum | cut -c1-32)" > /etc/digitalxsh.env
  chmod 600 /etc/digitalxsh.env
  ok "توکن پنل مدیریت ساخته شد → /etc/digitalxsh.env"
fi

if [[ ! -f /etc/systemd/system/${SERVICE_NAME}-backup.timer ]]; then
  cat > /etc/systemd/system/${SERVICE_NAME}-backup.service <<BKEOF
[Unit]
Description=DigitalXSh backup (leads + custom config)

[Service]
Type=oneshot
ExecStart=/usr/bin/env bash ${APP_DIR}/backup.sh
BKEOF
  cat > /etc/systemd/system/${SERVICE_NAME}-backup.timer <<BKEOF
[Unit]
Description=Daily DigitalXSh backup

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
BKEOF
  systemctl daemon-reload
  systemctl enable --now ${SERVICE_NAME}-backup.timer >/dev/null 2>&1 || true
  ok "بکاپ روزانه ۰۳:۳۰ فعال شد"
fi

# ────────────────────────── 6. سرویس ربات پایتون ────────────────────────────
if command -v python3 >/dev/null 2>&1 && [[ -f "$APP_DIR/bot/run.py" ]]; then
  install -d -m 750 -o digitalxsh -g digitalxsh "$DATA_DIR" 2>/dev/null || true
  install -d -m 700 -o digitalxsh -g digitalxsh "$DATA_DIR/bot" 2>/dev/null || true
  # مهاجرت تنظیمات نسخه ۱.۳.۰ (/etc فقط-خواندنی) به StateDirectory قابل نوشتن
  if [[ -f /etc/digitalxsh-bot/config.json && ! -f "${DATA_DIR}/bot/config.json" ]]; then
    cp -a /etc/digitalxsh-bot/config.json "${DATA_DIR}/bot/config.json" 2>/dev/null || true
    chown digitalxsh:digitalxsh "${DATA_DIR}/bot/config.json" 2>/dev/null || true
    ok "تنظیمات ربات به ${DATA_DIR}/bot منتقل شد"
  fi
  cat > /etc/systemd/system/${BOT_SERVICE}.service <<BOTEOF
[Unit]
Description=DigitalXSh Telegram bot + web setup panel
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=digitalxsh
Group=digitalxsh
WorkingDirectory=${APP_DIR}
Environment=PYTHONUNBUFFERED=1
Environment=BOT_HOST=127.0.0.1
Environment=BOT_PORT=${BOT_PORT}
Environment=BOT_CONFIG=${DATA_DIR}/bot/config.json
Environment=BOT_DB=${DATA_DIR}/bot/bot.db
Environment=BOT_DATA_DIR=${DATA_DIR}/bot
Environment=BOT_SERVICE=${BOT_SERVICE}
ExecStart=${PYTHON_BIN:-/usr/bin/python3} ${APP_DIR}/bot/run.py
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
ReadWritePaths=${DATA_DIR}

[Install]
WantedBy=multi-user.target
BOTEOF
  systemctl daemon-reload
  systemctl enable "$BOT_SERVICE" >/dev/null 2>&1 || true
  ok "سرویس ربات تنظیم شد (پنل: /bot)"
else
  warn "python3 یا پوشه bot پیدا نشد — سرویس ربات نصب نشد"
fi

# ─────────────────────── 7. راه‌اندازی + تست سلامت ──────────────────────────
PORT_NOW="$(systemctl show -p Environment --value "$SERVICE_NAME" 2>/dev/null | tr ' ' '\n' | sed -n 's/^PORT=//p' | head -1)"
PORT_NOW="${PORT_NOW:-3000}"

systemctl daemon-reload
systemctl start "$SERVICE_NAME" >/dev/null 2>&1 || true
systemctl restart "$BOT_SERVICE" >/dev/null 2>&1 || true   # restart = پیکربندی جدید هم اعمال شود

HEALTHY="0"
for _ in $(seq 1 20); do
  sleep 1
  if curl -fsS --max-time 2 "http://127.0.0.1:${PORT_NOW}/healthz" >/dev/null 2>&1; then HEALTHY="1"; break; fi
done

if [[ "$HEALTHY" != "1" ]] || ! systemctl is-active --quiet "$SERVICE_NAME"; then
  warn "سایت بعد از آپدیت پاسخ نداد — بازگردانی نسخه قبلی…"
  systemctl stop "$SERVICE_NAME" >/dev/null 2>&1 || true
  tar xzf "$TMP/prev.tgz" -C "$APP_DIR" 2>/dev/null || warn "بازگردانی ناقص بود"
  chown -R digitalxsh:digitalxsh "$APP_DIR" 2>/dev/null || true
  systemctl start "$SERVICE_NAME" >/dev/null 2>&1 || true
  sleep 2
  journalctl -u "$SERVICE_NAME" -n 30 --no-pager || true
  if [[ -f "$APP_DIR/doctor.sh" ]]; then
    warn "اجرای خودکار doctor.sh برای رفع ۵۲۱…"
    bash "$APP_DIR/doctor.sh" --yes || true
  fi
  die "آپدیت ناموفق بود؛ نسخه قبلی برگردانده شد. اگر خطای کلادفلر ۵۲۱ دیدید: bash $APP_DIR/doctor.sh --yes"
fi

if [[ "$TITLE_WINDOW" == "1" ]]; then
  arm_title_window force
else
  arm_title_window auto
fi

ok "به‌روزرسانی کامل شد — نسخه ${NEW_VERSION:-?} در حال اجراست"

if systemctl is-active --quiet "$BOT_SERVICE"; then
  ok "سرویس ربات فعال است → /bot (اولین ورود: توکن ربات + آیدی مدیر)"
  BOT_JSON="$(curl -s -m 5 "http://127.0.0.1:${BOT_PORT}/bot/health" 2>/dev/null || true)"
  if [[ "$BOT_JSON" == *'"configured": true'* ]]; then
    if [[ "$BOT_JSON" == *'"ready": true'* ]]; then
      ok "polling ربات فعال است — ربات جواب می‌دهد"
    else
      warn "ربات ساخته شده ولی polling فعال نیست → اجرای doctor.sh آن را تعمیر می‌کند"
    fi
    if [[ "$BOT_JSON" == *'"stars_pay_enabled": false'* ]]; then
      ok "درگاه پرداخت استارز غیرفعال است (خرید استارز با کارت/گرام/کیف پول)"
    fi
    RATE_LINE="$(printf '%s' "$BOT_JSON" | sed -n 's/.*"ton_toman": \([0-9]*\).*"stars_toman": \([0-9]*\).*/GRAM=\1 STAR=\2/p')"
    if [[ -n "$RATE_LINE" ]]; then
      ok "نرخ لحظه‌ای: ${RATE_LINE} (تومان) — از پنل /bot قابل تغییر است"
    fi
    if [[ "$BOT_JSON" == *'"ages": null'* || "$BOT_JSON" == *'"ton_toman": 0'* ]]; then
      warn "نرخ زنده هنوز دریافت نشده؛ در پنل /bot کارت «نرخ لحظه‌ای» را ببینید (یا نرخ دستی بگذارید)"
    fi
  else
    ok "ربات آماده راه‌اندازی است — آدرس /bot را باز کنید"
  fi
else
  warn "سرویس ربات غیرفعال است: journalctl -u ${BOT_SERVICE} -n 30"
fi
curl -fsS --max-time 3 "http://127.0.0.1:${PORT_NOW}/healthz" >/dev/null 2>&1 && ok "تست سلامت موفق" || warn "تست سلامت پاسخ نداد"
HOME_TITLE="$(curl -s --max-time 4 "http://127.0.0.1:${PORT_NOW}/" 2>/dev/null | sed -n 's:.*<title>\([^<]*\)</title>.*:\1:p' | head -1)"
if [[ -n "$HOME_TITLE" ]]; then
  ok "عنوان صفحه اصلی: ${HOME_TITLE}"
  if [[ "$HOME_TITLE" == "78485136" ]]; then
    warn "پنجرهٔ عنوان موقت فعال است — ۱۰ دقیقه بعد خودکار به «دیجیتال ایکسش» برمی‌گردد"
    warn "پس از پایان، پنل تأیید سایت را بررسی کنید و در صورت نیاز کش کلادفلر را پاک کنید"
  fi
fi
# ── چک‌لیست سه مرحلهٔ اینماد (فایل / عنوان / متاتگ)
ENAMAD_CODE="78485136"
ENAMAD_TXT_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:${PORT_NOW}/${ENAMAD_CODE}.txt" 2>/dev/null || true)"
ENAMAD_TXT_SIZE="$(curl -s --max-time 4 "http://127.0.0.1:${PORT_NOW}/${ENAMAD_CODE}.txt" 2>/dev/null | wc -c | tr -d ' ')"
HOME_HTML="$(curl -s --max-time 5 "http://127.0.0.1:${PORT_NOW}/" 2>/dev/null || true)"
if [[ "$ENAMAD_TXT_CODE" == "200" ]]; then
  ok "اینماد ۱/۳ — فایل ${ENAMAD_CODE}.txt در ریشه سرو می‌شود (${ENAMAD_TXT_SIZE:-0} بایت) → «تایید بارگذاری»"
else
  warn "اینماد ۱/۳ — فایل ${ENAMAD_CODE}.txt پاسخ ${ENAMAD_TXT_CODE:-?} داد؛ public/ را بررسی کنید"
fi
if [[ "$HOME_TITLE" == "$ENAMAD_CODE" ]]; then
  ok "اینماد ۲/۳ — عنوان صفحه اصلی «${HOME_TITLE}» است → «تایید عنوان» (تا ۱۰ دقیقه فعال می‌ماند)"
else
  warn "اینماد ۲/۳ — عنوان الان «${HOME_TITLE:-?}» است؛ برای شروع پنجره: bash update.sh --title-window"
fi
if [[ "$HOME_HTML" == *"name=\"enamad\" content=\"${ENAMAD_CODE}\""* ]]; then
  ok "اینماد ۳/۳ — متاتگ <meta name=\"enamad\" content=\"${ENAMAD_CODE}\" /> در هدر اصلی هست → «تایید متانگ»"
else
  warn "اینماد ۳/۳ — متاتگ enamad در صفحه اصلی پیدا نشد؛ کش کلادفلر را پاک کنید"
fi
if [[ "$ENAMAD_TXT_CODE" == "200" && "$HOME_TITLE" == "$ENAMAD_CODE" && "$HOME_HTML" == *"name=\"enamad\""* ]]; then
  ok "هر سه مرحلهٔ اینماد آماده است — همین حالا در پنل reg2.enamad.ir سه دکمهٔ تأیید را پشت سر هم بزنید"
  warn "پس از پایان، عنوان خودکار به «دیجیتال ایکسش» برمی‌گردد (بدون کار اضافه)"
fi

APP_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:${PORT_NOW}/app" 2>/dev/null || true)"
[[ "$APP_CODE" == "200" ]] && ok "اپلیکیشن اختصاصی فعال است → https://<دامنه>/app" \
  || warn "اپلیکیشن /app پاسخ ${APP_CODE:-?} داد — node server.js را ببینید"
SITEMAP_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:${PORT_NOW}/sitemap.xml" 2>/dev/null || true)"
[[ "$SITEMAP_CODE" == "200" ]] && ok "سئو: sitemap.xml و rss.xml فعال‌اند (وبلاگ: /blog)" \
  || warn "sitemap.xml پاسخ ${SITEMAP_CODE:-?} داد"
ok "پنل لیدها: https://<دامنه>/admin?token=$(sed -n 's/^ADMIN_TOKEN=//p' /etc/digitalxsh.env | head -1)"
ok "پنل ربات: https://<دامنه>/bot  ·  ۱۰۰ امکانات: https://<دامنه>/bot/features"
ok "اپلیکیشن: https://<دامنه>/app  ·  وبلاگ: https://<دامنه>/blog"
if [[ "$RUN_DOCTOR" == "1" && -f "$APP_DIR/doctor.sh" ]]; then
  echo
  log "بررسی خودکار Cloudflare 521 / nginx / پورت ۴۴۳ (doctor.sh)…"
  DOCTOR_ARGS=(--yes)
  [[ -n "$DOMAIN_ARG" ]] && DOCTOR_ARGS+=(--domain "$DOMAIN_ARG")
  bash "$APP_DIR/doctor.sh" "${DOCTOR_ARGS[@]}" || warn "doctor.sh هشدار داد — خروجی بالا را ببینید"
fi
ok "اگر باز هم ۵۲۱ دیدید: bash ${APP_DIR}/doctor.sh --domain <دامنه> --yes"
ok "پاک کردن کش کلادفلر: Dash → Caching → Purge Everything"
