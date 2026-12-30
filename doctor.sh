#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — Doctor / Cloudflare 521 fixer
#  عیب‌یابی و تعمیر خودکار «Web server is down / Error 521» و مشکلات مشابه
#
#  اجرا (روی سرور، با root):
#     bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/doctor.sh)
#     bash doctor.sh --domain digitalxsh.ir            # با دامنه مشخص
#     bash doctor.sh --domain digitalxsh.ir --port 3000 --yes
# =============================================================================
set -Eeuo pipefail

DOMAIN=""
APP_DIR="/opt/digitalxsh"
DATA_DIR="/var/lib/digitalxsh"
SERVICE_NAME="digitalxsh"
PORT_OVERRIDE=""
ASSUME_YES="0"
NGINX_SITE=""

C_RESET=$'\033[0m'; C_G=$'\033[38;5;42m'; C_C=$'\033[38;5;45m'; C_Y=$'\033[38;5;220m'; C_R=$'\033[38;5;203m'; C_B=$'\033[1m'
log()  { printf '%s▸%s %s\n' "$C_C" "$C_RESET" "$*"; }
ok()   { printf '%s✔%s %s\n' "$C_G" "$C_RESET" "$*"; }
warn() { printf '%s!%s %s\n' "$C_Y" "$C_RESET" "$*"; }
bad()  { printf '%s✖%s %s\n' "$C_R" "$C_RESET" "$*"; }
die()  { printf '%s✖%s %s\n' "$C_R" "$C_RESET" "$*" >&2; exit 1; }
ask()  { [[ "$ASSUME_YES" == "1" ]] && return 0; read -rp "$(printf '%s?%s %s [y/N] ' "$C_Y" "$C_RESET" "$1")" a; [[ "$a" =~ ^[Yy]$ ]]; }

FIXED=(); PROBLEMS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain) DOMAIN="${2:-}"; shift 2 ;;
    --port)   PORT_OVERRIDE="${2:-}"; shift 2 ;;
    --dir)    APP_DIR="${2:-}"; shift 2 ;;
    --service) SERVICE_NAME="${2:-}"; shift 2 ;;
    --yes|-y) ASSUME_YES="1"; shift ;;
    --help|-h) sed -n '3,10p' "$0"; exit 0 ;;
    *) die "گزینه ناشناخته: $1" ;;
  esac
done

[[ "${EUID}" -eq 0 ]] || exec sudo -E bash "$0" "$@"

printf '\n%sDigitalXSh Doctor%s — بررسی سلامت سرویس و رفع خطای Cloudflare 521\n' "$C_B" "$C_RESET"
printf '═%.0s' {1..66}; printf '\n'

# ---------------------------------------------------------------- 0. env
if [[ -z "$DOMAIN" && -f /etc/nginx/sites-enabled/digitalxsh.conf ]]; then
  DOMAIN="$(sed -n 's/^[[:space:]]*server_name[[:space:]]\+\([a-z0-9.*-]*\).*/\1/p' /etc/nginx/sites-enabled/digitalxsh.conf | head -1)"
fi
if [[ -z "$DOMAIN" && -f /etc/nginx/sites-available/digitalxsh ]]; then
  DOMAIN="$(sed -n 's/^[[:space:]]*server_name[[:space:]]\+\([a-z0-9.*-]*\).*/\1/p' /etc/nginx/sites-available/digitalxsh | head -1)"
fi
[[ -n "$DOMAIN" ]] || DOMAIN="$(hostname -f 2>/dev/null || true)"
[[ -n "$DOMAIN" ]] || DOMAIN="$(grep -oP '(?<=DOMAIN=).*' /opt/digitalxsh/.install-flags 2>/dev/null | head -1 || true)"
[[ -n "$DOMAIN" ]] && ok "دامنه: $DOMAIN" || warn "دامنه تشخیص داده نشد — با --domain مشخص کنید"

PORT="${PORT_OVERRIDE:-}"
[[ -n "$PORT" ]] || PORT="$(systemctl show -p Environment --value "$SERVICE_NAME" 2>/dev/null | tr ' ' '\n' | sed -n 's/^PORT=//p' | head -1 || true)"
[[ -n "$PORT" ]] || PORT=3000
ok "پورت برنامه: $PORT"

LISTEN_IPS="$(ss -ltnH 2>/dev/null | awk '{print $4}' | sort -u)"
has_listen() { grep -qE "[:.]$1\$" <<<"$LISTEN_IPS"; }

