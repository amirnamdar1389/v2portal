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
if systemctl list-unit-files 2>/dev/null | grep -q "^${SERVICE_NAME}-bot\.service"; then
  if systemctl is-active --quiet "${SERVICE_NAME}-bot"; then
    ok "سرویس ربات فعال است"
  else
    bad "سرویس ربات خاموش است → استارت"
    systemctl restart "${SERVICE_NAME}-bot" >/dev/null 2>&1 || true
    sleep 1
    systemctl is-active --quiet "${SERVICE_NAME}-bot" \
      && { ok "ربات بالا آمد"; FIXED+=("restart سرویس ربات"); } \
      || PROBLEMS+=("ربات بالا نیامد — journalctl -u ${SERVICE_NAME}-bot -n 30")
  fi
  BOTPORT="$(systemctl show -p Environment --value "${SERVICE_NAME}-bot" 2>/dev/null | tr ' ' '\n' | sed -n 's/^BOT_PORT=//p' | head -1)"
  BOTPORT="${BOTPORT:-3010}"
  BOTCODE="$(curl -s -o /dev/null -m 4 -w '%{http_code}' "http://127.0.0.1:${BOTPORT}/bot/health" || echo 000)"
  [[ "$BOTCODE" == "200" ]] && ok "پنل ربات روی 127.0.0.1:${BOTPORT} پاسخ می‌دهد" \
    || PROBLEMS+=("پنل ربات (/bot) پاسخ نمی‌دهد — پورت ${BOTPORT}")
else
  warn "سرویس ربات نصب نیست (اگر می‌خواهید ربات داشته باشید، install.sh/update.sh را اجرا کنید)"
fi

# ---------------------------------------------------------------- 4. nginx
log "بررسی nginx (پروکسی پورت ۸۰)"
NGINX_OK="0"
if command -v nginx >/dev/null 2>&1; then
  if systemctl is-active --quiet nginx; then
    ok "nginx فعال است"
  else
    bad "nginx خاموش است → استارت"
    systemctl enable --now nginx >/dev/null 2>&1 || true
    systemctl is-active --quiet nginx && { ok "nginx روشن شد"; FIXED+=("restart nginx"); }
  fi
  if has_listen 80; then NGINX_OK="1"; ok "پورت ۸۰ در حال شنود است"; else bad "پورت ۸۰ بسته است"; fi
  if nginx -t >/dev/null 2>&1; then ok "کانفیگ nginx سالم است"; else bad "کانفیگ nginx خطا دارد"; nginx -t || true; fi
  if grep -rqs "proxy_pass.*127.0.0.1:${PORT}" /etc/nginx/sites-enabled/ /etc/nginx/conf.d/; then
    ok "پروکسی به 127.0.0.1:$PORT تنظیم است"
  else
    NGINX_OK="0"
    bad "پروکسی به پورت $PORT پیدا نشد"
  fi
else
  bad "nginx نصب نیست"
fi

if [[ "$NGINX_OK" != "1" ]]; then
  warn "سایت nginx ناقص است — بازسازی کانفیگ"
  if ask "کانفیگ nginx برای $DOMAIN روی پورت $PORT بازسازی شود؟"; then
    apt-get update -qq >/dev/null 2>&1 || true
    dpkg -s nginx >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nginx >/dev/null 2>&1
    NGINX_SITE="/etc/nginx/sites-available/digitalxsh"
    cat > "$NGINX_SITE" <<NGINXEOF
# DigitalXSh — generated by doctor.sh (Cloudflare friendly)
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name ${DOMAIN} www.${DOMAIN} _;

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
        proxy_set_header X-Forwarded-Host  \$host;
        proxy_set_header CF-Connecting-IP  \$http_cf_connecting_ip;
        proxy_set_header CF-IPCountry      \$http_cf_ipcountry;
        proxy_connect_timeout 10s;
        proxy_send_timeout    60s;
        proxy_read_timeout    60s;
    }
}
NGINXEOF
    ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/digitalxsh
    rm -f /etc/nginx/sites-enabled/default
    if nginx -t >/dev/null 2>&1; then
      systemctl reload nginx 2>/dev/null || systemctl restart nginx
      ok "کانفیگ nginx نوشته و اعمال شد"; FIXED+=("بازسازی کانفیگ nginx")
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

