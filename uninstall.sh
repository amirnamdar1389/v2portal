#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — uninstaller
#     bash uninstall.sh [--purge]   # --purge داده‌ها (leads) را هم حذف می‌کند
# =============================================================================
set -Eeuo pipefail
APP_DIR="/opt/digitalxsh"
DATA_DIR="/var/lib/digitalxsh"
SERVICE_NAME="digitalxsh"
APP_USER="digitalxsh"
PURGE="no"
for a in "$@"; do case "$a" in --purge) PURGE="yes" ;; --help|-h) sed -n '3,6p' "$0"; exit 0 ;; esac; done
[[ "${EUID}" -eq 0 ]] || exec sudo -E bash "$0" "$@"

echo "▸ توقف و حذف سرویس…"
systemctl disable --now "$SERVICE_NAME" 2>/dev/null || true
rm -f "/etc/systemd/system/${SERVICE_NAME}.service"
systemctl daemon-reload

echo "▸ حذف پیکربندی nginx…"
rm -f "/etc/nginx/sites-enabled/${SERVICE_NAME}.conf" "/etc/nginx/sites-available/${SERVICE_NAME}.conf"
nginx -t >/dev/null 2>&1 && systemctl reload nginx 2>/dev/null || true

echo "▸ حذف فایل‌ها…"
rm -rf "$APP_DIR"
if [[ "$PURGE" == "yes" ]]; then
  rm -rf "$DATA_DIR"
  userdel "$APP_USER" 2>/dev/null || true
  echo "  (داده‌ها و کاربر سیستمی حذف شدند)"
else
  echo "  داده‌ها در $DATA_DIR باقی ماند (با --purge حذف می‌شود)"
fi
echo "✔ حذف کامل شد."
