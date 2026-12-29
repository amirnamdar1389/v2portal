#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — updater (کد را از گیت‌هاب به‌روزرسانی می‌کند و تنظیمات شما را
#  حفظ می‌کند).  Usage:
#     bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/update.sh)
#     bash update.sh --dir /opt/digitalxsh --branch main
# =============================================================================
set -Eeuo pipefail

REPO="amirnamdar1389/v2portal"
BRANCH="main"
APP_DIR="/opt/digitalxsh"
SERVICE_NAME="digitalxsh"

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
    --help|-h) sed -n '4,9p' "$0"; exit 0 ;;
    *) die "گزینه ناشناخته: $1" ;;
  esac
done

[[ "${EUID}" -eq 0 ]] || exec sudo -E bash "$0" "$@"
[[ -d "$APP_DIR" ]] || die "مسیر نصب پیدا نشد: $APP_DIR (اول install.sh را اجرا کنید)"

TMP="$(mktemp -d /tmp/dxs-update.XXXXXX)"; trap 'rm -rf "$TMP"' EXIT
log "دانلود آخرین نسخه ($REPO@$BRANCH)…"
curl -fsSL --retry 3 --max-time 90 "https://codeload.github.com/${REPO}/tar.gz/refs/heads/${BRANCH}" -o "$TMP/app.tar.gz" \
  || die "دانلود ناموفق بود"
mkdir -p "$TMP/src" && tar -xzf "$TMP/app.tar.gz" -C "$TMP/src" --strip-components=1
[[ -f "$TMP/src/server.js" ]] || die "بسته معتبر نیست"

# --- حفظ شخصی‌سازی‌ها ---
BACKUP="$TMP/backup"; mkdir -p "$BACKUP"
for f in public/assets/js/config.js public/assets/js/i18n.js public/assets/js/i18n-extra.js public/assets/css/main.css; do
  [[ -f "$APP_DIR/$f" ]] && cp -a "$APP_DIR/$f" "$BACKUP/$(basename "$f")"
done
ok "پشتیبان‌گیری از تنظیمات انجام شد"

rm -rf "$APP_DIR/public" "$APP_DIR/deploy"
cp -a "$TMP/src/." "$APP_DIR/"

# --- بازگرداندن فایل‌های شخصی‌سازی‌شده اگر تغییر کرده باشند ---
for name in config.js i18n.js i18n-extra.js; do
  if [[ -f "$BACKUP/$name" ]] && ! cmp -s "$BACKUP/$name" "$TMP/src/public/assets/js/$name"; then
    cp -a "$BACKUP/$name" "$APP_DIR/public/assets/js/$name"
    warn "$name شخصی‌سازی‌شده بود و حفظ شد (نسخه جدید: ${name}.new)"
    cp -a "$TMP/src/public/assets/js/$name" "$APP_DIR/public/assets/js/$name.new" || true
  fi
done
if [[ -f "$BACKUP/main.css" ]] && ! cmp -s "$BACKUP/main.css" "$TMP/src/public/assets/css/main.css"; then
  cp -a "$BACKUP/main.css" "$APP_DIR/public/assets/css/main.css"
  warn "main.css شخصی‌سازی‌شده بود و حفظ شد"
fi

# --- ساخت (یا حفظ) توکن پنل مدیریت و تایمر بکاپ روی نسخه‌های قدیمی‌تر ---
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
  ok "بکاپ روزانه ۰۳:۳۰ فعال شد (۷ نسخه در /var/backups/digitalxsh)"
fi
chmod +x "${APP_DIR}/backup.sh" 2>/dev/null || true

chown -R digitalxsh:digitalxsh "$APP_DIR" 2>/dev/null || true
systemctl restart "$SERVICE_NAME"
sleep 1.5
if systemctl is-active --quiet "$SERVICE_NAME"; then
  ok "به‌روزرسانی کامل شد — سرویس در حال اجراست"
  ok "برای عیب‌یابی 521: bash ${APP_DIR}/doctor.sh --domain <دامنه> --yes"
  ok "پنل لیدها: https://<دامنه>/admin?token=$(sed -n 's/^ADMIN_TOKEN=//p' /etc/digitalxsh.env | head -1)"
  curl -fsS --max-time 3 "http://127.0.0.1:$(systemctl show -p Environment --value "$SERVICE_NAME" | tr ' ' '\n' | sed -n 's/^PORT=//p' | head -1)/healthz" >/dev/null 2>&1 \
    && ok "تست سلامت موفق" || warn "تست سلامت پاسخ نداد — journalctl -u $SERVICE_NAME -n 40"
else
  journalctl -u "$SERVICE_NAME" -n 40 --no-pager || true
  die "سرویس بعد از به‌روزرسانی بالا نیامد"
fi