# ---------------------------------------------------------------- 6. تست از طریق nginx
log "تست از طریق پورت ۸۰ (همان مسیری که Cloudflare استفاده می‌کند)"
for host in "${DOMAIN}" "127.0.0.1"; do
  code="$(curl -s -o /dev/null -m 6 -H "Host: ${host}" http://127.0.0.1/ -w '%{http_code}' || echo 000)"
  if [[ "$code" =~ ^(200|301|302|307|308)$ ]]; then
    ok "http://${host}/ → ${code} (سمت اوریجین سالم است)"
  else
    bad "http://${host}/ → ${code}"
  fi
done

# ---------------------------------------------------------------- 7. IP و DNS
log "بررسی IP سرور و رکورد DNS"
SERVER_IP="$(timeout 6 curl -4 -fsS https://api.ipify.org 2>/dev/null || true)"
[[ -n "$SERVER_IP" ]] || SERVER_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{print $7; exit}')"
[[ -n "$SERVER_IP" ]] && ok "IP عمومی سرور: $SERVER_IP" || warn "IP عمومی تشخیص داده نشد"

if [[ -n "$DOMAIN" ]] && command -v dig >/dev/null 2>&1 || command -v host >/dev/null 2>&1; then
  if command -v dig >/dev/null 2>&1; then
    DNS_IPS="$(dig +short A "$DOMAIN" @1.1.1.1 2>/dev/null | tr '\n' ' ')"
    proxied="$(dig +short "$DOMAIN" @1.1.1.1 2>/dev/null | grep -cE '^(104\.|172\.6[4-9]\.|172\.7[0-1]\.|188\.114\.|162\.15[89]\.|173\.245\.|103\.21\.|141\.101\.|108\.162\.|190\.93\.|197\.234\.|198\.41\.|131\.0\.|199\.18\.)' || true)"
  else
    DNS_IPS="$(host -t A "$DOMAIN" 2>/dev/null | awk '{print $4}' | tr '\n' ' ')"
    proxied="0"
  fi
  printf '   رکورد A فعلی: %s\n' "${DNS_IPS:-—}"
  if [[ "$proxied" != "0" ]]; then
    ok "رکورد DNS از Cloudflare (proxied) پاسخ می‌دهد"
  else
    warn "رکورد DNS پروکسی‌شده (نارنجی) نیست یا IP متفاوت است"
  fi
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

printf '\n%sاگر همچنان 521 می‌گیرید، این ۴ مورد را در پنل Cloudflare چک کنید:%s\n' "$C_B" "$C_RESET"
cat <<TIP
  ۱) DNS → رکورد A دامنه = $SERVER_IP و ابر «Proxied» (نارنجی) باشد. اگر IP قدیمی است، عوض کنید.
  ۲) SSL/TLS → Overview: $( [[ "$HAS_CERT" == "1" ]] && echo "Full (strict)" || echo "Full  (یا Flexible اگر گواهی ندارید)" )
  ۳) SSL/TLS → Edge Certificates → Always Use HTTPS: روشن باشد.
  ۴) اتصال Cloudflare به اوریجین فقط روی پورت‌های 80/443/2052/2053/2082/2083/2086/2087/2095/2096/8080/8443/8880 مجاز است.
     اگر دامنه را با :$PORT باز می‌کنید، آن را حذف کنید و از nginx روی ۸۰ استفاده کنید (همین اسکریپت تنظیمش کرد).

  پس از اصلاح: Dash → Caching → Purge Everything، سپس تست:
     curl -sI https://$DOMAIN | head -3
TIP
printf '%s\n' "─────────────────────────────────────────────────────────────────"
printf 'وضعیت نهایی سرویس: %s\n' "$(systemctl is-active "$SERVICE_NAME" 2>/dev/null || echo unknown)"
printf 'لاگ زنده: journalctl -u %s -f\n' "$SERVICE_NAME"
