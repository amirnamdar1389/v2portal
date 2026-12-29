#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — updater v1.3
#  کد را از گیت‌هاب به‌روزرسانی می‌کند، تنظیمات شما را حفظ می‌کند، سرویس را
#  تست می‌کند و در صورت خرابی به نسخه قبلی برمی‌گردد (رفع ۵۲۱).
#
#   Usage:
#     bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
#     bash update.sh --dir /opt/digitalxsh --branch main --yes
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
    --help|-h) sed -n '6,12p' "$0"; exit 0 ;;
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
  install -d -m 700 -o digitalxsh -g digitalxsh /etc/digitalxsh-bot 2>/dev/null || true
  install -d -m 750 -o digitalxsh -g digitalxsh "$DATA_DIR" 2>/dev/null || true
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
Environment=BOT_CONFIG=/etc/digitalxsh-bot/config.json
Environment=BOT_DB=${DATA_DIR}/bot.db
Environment=BOT_SERVICE=${BOT_SERVICE}
ExecStart=/usr/bin/python3 ${APP_DIR}/bot/run.py
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true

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
systemctl start "$BOT_SERVICE" >/dev/null 2>&1 || true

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

ok "به‌روزرسانی کامل شد — نسخه ${NEW_VERSION:-?} در حال اجراست"
if systemctl is-active --quiet "$BOT_SERVICE"; then
  ok "سرویس ربات فعال است → /bot (اولین ورود: توکن ربات + آیدی مدیر)"
else
  warn "سرویس ربات غیرفعال است: journalctl -u ${BOT_SERVICE} -n 30"
fi
curl -fsS --max-time 3 "http://127.0.0.1:${PORT_NOW}/healthz" >/dev/null 2>&1 && ok "تست سلامت موفق" || warn "تست سلامت پاسخ نداد"
ok "پنل لیدها: https://<دامنه>/admin?token=$(sed -n 's/^ADMIN_TOKEN=//p' /etc/digitalxsh.env | head -1)"
ok "پنل ربات: https://<دامنه>/bot"
ok "اگر ۵۲۱ دیدید: bash ${APP_DIR}/doctor.sh --domain <دامنه> --yes"
ok "پاک کردن کش کلادفلر: Dash → Caching → Purge Everything"