# ---------------------------------------------------------------- 1. سرویس برنامه
log "بررسی سرویس systemd «$SERVICE_NAME»"
if ! systemctl list-unit-files 2>/dev/null | grep -q "^${SERVICE_NAME}\.service"; then
  PROBLEMS+=("unit سرویس $SERVICE_NAME وجود ندارد — نصب کامل نشده است")
  bad "unit سرویس پیدا نشد (install.sh را اجرا کنید)"
else
  if systemctl is-active --quiet "$SERVICE_NAME"; then
    ok "سرویس در حال اجراست"
  else
    bad "سرویس خاموش است → راه‌اندازی مجدد"
    systemctl restart "$SERVICE_NAME" || true
    sleep 2
    if systemctl is-active --quiet "$SERVICE_NAME"; then
      ok "سرویس بالا آمد"; FIXED+=("restart سرویس")
    else
      journalctl -u "$SERVICE_NAME" -n 30 --no-pager || true
      PROBLEMS+=("سرویس بالا نمی‌آید — لاگ بالا را ببینید")
    fi
  fi
fi

# ---------------------------------------------------------------- 2. شنود پورت
log "بررسی شنود پورت $PORT"
if has_listen "$PORT"; then
  ok "پورت $PORT باز است"
else
  bad "هیچ پروسه‌ای روی پورت $PORT گوش نمی‌دهد"
  if [[ -d "$APP_DIR" ]] && [[ -f "$APP_DIR/server.js" ]]; then
    ( cd "$APP_DIR" && PORT="$PORT" HOST="::" nohup node server.js >>/var/log/digitalxsh.log 2>&1 & ) || true
    sleep 2
    has_listen "$PORT" && { ok "برنامه به‌صورت موقت اجرا شد"; FIXED+=("اجرای موقت node"); } \
                       || PROBLEMS+=("node اجرا نشد — بررسی کنید: node -v و journalctl -u $SERVICE_NAME")
  fi
fi

# ---------------------------------------------------------------- 3. پاسخ محلی
log "تست پاسخ محلی (بدون Cloudflare)"
LOCAL_CODE="$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://127.0.0.1:${PORT}/healthz" || echo 000)"
if [[ "$LOCAL_CODE" == "200" ]]; then
  ok "برنامه از داخل سرور پاسخ 200 می‌دهد"
else
  bad "پاسخ محلی: $LOCAL_CODE"
  PROBLEMS+=("برنامه روی 127.0.0.1:$PORT پاسخ درست نمی‌دهد")
fi

# ------------------------------------------------- 3b. سرویس ربات تلگرام
log "بررسی سرویس ربات «${SERVICE_NAME}-bot»"
BOT_SERVICE="${SERVICE_NAME}-bot"
BOT_DATA="${DATA_DIR}/bot"
BOT_PORT_NOW="3010"

if ! command -v python3 >/dev/null 2>&1; then
  warn "python3 نصب نیست → نصب می‌شود (ربات به آن نیاز دارد)"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 >/dev/null 2>&1 || true
fi

