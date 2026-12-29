#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh | دیجیتال ایکسش  —  one-line installer for Debian / Ubuntu VPS
# =============================================================================
#  نصب کامل با یک دستور:
#    bash <(curl -fsSL https://raw.githubusercontent.com/amirnamdar1389/v2portal/main/install.sh)
#
#  گزینه‌ها / Options:
#    --domain example.com      دامنه (پیشنهادی) — برای nginx و SSL
#    --port 3000               پورت داخلی برنامه (پیش‌فرض 3000)
#    --dir /opt/digitalxsh     مسیر نصب
#    --no-nginx                بدون nginx؛ Node مستقیم روی پورت مشخص‌شده
#    --ssl-email you@mail.com  دریافت خودکار گواهی Let's Encrypt (نیازمند دامنه)
#    --repo owner/name         مخزن گیت‌هاب (پیش‌فرض amirnamdar1389/v2portal)
#    --branch main             برنچ مورد استفاده
#    --yes                     بدون پرسش، پیش‌فرض‌ها را بپذیر
#    --help                    همین راهنما
#
#  چه چیزهایی نصب می‌شود:
#    • Node.js >= 18 (اگر نبود، نصب می‌شود)
#    • سرویس systemd با ری‌استارت خودکار (رفع خطای Cloudflare 521)
#    • nginx به‌عنوان reverse proxy روی 80/443 با هدرهای واقعی Cloudflare
#    • تنظیم فایروال (ufw/firewalld) و تست سلامت سرویس
# =============================================================================
set -Eeuo pipefail

# ----------------------------- پیش‌فرض‌ها -------------------------------------
REPO="amirnamdar1389/v2portal"
BRANCH="main"
APP_DIR="/opt/digitalxsh"
DATA_DIR="/var/lib/digitalxsh"
APP_PORT="3000"
DOMAIN=""
SSL_EMAIL=""
USE_NGINX="yes"
ASSUME_YES="no"
SERVICE_NAME="digitalxsh"
APP_USER="digitalxsh"
NODE_MIN="18"

C_RESET=$'\033[0m'; C_DIM=$'\033[2m'; C_B=$'\033[1m'
C_G=$'\033[38;5;42m'; C_C=$'\033[38;5;45m'; C_Y=$'\033[38;5;220m'; C_R=$'\033[38;5;203m'

log()   { printf '%s▸%s %s\n' "$C_C" "$C_RESET" "$*"; }
ok()    { printf '%s✔%s %s\n' "$C_G" "$C_RESET" "$*"; }
warn()  { printf '%s!%s %s\n' "$C_Y" "$C_RESET" "$*"; }
die()   { printf '%s✖%s %s\n' "$C_R" "$C_RESET" "$*" >&2; exit 1; }
step()  { printf '\n%s┌─ %s%s\n' "$C_B" "$*" "$C_RESET"; }

usage() { sed -n '4,26p' "$0" 2>/dev/null | sed 's/^#//' || true; exit 0; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain)     DOMAIN="${2:-}"; shift 2 ;;
    --port)       APP_PORT="${2:-}"; shift 2 ;;
    --dir)        APP_DIR="${2:-}"; shift 2 ;;
    --repo)       REPO="${2:-}"; shift 2 ;;
    --branch)     BRANCH="${2:-}"; shift 2 ;;
    --ssl-email)  SSL_EMAIL="${2:-}"; shift 2 ;;
    --no-nginx)   USE_NGINX="no"; shift ;;
    --yes|-y)     ASSUME_YES="yes"; shift ;;
    --help|-h)    usage ;;
    *) die "گزینه ناشناخته / unknown option: $1  (از --help استفاده کنید)" ;;
  esac
done

