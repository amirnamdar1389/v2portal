#!/usr/bin/env bash
# =============================================================================
#  DigitalXSh — backup (leads + personalised config files)
#  اجرا:  bash /opt/digitalxsh/backup.sh
#  زمان‌بندی خودکار: systemd timer «digitalxsh-backup» (روزانه ۰۳:۳۰)
#  بازیابی: tar -xzf /var/backups/digitalxsh/<file>.tar.gz -C /
# =============================================================================
set -Eeuo pipefail

APP_DIR="${APP_DIR:-/opt/digitalxsh}"
DATA_DIR="${DATA_DIR:-/var/lib/digitalxsh}"
OUT_DIR="${OUT_DIR:-/var/backups/digitalxsh}"
KEEP="${KEEP:-7}"

mkdir -p "$OUT_DIR"
STAMP="$(date +%F-%H%M%S)"
FILE="$OUT_DIR/dxs-$STAMP.tar.gz"

FILES=()
[[ -d "$DATA_DIR" ]] && FILES+=("${DATA_DIR#/}")
for f in public/assets/js/config.js public/assets/js/i18n.js public/assets/js/i18n-extra.js public/assets/css/main.css; do
  [[ -f "$APP_DIR/$f" ]] && FILES+=("${APP_DIR#/}/$f")
done
[[ -f /etc/digitalxsh.env ]] && FILES+=("etc/digitalxsh.env")

if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "nothing to back up"
  exit 0
fi

tar czf "$FILE" -C / "${FILES[@]}"
chmod 600 "$FILE"
echo "✔ backup written: $FILE ($(du -h "$FILE" | cut -f1))"

# نگه‌داشتن N نسخه آخر
ls -1t "$OUT_DIR"/dxs-*.tar.gz 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f