if [[ -f "${APP_DIR}/bot/run.py" ]]; then
  # مسیر داده قابل نوشتن (StateDirectory) — نسخه ۱.۳.۰ تنظیمات را در /etc می‌نوشت
  mkdir -p "$BOT_DATA" 2>/dev/null || true
  if id digitalxsh >/dev/null 2>&1; then
    chown -R digitalxsh:digitalxsh "$BOT_DATA" 2>/dev/null || true
    chmod 700 "$BOT_DATA" 2>/dev/null || true
  fi
  if [[ -f /etc/digitalxsh-bot/config.json && ! -f "${BOT_DATA}/config.json" ]]; then
    cp -a /etc/digitalxsh-bot/config.json "${BOT_DATA}/config.json" 2>/dev/null || true
    chown digitalxsh:digitalxsh "${BOT_DATA}/config.json" 2>/dev/null || true
    ok "تنظیمات ربات از /etc به ${BOT_DATA} منتقل شد"
    FIXED+=("مهاجرت تنظیمات ربات به مسیر قابل نوشتن")
  fi

  if ! systemctl list-unit-files 2>/dev/null | grep -q "^${BOT_SERVICE}\.service"; then
    warn "unit سرویس ربات نیست → ساخته می‌شود"
    cat > "/etc/systemd/system/${BOT_SERVICE}.service" <<BOTEOF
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
Environment=BOT_PORT=${BOT_PORT_NOW}
Environment=BOT_CONFIG=${BOT_DATA}/config.json
Environment=BOT_DB=${BOT_DATA}/bot.db
Environment=BOT_DATA_DIR=${BOT_DATA}
Environment=BOT_SERVICE=${BOT_SERVICE}
ExecStart=$(command -v python3) ${APP_DIR}/bot/run.py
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
    FIXED+=("ساخت unit سرویس ربات")
  fi

  systemctl is-active --quiet "$BOT_SERVICE" || systemctl restart "$BOT_SERVICE" >/dev/null 2>&1 || true
  sleep 1
  if systemctl is-active --quiet "$BOT_SERVICE"; then
    ok "سرویس ربات فعال است"
  else
    bad "سرویس ربات بالا نیامد"
    journalctl -u "$BOT_SERVICE" -n 15 --no-pager 2>/dev/null || true
    PROBLEMS+=("ربات بالا نیامد — journalctl -u ${BOT_SERVICE} -n 40")
  fi

  if ! curl -s -o /dev/null -m 8 https://api.telegram.org/ 2>/dev/null; then
    if curl -s -o /dev/null -m 8 https://api.telegram.org/bot0:0/getMe 2>/dev/null; then :; else
      PROBLEMS+=("سرور به api.telegram.org دسترسی ندارد (فایروال/فیلترینگ) — ربات هرگز جواب نمی‌دهد")
      bad "اتصال سرور به api.telegram.org برقرار نشد"
    fi
  else
    ok "دسترسی سرور به api.telegram.org برقرار است"
  fi

  BOT_PORT_NOW="$(systemctl show -p Environment --value "$BOT_SERVICE" 2>/dev/null | tr ' ' '\n' | sed -n 's/^BOT_PORT=//p' | head -1)"
  BOT_PORT_NOW="${BOT_PORT_NOW:-3010}"
  BOT_JSON="$(curl -s -m 5 "http://127.0.0.1:${BOT_PORT_NOW}/bot/health" 2>/dev/null || true)"
  if [[ -n "$BOT_JSON" ]]; then
    ok "پنل ربات روی 127.0.0.1:${BOT_PORT_NOW} پاسخ می‌دهد"
    if [[ "$BOT_JSON" == *'"config_writable": false'* ]]; then
      warn "مسیر تنظیمات ربات قابل نوشتن نیست → دسترسی اصلاح می‌شود"
      chown -R digitalxsh:digitalxsh "$BOT_DATA" 2>/dev/null || true
      chmod 700 "$BOT_DATA" 2>/dev/null || true
      systemctl restart "$BOT_SERVICE" >/dev/null 2>&1 || true
      FIXED+=("اصلاح دسترسی پوشه تنظیمات ربات")
    fi
    if [[ "$BOT_JSON" == *'"configured": true'* ]]; then
      ok "ربات ساخته شده است (توکن ذخیره شده)"
      if [[ "$BOT_JSON" == *'"ready": true'* ]]; then
        AGE="$(sed -n 's/.*"heartbeat_age":[ ]*\([0-9]*\).*/\1/p' <<<"$BOT_JSON")"
        ok "polling فعال است${AGE:+ (آخرین فعالیت ${AGE}s پیش)}"
      else
        bad "polling فعال نیست — ربات نصب است ولی جواب نمی‌دهد"
        FIXED+=("ری‌استارت ربات برای شروع polling")
        systemctl restart "$BOT_SERVICE" >/dev/null 2>&1 || true
        sleep 2
        BOT_JSON="$(curl -s -m 5 "http://127.0.0.1:${BOT_PORT_NOW}/bot/health" 2>/dev/null || true)"
        [[ "$BOT_JSON" == *'"ready": true'* ]] && ok "polling پس از ری‌استارت فعال شد" \
          || PROBLEMS+=("polling بالا نیامد — journalctl -u ${BOT_SERVICE} -n 40 را ببینید")
      fi
      ERR="$(sed -n 's/.*"last_error":[ ]*"\([^"]*\)".*/\1/p' <<<"$BOT_JSON")"
      [[ -n "$ERR" ]] && warn "آخرین خطای ربات: $ERR"
      # v1.4.0 — live rates + premium emoji + Stars gateway state
      TON_NOW="$(sed -n 's/.*"ton_toman": \([0-9]*\).*/\1/p' <<<"$BOT_JSON")"
      STARS_NOW="$(sed -n 's/.*"stars_toman": \([0-9]*\).*/\1/p' <<<"$BOT_JSON")"
      if [[ "${TON_NOW:-0}" != "0" && "${STARS_NOW:-0}" != "0" ]]; then
        ok "نرخ زنده در دسترس است (GRAM=${TON_NOW} · STAR=${STARS_NOW} تومان)"
      else
        warn "نرخ زنده هنوز دریافت نشده — در پنل /bot نرخ دستی بگذارید یا دسترسی سرور به APIهای بازار را بررسی کنید"
      fi
      [[ "$BOT_JSON" == *'"stars_pay_enabled": false'* ]] \
        && ok "درگاه استارز غیرفعال است" \
        || warn "درگاه استارز روشن است — اگر نمی‌خواهید، در پنل /bot خاموشش کنید"
      # v1.7.0 — AbanGateway (auto-verified card-to-card) state
      if [[ "$BOT_JSON" == *'"aban_enabled": true'* ]]; then
        [[ "$BOT_JSON" == *'"aban_key": true'* ]] \
          && ok "درگاه آبان روشن و کلید API ثبت شده است" \
          || warn "درگاه آبان روشن است ولی کلید API خالی است — پنل /bot → تنظیمات"
        [[ "$BOT_JSON" == *'"aban_secret": true'* ]] \
          || warn "کلید امضای وبهوک آبان خالی است — اعلان‌های بدون امضا پذیرفته نمی‌شوند"
      else
        ok "درگاه آبان خاموش است (کارت‌به‌کارت دستی)"
      fi
      FEAT_ON="$(sed -n 's/.*"features_enabled": \([0-9]*\).*/\1/p' <<<"$BOT_JSON")"
      [[ -n "$FEAT_ON" ]] && ok "امکانات اختصاصی فعال: ${FEAT_ON} از ۳۰"
    else
      warn "ربات هنوز ساخته نشده — آدرس /bot را باز کنید و توکن + آیدی مدیر را وارد کنید"
    fi
  else
    PROBLEMS+=("پنل ربات (/bot/health) پاسخ نمی‌دهد — پورت ${BOT_PORT_NOW}")
  fi
else
  warn "کد ربات در ${APP_DIR}/bot پیدا نشد — update.sh را اجرا کنید"
fi

# ---------------------------------------------------------------- 4. nginx
log "بررسی nginx (پروکسی ۸۰ و ۴۴۳ — مسیر واقعی Cloudflare)"
NGINX_OK="0"
SSL_DIR="/etc/nginx/ssl"
CERT_FILE="${SSL_DIR}/digitalxsh.crt"
KEY_FILE="${SSL_DIR}/digitalxsh.key"
LE_CERT="$(ls -1 /etc/letsencrypt/live/*/fullchain.pem 2>/dev/null | head -1 || true)"
USE_CERT=""; USE_KEY=""
if [[ -n "$LE_CERT" ]]; then
  USE_CERT="$LE_CERT"
  USE_KEY="${LE_CERT%/fullchain.pem}/privkey.pem"
  ok "گواهی Let's Encrypt موجود است → کلادفلر: Full (strict)"
elif [[ -f "$CERT_FILE" && -f "$KEY_FILE" ]]; then
  USE_CERT="$CERT_FILE"; USE_KEY="$KEY_FILE"
  ok "گواهی self-signed موجود است → کلادفلر: Full (نه strict)"
else
  warn "هیچ گواهی‌ای روی اوریجین نیست → ساخته می‌شود (کلادفلر: Full)"
fi

if command -v nginx >/dev/null 2>&1; then
  if systemctl is-active --quiet nginx; then
    ok "nginx فعال است"
  else
    bad "nginx خاموش است → استارت"
    systemctl enable --now nginx >/dev/null 2>&1 || true
    systemctl is-active --quiet nginx && { ok "nginx روشن شد"; FIXED+=("restart nginx"); }
  fi
  has_listen 80  && ok "پورت ۸۰ در حال شنود است" || { bad "پورت ۸۰ بسته است"; NGINX_OK="0"; }
  if has_listen 443; then
    ok "پورت ۴۴۳ در حال شنود است"
  else
    bad "پورت ۴۴۳ بسته است — کلادفلر در حالت Full/Full(strict) اینجا وصل می‌شود (علت اصلی 521)"
  fi
  nginx -t >/dev/null 2>&1 && ok "کانفیگ nginx سالم است" || { bad "کانفیگ nginx خطا دارد"; nginx -t || true; }

  if grep -rqs "proxy_pass.*127.0.0.1:${PORT}" /etc/nginx/sites-enabled/ /etc/nginx/conf.d/; then
    ok "پروکسی به 127.0.0.1:${PORT} تنظیم است"
    has_listen 443 && grep -rqsE "listen[^;]*443" /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ && NGINX_OK="1"
  else
    bad "پروکسی به پورت $PORT پیدا نشد"
  fi
else
  bad "nginx نصب نیست"
fi

# همیشه گواهی بساز تا بلوک ۴۴۳ بتواند کار کند
if [[ -z "$USE_CERT" ]]; then
  mkdir -p "$SSL_DIR"
  CN="${DOMAIN:-digitalxsh.local}"
  if openssl req -x509 -nodes -newkey rsa:2048 -days 3650 -subj "/CN=${CN}" \
       -addext "subjectAltName=DNS:${CN},DNS:www.${CN}" \
       -keyout "$KEY_FILE" -out "$CERT_FILE" >/dev/null 2>&1; then
    chmod 600 "$KEY_FILE"; chmod 644 "$CERT_FILE"
    USE_CERT="$CERT_FILE"; USE_KEY="$KEY_FILE"
    ok "گواهی موقت self-signed ساخته شد (کلادفلر: حالت Full)"
    FIXED+=("ساخت گواهی self-signed")
  else
    warn "ساخت گواهی ناموفق بود — openssl را بررسی کنید"
  fi
fi

write_vhost() {
  local site="/etc/nginx/sites-available/digitalxsh"
  local cn="${DOMAIN:-_}"
  # اگر سایت دیگری از قبل روی ۴۴۳ default_server گرفته باشد، نباید دوباره بگیریم
  local DS80=" default_server" DS443=" default_server" f
  for f in /etc/nginx/sites-enabled/*; do
    [[ -e "$f" ]] || continue
    case "$(basename "$f")" in digitalxsh*) continue ;; esac
    grep -qsE "listen[^;]*80[^;]*default_server" "$f" && DS80=""
    grep -qsE "listen[^;]*443[^;]*default_server" "$f" && DS443=""
  done
  cat > "$site" <<NGINXEOF
# DigitalXSh — generated by doctor.sh (Cloudflare friendly: 80 + 443)
server {
    listen 80${DS80};
    listen [::]:80${DS80};
    server_name ${cn} www.${cn} _;

    access_log /var/log/nginx/digitalxsh.access.log;
    error_log  /var/log/nginx/digitalxsh.error.log warn;
    client_max_body_size 2m;
    server_tokens off;

    location / {
        proxy_pass http://127.0.0.1:${PORT};
        proxy_http_version 1.1;
        proxy_set_header Host              \$host;
        proxy_set_header X-Real-IP         \$remote_addr;
        proxy_set_header X-Forwarded-For   \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$http_x_forwarded_proto;
        proxy_set_header CF-Connecting-IP  \$http_cf_connecting_ip;
        proxy_read_timeout 60s;
    }
}
NGINXEOF
  if [[ -n "${USE_CERT}" && -f "${USE_CERT}" ]]; then
    cat >> "$site" <<NGINXEOF

server {
    listen 443 ssl${DS443};
    listen [::]:443 ssl${DS443};
    server_name ${cn} www.${cn} _;

    ssl_certificate     ${USE_CERT};
    ssl_certificate_key ${USE_KEY};
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    access_log /var/log/nginx/digitalxsh.access.log;
    error_log  /var/log/nginx/digitalxsh.error.log warn;
    client_max_body_size 2m;
    server_tokens off;

    location / {
        proxy_pass http://127.0.0.1:${PORT};
        proxy_http_version 1.1;
        proxy_set_header Connection        "";
        proxy_set_header Host              \$host;
        proxy_set_header X-Real-IP         \$remote_addr;
        proxy_set_header X-Forwarded-For   \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header CF-Connecting-IP  \$http_cf_connecting_ip;
        proxy_read_timeout 60s;
    }
}
NGINXEOF
  fi
  ln -sfn "$site" /etc/nginx/sites-enabled/digitalxsh
  rm -f /etc/nginx/sites-enabled/default
}

if [[ "$NGINX_OK" != "1" || -z "$(grep -lsE 'listen[^;]*443' /etc/nginx/sites-enabled/digitalxsh 2>/dev/null || true)" ]]; then
  warn "کانفیگ nginx کامل نیست (۸۰/۴۴۳) — بازسازی"
  if ask "کانفیگ nginx برای ${DOMAIN:-_} روی پورت ${PORT} با ۸۰ و ۴۴۳ بازسازی شود؟"; then
    if ! command -v nginx >/dev/null 2>&1; then
      apt-get update -qq >/dev/null 2>&1 || true
      DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nginx >/dev/null 2>&1 || warn "نصب nginx ناموفق"
    fi
    write_vhost
    if nginx -t >/dev/null 2>&1; then
      systemctl reload nginx 2>/dev/null || systemctl restart nginx
      ok "کانفیگ nginx نوشته و اعمال شد (۸۰ + ۴۴۳)"; FIXED+=("بازسازی کانفیگ nginx با ۴۴۳")
      NGINX_OK="1"
    else
      bad "کانفیگ nginx خطا دارد"; nginx -t || true
      PROBLEMS+=("nginx -t خطا می‌دهد")
    fi
  fi
fi

# ---------------------------------------------------------------- 5. فایروال
log "بررسی فایروال"
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  UFW_RULES="$(ufw status | head -30)"
  miss=0
  grep -qE '^80(/tcp)? .*ALLOW' <<<"$UFW_RULES" || miss=1
  grep -qE '^443(/tcp)? .*ALLOW' <<<"$UFW_RULES" || miss=1
  if [[ "$miss" == "1" ]]; then
    warn "پورت‌های ۸۰/۴۴۳ در ufw باز نیستند → باز می‌کنم"
    ufw allow 80/tcp >/dev/null 2>&1 || true
    ufw allow 443/tcp >/dev/null 2>&1 || true
    ok "پورت‌ها باز شدند"; FIXED+=("ufw allow 80/443")
  else
    ok "پورت‌های ۸۰/۴۴۳ در ufw مجاز هستند"
  fi
else
  ok "ufw فعال نیست (یا نصب نیست)"
fi
for fw in firewalld iptables; do
  if command -v firewall-cmd >/dev/null 2>&1 && systemctl is-active --quiet firewalld; then
    firewall-cmd --permanent --add-service=http >/dev/null 2>&1 || true
    firewall-cmd --permanent --add-service=https >/dev/null 2>&1 || true
    firewall-cmd --reload >/dev/null 2>&1 || true
    ok "firewalld: سرویس‌های http/https مجاز شدند"
  fi
done

# ------------------------------------------------- 6. تست دقیقاً مثل Cloudflare
ORIGIN_80_OK="0"; ORIGIN_443_OK="0"
log "تست اوریجین روی ۸۰ و ۴۴۳ (همان مسیری که Cloudflare طی می‌کند)"

code80="$(curl -s -o /dev/null -m 6 -w '%{http_code}' -H "Host: ${DOMAIN:-127.0.0.1}" http://127.0.0.1/healthz || echo 000)"
if [[ "$code80" =~ ^(200|204)$ ]]; then ORIGIN_80_OK="1"; ok "http://127.0.0.1/ (Host: ${DOMAIN:-—}) → $code80"; else bad "پورت ۸۰ → $code80"; fi

if has_listen 443; then
  code443="$(curl -sk -o /dev/null -m 8 -w '%{http_code}' --resolve "${DOMAIN:-localhost}:443:127.0.0.1" "https://${DOMAIN:-localhost}/healthz" || echo 000)"
  if [[ "$code443" =~ ^(200|204)$ ]]; then
    ORIGIN_443_OK="1"; ok "https://${DOMAIN:-localhost}/ از اوریجین → $code443 (کلادفلر می‌تواند وصل شود)"
  else
    bad "https://...:443 → $code443  ← همین باعث 521 می‌شود"
    # اگر بلوک ۴۴۳ خراب است، بازسازی
    if ask "کانفیگ ۴۴۳ بازسازی شود؟"; then
      USE_CERT="${USE_CERT:-$CERT_FILE}"; USE_KEY="${USE_KEY:-$KEY_FILE}"
      write_vhost
      if nginx -t >/dev/null 2>&1; then
        systemctl reload nginx 2>/dev/null || systemctl restart nginx
        sleep 1
        code443="$(curl -sk -o /dev/null -m 8 -w '%{http_code}' --resolve "${DOMAIN:-localhost}:443:127.0.0.1" "https://${DOMAIN:-localhost}/healthz" || echo 000)"
        [[ "$code443" =~ ^(200|204)$ ]] && { ORIGIN_443_OK="1"; ok "۴۴۳ پس از بازسازی → $code443"; FIXED+=("تعمیر بلوک ۴۴۳"); } \
          || PROBLEMS+=("۴۴۳ هنوز پاسخ نمی‌دهد ($code443) — journalctl -u nginx و nginx -t را ببینید")
      else
        PROBLEMS+=("nginx -t بعد از بازسازی خطا داد")
      fi
    fi
  fi
else
  PROBLEMS+=("هیچ شنودکننده‌ای روی ۴۴۳ نیست — حالت SSL کلادفلر را روی Flexible بگذارید یا doctor را با --yes اجرا کنید")
fi

# اگر اوریجین سالم است ولی کلادفلر ۵۲۱ می‌دهد → مشکل سمت کلادفلر است
EDGE_CODE="000"
if [[ -n "$DOMAIN" ]]; then
  EDGE_CODE="$(curl -s -o /dev/null -m 10 -w '%{http_code}' "https://${DOMAIN}/healthz" || echo 000)"
  case "$EDGE_CODE" in
    200|204|301|302|307|308) ok "کلادفلر دامنه را سالم سرو می‌کند (HTTP $EDGE_CODE)" ;;
    521) bad "کلادفلر هنوز 521 می‌دهد (اوریجین ۸۰=$ORIGIN_80_OK / ۴۴۳=$ORIGIN_443_OK)" ;;
    522|523|524) warn "کلادفلر خطای $EDGE_CODE می‌دهد (اتصال/تایم‌اوت به اوریجین)" ;;
    000) warn "از سرور نتوانستم https://$DOMAIN را تست کنم (DNS یا فایروال خروجی)" ;;
    *) warn "پاسخ کلادفلر برای دامنه: HTTP $EDGE_CODE" ;;
  esac
fi

# ---------------------------------------------------------------- 7. IP و DNS
log "بررسی IP سرور و رکورد DNS"
SERVER_IP="$(timeout 6 curl -4 -fsS https://api.ipify.org 2>/dev/null || true)"
[[ -n "$SERVER_IP" ]] || SERVER_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{print $7; exit}')"
[[ -n "$SERVER_IP" ]] && ok "IP عمومی سرور: $SERVER_IP" || warn "IP عمومی تشخیص داده نشد"

DNS_MATCH="unknown"
if [[ -n "$DOMAIN" ]] && command -v dig >/dev/null 2>&1; then
  DNS_ALL="$(dig +short "$DOMAIN" @1.1.1.1 2>/dev/null | grep -E '^[0-9a-f.:]+$' | tr '\n' ' ')"
  A_REC="$(dig +short A "$DOMAIN" @1.1.1.1 2>/dev/null | tr '\n' ' ')"
  AAAA_REC="$(dig +short AAAA "$DOMAIN" @1.1.1.1 2>/dev/null | tr '\n' ' ')"
  printf '   A    : %s\n' "${A_REC:-—}"
  printf '   AAAA : %s\n' "${AAAA_REC:-—}"
  if [[ -n "$SERVER_IP" && "$A_REC" == *"$SERVER_IP"* ]]; then
    ok "رکورد A با IP سرور مطابق است"
  else
    warn "رکورد A با IP سرور مطابق نیست — در کلادفلر A را روی $SERVER_IP بگذارید (Proxied/نارنجی)"
    DNS_MATCH="mismatch"
  fi
  if [[ -n "$AAAA_REC" ]] && ! ip -6 addr 2>/dev/null | grep -q 'inet6 .*scope global'; then
    warn "رکورد AAAA وجود دارد ولی سرور IPv6 ندارد → 521 می‌دهد؛ AAAA را حذف کنید"
    PROBLEMS+=("AAAA بدون IPv6 روی سرور")
  fi
fi

# iptables / nftables: قوانین DROP که ۴۴۳ را می‌بندند
if iptables -S INPUT 2>/dev/null | grep -qE -- "-j (DROP|REJECT)"; then
  warn "قانون DROP/REJECT در iptables هست؛ مطمئن شوید ۸۰/۴۴۳ مجازند"
fi

# ------------------------------------------------- 7b. سلامت پنل ربات در وب
if [[ "$ORIGIN_80_OK" == "1" ]]; then
  BOT_WEB="$(curl -s -o /dev/null -m 6 -w '%{http_code}' -H "Host: ${DOMAIN:-127.0.0.1}" http://127.0.0.1/bot || echo 000)"
  [[ "$BOT_WEB" == "200" ]] && ok "/bot از طریق nginx سالم است" || PROBLEMS+=("/bot از طریق nginx پاسخ $BOT_WEB داد")
fi

# ---------------------------------------------------------------- 8. TLS / certbot
if [[ -d /etc/letsencrypt/live ]] && ls /etc/letsencrypt/live >/dev/null 2>&1; then
  ok "گواهی Let's Encrypt موجود است → در کلادفلر حالت Full (strict) مناسب است"
  HAS_CERT="1"
else
  HAS_CERT="0"
  warn "گواهی SSL محلی وجود ندارد → در کلادفلر حالت «Full» یا «Flexible» استفاده کنید"
fi

# ---------------------------------------------------------------- گزارش
printf '\n%sگزارش نهایی%s\n' "$C_B" "$C_RESET"
printf '─%.0s' {1..66}; printf '\n'
if [[ ${#FIXED[@]} -gt 0 ]]; then
  printf '%sتعمیر شد:%s\n' "$C_G" "$C_RESET"
  for f in "${FIXED[@]}"; do printf '  ✔ %s\n' "$f"; done
fi
if [[ ${#PROBLEMS[@]} -gt 0 ]]; then
  printf '%sنیاز به بررسی دستی:%s\n' "$C_R" "$C_RESET"
  for p in "${PROBLEMS[@]}"; do printf '  ✖ %s\n' "$p"; done
fi

# ---- حکم نهایی: مشکل سمت ماست یا سمت کلادفلر؟ ----
printf '\n%sحکم نهایی ۵۲۱%s\n' "$C_B" "$C_RESET"
printf '─%.0s' {1..66}; printf '\n'
if [[ "${ORIGIN_443_OK:-0}" == "1" && "${ORIGIN_80_OK:-0}" == "1" ]]; then
  ok "اوریجین روی ۸۰ و ۴۴۳ کاملاً سالم است → ۵۲۱ دیگر نباید رخ دهد"
  if [[ "${EDGE_CODE}" == "521" ]]; then
    printf '%sحالا فقط این دو کار در کلادفلر بمانده:%s\n' "$C_Y" "$C_RESET"
    printf '  ۱) SSL/TLS → Overview → حالت را روی %s بگذارید\n' \
      "$( [[ "${USE_CERT}" == /etc/letsencrypt/* ]] && echo 'Full (strict)' || echo 'Full' )"
    printf '  ۲) DNS → رکورد A = %s و ابر نارنجی (Proxied)\n' "${SERVER_IP:-IP سرور}"
    printf '  سپس: Caching → Purge Everything و ۳۰ ثانیه صبر کنید.\n'
  fi
else
  printf '%sاوریجین هنوز کامل نیست:%s\n' "$C_R" "$C_RESET"
  printf '  ۸۰=%s  ۴۴۳=%s\n' "${ORIGIN_80_OK:-0}" "${ORIGIN_443_OK:-0}"
  printf '  اگر ۴۴۳ درست نشد، موقتاً در کلادفلر حالت SSL را روی «Flexible» بگذارید تا سایت بالا بیاید،\n'
  printf '  بعد با certbot گواهی بگیرید و به Full (strict) برگردید:\n'
  printf '     certbot --nginx -d %s --agree-tos -m you@example.com --redirect\n' "${DOMAIN:-<domain>}"
fi
printf '\n%sچک‌لیست کلادفلر (فقط اگر بالاتر سبز نشد):%s\n' "$C_B" "$C_RESET"
cat <<TIP
  ۱) DNS → رکورد A دامنه = ${SERVER_IP:-<IP سرور>} و ابر «Proxied» (نارنجی).
  ۲) SSL/TLS → Overview: $( [[ "${USE_CERT}" == /etc/letsencrypt/* ]] && echo "Full (strict)" || echo "Full" )
  ۳) SSL/TLS → Edge Certificates → Always Use HTTPS: روشن.
  ۴) اتصال کلادفلر به اوریجین فقط روی 80/443/8080/8443/8880 مجاز است — دامنه را با :${PORT} باز نکنید.
  ۵) اگر Provider فایروال بیرونی دارد، ۸۰ و ۴۴۳ را باز کنید.

  تست نهایی از داخل سرور:
     curl -skI --resolve ${DOMAIN:-localhost}:443:127.0.0.1 https://${DOMAIN:-localhost}/healthz | head -3
  و از اینترنت: curl -sI https://${DOMAIN:-your-domain} | head -3
TIP
printf '%s\n' "─────────────────────────────────────────────────────────────────"
printf 'وضعیت نهایی سرویس: %s\n' "$(systemctl is-active "$SERVICE_NAME" 2>/dev/null || echo unknown)"
printf 'لاگ زنده: journalctl -u %s -f\n' "$SERVICE_NAME"