[[ "$APP_PORT" =~ ^[0-9]+$ ]] || die "پورت نامعتبر: $APP_PORT"
[[ "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "مخزن نامعتبر: $REPO"

# ----------------------------- root ------------------------------------------
if [[ "${EUID}" -ne 0 ]]; then
  if command -v sudo >/dev/null 2>&1; then
    warn "دسترسی root لازم است — اجرای مجدد با sudo…"
    exec sudo -E bash "$0" "$@"
  fi
  die "این اسکریپت باید با root اجرا شود: sudo bash install.sh"
fi

export DEBIAN_FRONTEND=noninteractive

printf '\n%s╔══════════════════════════════════════════════════════════╗%s\n' "$C_B" "$C_RESET"
printf '%s║%s  %sDigitalXSh%s | %sدیجیتال ایکسش%s — نصب‌کننده یک‌خطی      %s║%s\n' "$C_B" "$C_RESET" "$C_C" "$C_RESET" "$C_G" "$C_RESET" "$C_B" "$C_RESET"
printf '%s╚══════════════════════════════════════════════════════════╝%s\n' "$C_B" "$C_RESET"
printf '%s  repo: %s%s@%s   port: %s   nginx: %s   domain: %s%s\n' \
  "$C_DIM" "$REPO" "$BRANCH" "$C_RESET$C_DIM" "$APP_PORT" "$USE_NGINX" "${DOMAIN:-_}" "$C_RESET"

command -v apt-get >/dev/null 2>&1 || die "این اسکریپت برای Debian/Ubuntu نوشته شده است (apt-get پیدا نشد)."

# ----------------------------- 1. پکیج‌های پایه -------------------------------
step "1/8 — پیش‌نیازهای سیستم"
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates curl tar gzip >/dev/null
ok "curl / tar / ca-certificates"

# ربات تلگرام با پایتون اجرا می‌شود → نصب اجباری python3
if ! command -v python3 >/dev/null 2>&1; then
  warn "python3 نصب نیست — نصب می‌شود (ربات به آن نیاز دارد)"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 >/dev/null 2>&1 || true
fi
if command -v python3 >/dev/null 2>&1; then
  ok "Python $(python3 -c 'import sys;print(".".join(map(str,sys.version_info[:3])))')"
  PYTHON_BIN="$(command -v python3)"
else
  PYTHON_BIN=""
  warn "python3 نصب نشد — ربات تلگرام غیرفعال می‌ماند (بعداً: apt install python3)"
fi

# ----------------------------- 2. Node.js ------------------------------------
step "2/8 — Node.js"
need_node="yes"
if command -v node >/dev/null 2>&1; then
  cur_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  if [[ "$cur_major" -ge "$NODE_MIN" ]]; then
    ok "Node.js $(node -v) از قبل نصب است"
    need_node="no"
  else
    warn "نسخه Node.js قدیمی است ($(node -v)) — نسخه 20 نصب می‌شود"
  fi
fi

if [[ "$need_node" == "yes" ]]; then
  # 1) تلاش برای NodeSource (نسخه 20 LTS)
  if curl -fsSL --max-time 25 https://deb.nodesource.com/setup_20.x -o /tmp/nodesource_setup.sh 2>/dev/null; then
    if bash /tmp/nodesource_setup.sh >/dev/null 2>&1 && apt-get install -y -qq nodejs >/dev/null 2>&1; then
      ok "Node.js $(node -v) از NodeSource"
    else
      warn "NodeSource ناموفق بود — تلاش با مخزن خود دبیان"
    fi
  fi
  # 2) در غیر این صورت از مخزن توزیع
  if ! command -v node >/dev/null 2>&1 || [[ "$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)" -lt "$NODE_MIN" ]]; then
    apt-get install -y -qq nodejs >/dev/null 2>&1 || die "نصب Node.js ناموفق بود. دستی نصب کنید: apt install nodejs"
  fi
  ok "Node.js $(node -v)"
fi
command -v node >/dev/null 2>&1 || die "Node.js در PATH پیدا نشد"

# ----------------------------- 3. کاربر سرویس --------------------------------
step "3/8 — کاربر و مسیرها"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER" 2>/dev/null || \
    useradd -r -d "$APP_DIR" -s /sbin/nologin "$APP_USER"
  ok "کاربر سیستمی $APP_USER ساخته شد"
else
  ok "کاربر $APP_USER موجود است"
fi
mkdir -p "$APP_DIR" "$DATA_DIR" /var/log/"$SERVICE_NAME"
ok "مسیر برنامه: $APP_DIR   ·   داده‌ها: $DATA_DIR"

# ----------------------------- 4. دریافت کد ----------------------------------
step "4/8 — دریافت کد از GitHub"
TMP_DIR="$(mktemp -d /tmp/dxs-install.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

fetch_ok="no"
for url in \
  "https://codeload.github.com/${REPO}/tar.gz/refs/heads/${BRANCH}" \
  "https://codeload.github.com/${REPO}/tar.gz/${BRANCH}" \
  "https://github.com/${REPO}/archive/refs/heads/${BRANCH}.tar.gz"
do
  log "دانلود: $url"
  if curl -fsSL --retry 3 --retry-delay 2 --max-time 90 "$url" -o "$TMP_DIR/app.tar.gz"; then
    fetch_ok="yes"; break
  fi
done
[[ "$fetch_ok" == "yes" ]] || die "دانلود کد ناموفق بود. اتصال اینترنت سرور یا نام مخزن/برنچ را بررسی کنید."

mkdir -p "$TMP_DIR/src"
tar -xzf "$TMP_DIR/app.tar.gz" -C "$TMP_DIR/src" --strip-components=1
[[ -f "$TMP_DIR/src/server.js" ]] || die "فایل server.js در بسته پیدا نشد — محتوای مخزن را بررسی کنید."
ok "بسته دریافت شد ($(du -sh "$TMP_DIR/src" | cut -f1))"

# کپی فایل‌ها (بدون حذف داده‌های قبلی)
if [[ -L "$APP_DIR/data" ]] || [[ -d "$APP_DIR/data" ]]; then
  rm -rf "$APP_DIR/data" 2>/dev/null || true
fi
rm -rf "$APP_DIR/public" "$APP_DIR/deploy" 2>/dev/null || true
cp -a "$TMP_DIR/src/." "$APP_DIR/"
rm -rf "$APP_DIR/data"
ln -sfn "$DATA_DIR" "$APP_DIR/data"
chown -R "$APP_USER":"$APP_USER" "$APP_DIR" "$DATA_DIR" /var/log/"$SERVICE_NAME"
chmod -R u+rwX,go-w "$DATA_DIR"
ok "کد در $APP_DIR مستقر شد (داده‌های قبلی حفظ شدند)"

# ----------------------------- 5. سرویس systemd -------------------------------
step "5/8 — سرویس systemd"
UNIT="/etc/systemd/system/${SERVICE_NAME}.service"
NODE_BIN="$(command -v node)"
{
  cat <<EOF
[Unit]
Description=DigitalXSh — Telegram Premium / Stars / Gram storefront
Documentation=https://github.com/${REPO}
After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
Type=simple
User=${APP_USER}
Group=${APP_USER}
WorkingDirectory=${APP_DIR}
Environment=NODE_ENV=production
Environment=PORT=${APP_PORT}
Environment=HOST=::
Environment=TRUST_PROXY=true
Environment=TZ=UTC
EnvironmentFile=-/etc/digitalxsh.env
ExecStart=${NODE_BIN} ${APP_DIR}/server.js
# --- پایداری: هرگز خاموش نماند (جلوگیری از خطای 521 کلادفلر) ---
Restart=always
RestartSec=2
SuccessExitStatus=143
TimeoutStopSec=15
KillSignal=SIGTERM

# --- امنیت ---
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectHome=yes
ReadWritePaths=${DATA_DIR}
LimitNOFILE=65535
EOF
  if [[ "$APP_PORT" -lt 1024 ]]; then
    cat <<EOF
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
EOF
  fi
  cat <<EOF

# --- لاگ‌ها در journald ---
StandardOutput=journal
StandardError=journal
SyslogIdentifier=${SERVICE_NAME}

[Install]
WantedBy=multi-user.target
EOF
} > "$UNIT"

# --- توکن پنل مدیریت لیدها (/admin) ---
if [[ ! -f /etc/digitalxsh.env ]]; then
  ADMIN_TOKEN="$(head -c 32 /dev/urandom | sha256sum | cut -c1-32)"
  cat > /etc/digitalxsh.env <<ENVEOF
# DigitalXSh runtime secrets — generated by install.sh
ADMIN_TOKEN=${ADMIN_TOKEN}
ENVEOF
  chmod 600 /etc/digitalxsh.env
  ok "توکن پنل مدیریت ساخته شد (/etc/digitalxsh.env)"
else
  ADMIN_TOKEN="$(sed -n 's/^ADMIN_TOKEN=//p' /etc/digitalxsh.env | head -1)"
  ok "توکن پنل مدیریت موجود است"
fi

# --- بکاپ خودکار روزانه (leads + تنظیمات شخصی) ---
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
ok "بکاپ روزانه ۰۳:۳۰ در /var/backups/digitalxsh"

systemctl daemon-reload
systemctl enable --now ${SERVICE_NAME}-backup.timer >/dev/null 2>&1 || true
systemctl enable "$SERVICE_NAME" >/dev/null 2>&1 || true

# --- ربات تلگرام (پایتون) + پنل راه‌اندازی /bot ---
if command -v python3 >/dev/null 2>&1; then
  install -d -m 750 -o digitalxsh -g digitalxsh "${DATA_DIR}" || true
  # تنظیمات ربات داخل StateDirectory ذخیره می‌شود تا سرویسِ hardened هم بتواند بنویسد
  install -d -m 700 -o digitalxsh -g digitalxsh "${DATA_DIR}/bot" || true

  if [[ -f "${APP_DIR}/bot/run.py" ]]; then
    cat > /etc/systemd/system/${SERVICE_NAME}-bot.service <<BOTEOF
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
Environment=BOT_PORT=3010
Environment=BOT_CONFIG=${DATA_DIR}/bot/config.json
Environment=BOT_DB=${DATA_DIR}/bot/bot.db
Environment=BOT_DATA_DIR=${DATA_DIR}/bot
Environment=BOT_SERVICE=${SERVICE_NAME}-bot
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
    "${PYTHON_BIN:-python3}" -m py_compile "${APP_DIR}/bot/run.py" 2>/dev/null || warn "کامپایل پایتون ربات هشدار داد"
    systemctl daemon-reload
    systemctl enable "${SERVICE_NAME}-bot" >/dev/null 2>&1 || true
    systemctl restart "${SERVICE_NAME}-bot" >/dev/null 2>&1 || true
    sleep 1
    if systemctl is-active --quiet "${SERVICE_NAME}-bot"; then
      ok "سرویس ربات فعال شد (پورت 3010) — پنل: /bot"
    else
      warn "سرویس ربات بالا نیامد — journalctl -u ${SERVICE_NAME}-bot -n 30"
    fi
  fi
fi
systemctl restart "$SERVICE_NAME"
sleep 1.5
if systemctl is-active --quiet "$SERVICE_NAME"; then
  ok "سرویس $SERVICE_NAME فعال است"
else
  warn "سرویس بالا نیامد — ۳۰ خط آخر لاگ:"
  journalctl -u "$SERVICE_NAME" -n 30 --no-pager || true
  die "راه‌اندازی سرویس ناموفق بود"
fi

# ----------------------------- 6. nginx --------------------------------------
step "6/8 — وب‌سرور / reverse proxy"
SERVER_NAME="${DOMAIN:-_}"
PUBLIC_URL=""

if [[ "$USE_NGINX" == "yes" ]]; then
  if ! command -v nginx >/dev/null 2>&1; then
    apt-get install -y -qq nginx >/dev/null 2>&1 || warn "نصب nginx ناموفق بود"
  fi
  if command -v nginx >/dev/null 2>&1; then
    NGINX_SITE="/etc/nginx/sites-available/${SERVICE_NAME}.conf"
    {
      cat <<EOF
# DigitalXSh — generated by install.sh
# Cloudflare-friendly reverse proxy (real client IP + keep-alive upstream)

upstream ${SERVICE_NAME}_app {
    server 127.0.0.1:${APP_PORT} max_fails=0;
    keepalive 32;
}

server {
    listen 80;
    listen [::]:80;
    server_name ${SERVER_NAME};

    access_log /var/log/nginx/${SERVICE_NAME}.access.log;
    error_log  /var/log/nginx/${SERVICE_NAME}.error.log warn;

    client_max_body_size 2m;
    server_tokens off;

EOF
      # Cloudflare real IP ranges
      for cidr in 173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 \
                  141.101.64.0/18 108.162.192.0/18 190.93.240.0/20 188.114.96.0/20 \
                  197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 \
                  104.24.0.0/14 172.64.0.0/13 131.0.72.0/22; do
        printf '    set_real_ip_from %s;\n' "$cidr"
      done
      for cidr in 2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32 \
                  2405:8100::/32 2a06:98c0::/29 2c0f:f248::/32; do
        printf '    set_real_ip_from %s;\n' "$cidr"
      done
      cat <<EOF
    real_ip_header CF-Connecting-IP;

    # --- compression ---
    gzip on;
    gzip_comp_level 6;
    gzip_min_length 512;
    gzip_vary on;
    gzip_proxied any;
    gzip_types text/plain text/css text/javascript application/javascript application/json application/manifest+json application/xml image/svg+xml;

    # --- security headers (app also sets these) ---
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_set_header CF-Connecting-IP \$http_cf_connecting_ip;
    proxy_connect_timeout 10s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;

    # health endpoint for Cloudflare / uptime monitors
    location = /healthz {
        proxy_pass http://${SERVICE_NAME}_app;
        access_log off;
    }

    # long cache for static assets
    location ~* \.(?:woff2?|ttf|otf|png|jpe?g|webp|avif|gif|svg|ico|css|js|map)\$ {
        proxy_pass http://${SERVICE_NAME}_app;
        expires 30d;
        add_header Cache-Control "public, max-age=2592000";
        access_log off;
    }

    location / {
        proxy_pass http://${SERVICE_NAME}_app;
    }
}
EOF
    } > "$NGINX_SITE"

    # ── Cloudflare Full(strict)/Full به پورت ۴۴۳ اوریجین وصل می‌شود.
    #    اگر اوریجین فقط ۸۰ گوش بدهد، کلادفلر «Error 521» می‌دهد.
    SSL_DIR="/etc/nginx/ssl"
    CERT_FILE="${SSL_DIR}/${SERVICE_NAME}.crt"
    KEY_FILE="${SSL_DIR}/${SERVICE_NAME}.key"
    HS=""
    if [[ -n "$DOMAIN" ]]; then HS="$DOMAIN"; else HS="_"; fi
    if [[ ! -f "$CERT_FILE" ]]; then
      mkdir -p "$SSL_DIR"
      # گواهی موقت self-signed؛ بعداً certbot جایگزینش می‌کند (کلادفلر: حالت Full)
      openssl req -x509 -nodes -newkey rsa:2048 -days 3650 \
        -subj "/CN=${DOMAIN:-digitalxsh.local}" \
        -addext "subjectAltName=DNS:${DOMAIN:-digitalxsh.local},DNS:www.${DOMAIN:-digitalxsh.local}" \
        -keyout "$KEY_FILE" -out "$CERT_FILE" >/dev/null 2>&1 || warn "ساخت گواهی موقت ناموفق بود"
      chmod 600 "$KEY_FILE"; chmod 644 "$CERT_FILE"
    fi
    if [[ -f "$CERT_FILE" ]]; then
      sed -i "s|^[[:space:]]*server_name ${SERVER_NAME};|server_name ${SERVER_NAME};\n    listen 443 ssl;\n    listen [::]:443 ssl;\n    ssl_certificate ${CERT_FILE};\n    ssl_certificate_key ${KEY_FILE};\n    ssl_protocols TLSv1.2 TLSv1.3;\n    ssl_session_cache shared:SSL:10m;\n    ssl_session_timeout 10m;|" "$NGINX_SITE"
      if ! grep -q "listen 443 ssl" "$NGINX_SITE"; then
        # fallback: append a dedicated https server block
        cat >> "$NGINX_SITE" <<HTTPSBLOCK

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name ${HS};
    ssl_certificate ${CERT_FILE};
    ssl_certificate_key ${KEY_FILE};
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:SSL:10m;
    location / {
        proxy_pass http://${SERVICE_NAME}_app;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header CF-Connecting-IP \$http_cf_connecting_ip;
    }
}
HTTPSBLOCK
      fi
      ok "اوریجین روی ۴۴۳ آماده شد (کلادفلر: Full/Full strict)"
    fi

    ln -sfn "$NGINX_SITE" /etc/nginx/sites-enabled/"${SERVICE_NAME}.conf"
    # اگر فقط صفحه پیش‌فرض nginx فعال است، آن را غیرفعال کن تا سایت ما پاسخ دهد
    if [[ -f /etc/nginx/sites-enabled/default ]] && grep -q 'var/www/html' /etc/nginx/sites-enabled/default 2>/dev/null; then
      rm -f /etc/nginx/sites-enabled/default && ok "صفحه پیش‌فرض nginx غیرفعال شد"
    fi

    if nginx -t >/dev/null 2>&1; then
      if systemctl is-active --quiet nginx; then systemctl reload nginx; else systemctl enable --now nginx; fi
      ok "nginx پیکربندی شد → http://127.0.0.1:80 → :${APP_PORT}"
      PUBLIC_URL="http://${DOMAIN:-<server-ip>}"
    else
      warn "پیکربندی nginx ایراد دارد:"
      nginx -t || true
      die "اصلاح پیکربندی nginx لازم است"
    fi
  else
    warn "nginx نصب نشد — سایت فقط روی پورت ${APP_PORT} در دسترس است"
    PUBLIC_URL="http://${DOMAIN:-<server-ip>}:${APP_PORT}"
  fi
else
  PUBLIC_URL="http://${DOMAIN:-<server-ip>}:${APP_PORT}"
  ok "حالت بدون nginx — Node مستقیم روی پورت ${APP_PORT} (IPv4 + IPv6)"
fi

# ----------------------------- 7. فایروال ------------------------------------
step "7/8 — فایروال"
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -qi active; then
  ufw allow 80/tcp >/dev/null 2>&1 || true
  ufw allow 443/tcp >/dev/null 2>&1 || true
  if [[ "$USE_NGINX" == "no" && "$APP_PORT" != "80" && "$APP_PORT" != "443" ]]; then
    ufw allow "${APP_PORT}"/tcp >/dev/null 2>&1 || true
  fi
  ok "ufw: پورت‌های 80/443 باز شدند"
elif command -v firewall-cmd >/dev/null 2>&1 && firewall-cmd --state >/dev/null 2>&1; then
  firewall-cmd --permanent --add-service=http >/dev/null 2>&1 || true
  firewall-cmd --permanent --add-service=https >/dev/null 2>&1 || true
  firewall-cmd --reload >/dev/null 2>&1 || true
  ok "firewalld: سرویس‌های http/https باز شدند"
else
  ok "فایروال فعالی پیدا نشد (اگر provider شما فایروال دارد، 80 و 443 را باز کنید)"
fi
# باز بودن ۴۴۳ برای کلادفلر حیاتی است
if command -v iptables >/dev/null 2>&1 && iptables -S INPUT 2>/dev/null | grep -qE -- "-j (DROP|REJECT)"; then
  warn "زدن قانون DROP در iptables دیده شد — اگر ۵۲۱ گرفتید: bash ${APP_DIR}/doctor.sh --yes"
fi

# ----------------------------- 8. تست سلامت + SSL ----------------------------
step "8/8 — تست سلامت"
health_ok="no"
for i in $(seq 1 20); do
  if curl -fsS --max-time 3 "http://127.0.0.1:${APP_PORT}/healthz" >/dev/null 2>&1; then
    health_ok="yes"; break
  fi
  sleep 0.5
done
[[ "$health_ok" == "yes" ]] && ok "پاسخ سالم از برنامه (127.0.0.1:${APP_PORT}/healthz)" || warn "پاسخ سلامت دریافت نشد"

if [[ "$USE_NGINX" == "yes" ]]; then
  if curl -fsS --max-time 3 -H "Host: ${SERVER_NAME}" "http://127.0.0.1/" >/dev/null 2>&1; then
    ok "پاسخ سالم از nginx روی پورت 80"
  else
    warn "nginx روی پورت 80 پاسخ نداد — 'nginx -t' و 'ss -ltnp | grep :80' را بررسی کنید"
  fi
fi

# SSL (اختیاری)
if [[ -n "$SSL_EMAIL" && -n "$DOMAIN" ]]; then
  step "SSL — دریافت گواهی Let's Encrypt"
  if apt-get install -y -qq certbot python3-certbot-nginx >/dev/null 2>&1; then
    if certbot --nginx -d "$DOMAIN" -d "www.$DOMAIN" --non-interactive --agree-tos \
         -m "$SSL_EMAIL" --redirect --keep-until-expiring >/dev/null 2>&1; then
      ok "گواهی SSL نصب شد → https://$DOMAIN  (کلادفلر: Full strict)"
      PUBLIC_URL="https://$DOMAIN"
    else
      warn "certbot موفق نبود — DNS دامنه باید به IP سرور اشاره کند. بعداً: certbot --nginx -d $DOMAIN"
    fi
  else
    warn "certbot نصب نشد؛ SSL را دستی تنظیم کنید یا از حالت Flexible کلادفلر استفاده کنید"
  fi
fi

# ----------------------------- خلاصه ----------------------------------------
IP_HINT="$(curl -fsS --max-time 4 https://api.ipify.org 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}')"
if [[ "$USE_NGINX" == "yes" ]]; then
  SERVER_URL="http://${IP_HINT:-SERVER_IP}"
else
  SERVER_URL="http://${IP_HINT:-SERVER_IP}:${APP_PORT}"
fi
UPDATE_CMD="bash <(curl -fsSL https://raw.githubusercontent.com/${REPO}/${BRANCH}/update.sh)"
printf '\n%s╔══════════════════════════════════════════════════════════╗%s\n' "$C_G" "$C_RESET"
printf '%s║%s  %s✅ نصب با موفقیت انجام شد — DigitalXSh آماده است%s        %s║%s\n' "$C_G" "$C_RESET" "$C_B" "$C_RESET" "$C_G" "$C_RESET"
printf '%s╚══════════════════════════════════════════════════════════╝%s\n' "$C_G" "$C_RESET"
cat <<EOF

  ${C_B}آدرس سایت${C_RESET}       : ${PUBLIC_URL}
  ${C_B}آدرس سرور${C_RESET}      : ${SERVER_URL}
  ${C_B}پورت داخلی${C_RESET}     : ${APP_PORT}  (IPv4 + IPv6 — بدون خطای 521)
  ${C_B}مسیر نصب${C_RESET}       : ${APP_DIR}
  ${C_B}داده‌ها (لیدها)${C_RESET} : ${DATA_DIR}/leads.jsonl
  ${C_B}پنل مدیریت${C_RESET}     : ${PUBLIC_URL}/admin?token=${ADMIN_TOKEN:-<token>}
  ${C_B}🤖 پنل ربات${C_RESET}     : ${PUBLIC_URL}/bot   (اولین ورود = توکن ربات + آیدی مدیر)
  ${C_B}بکاپ خودکار${C_RESET}   : /var/backups/digitalxsh  (روزانه ۰۳:۳۰، ۷ نسخه)
  ${C_B}صفحات سرویس${C_RESET}   : ${PUBLIC_URL}/fa/premium · /en/stars · /ar/gifts …

  ${C_B}دستورهای مدیریت${C_RESET}
    وضعیت    : systemctl status ${SERVICE_NAME}
    لاگ زنده : journalctl -u ${SERVICE_NAME} -f
    ری‌استارت: systemctl restart ${SERVICE_NAME}
    بکاپ فوری: bash ${APP_DIR}/backup.sh
    وضعیت ربات: systemctl status ${SERVICE_NAME}-bot
    لاگ ربات: journalctl -u ${SERVICE_NAME}-bot -f
    توکن ادمین: sed -n 's/^ADMIN_TOKEN=//p' /etc/digitalxsh.env
    اگر خطای Cloudflare 521 دیدید: bash ${APP_DIR}/doctor.sh --domain <دامنه> --yes
    آپدیت    : ${UPDATE_CMD}

  ${C_B}کلادفلر (بدون 521)${C_RESET}
    1) رکورد A دامنه → IP سرور، Proxy = Proxied (نارنجی)
    2) SSL/TLS → Overview:
         • اگر SSL نصب نکردید: حالت Flexible
         • اگر certbot اجرا شد: حالت Full (strict)
    3) پورت‌های 80 و 443 در فایروال سرور/provider باز باشند
    4) سلامت را چک کنید: curl -I http://${DOMAIN:-YOUR_DOMAIN}/healthz
    5) در حالت بدون nginx، کلادفلر فقط پورت‌های 80/8080/8443 و چند پورت دیگر را
       پروکسی می‌کند؛ برای همین حالت پورت 80 یا 8080 بهترین گزینه است

  ${C_B}شخصی‌سازی${C_RESET}
    قیمت‌ها و آیدی ربات : ${APP_DIR}/public/assets/js/config.js
    متن‌ها (۳ زبان)      : ${APP_DIR}/public/assets/js/i18n.js
    بعد از ویرایش       : systemctl restart ${SERVICE_NAME}

  ${C_B}آیدی ربات${C_RESET}        : https://t.me/digitalxshagent
EOF
printf '\n%s  دستور آپدیت:%s\n    %s\n\n' "$C_DIM" "$C_RESET" "$UPDATE_CMD"
