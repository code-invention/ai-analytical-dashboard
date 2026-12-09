#!/usr/bin/env bash
# Nightly Production backup (REQ-061): pg_dump as aiad_owner + uploads archive, encrypted with age,
# copied off-site (EU), then retention (14 daily, 8 weekly). Any failure sends an alert (REQ-063).
# Run from cron as the deploy user. Host-level env only (architecture section 12), never the app .env:
#   BACKUP_TARGET_URL (s3://bucket/prefix), BACKUP_ACCESS_KEY_ID, BACKUP_SECRET_ACCESS_KEY,
#   BACKUP_ENCRYPTION_KEY (age recipient, public), BACKUP_ALERT_EMAIL; optional BACKUP_ENDPOINT_URL.
set -euo pipefail

STACK_DIR="${AIAD_STACK_DIR:-/opt/stacks/aiad-prod}"
KEEP_DAILY="${BACKUP_KEEP_DAILY:-14}"
KEEP_WEEKLY="${BACKUP_KEEP_WEEKLY:-8}"
UPLOADS_DIR=/var/lib/aiad/uploads
stamp="${BACKUP_DATE:-$(date -u +%Y%m%d)}"
workdir=""
step=start

alert() {
  printf 'backup: FAILED at step "%s" on %s\n' "$step" "$(hostname)" >&2
  [[ -n "${BACKUP_ALERT_EMAIL:-}" ]] || { echo "backup: BACKUP_ALERT_EMAIL is not set, no alert sent" >&2; return 0; }
  printf 'The nightly backup of %s failed at step "%s". See the host log.\n' "$stamp" "$step" |
    mail -s "AIAD backup failed ($stamp)" "$BACKUP_ALERT_EMAIL" || echo "backup: alert mail failed" >&2
}
finish() {
  local rc=$?
  [[ -n "$workdir" ]] && rm -rf "$workdir"
  [[ $rc -eq 0 ]] || alert
  exit "$rc"
}
trap finish EXIT

step=settings
for v in BACKUP_TARGET_URL BACKUP_ACCESS_KEY_ID BACKUP_SECRET_ACCESS_KEY BACKUP_ENCRYPTION_KEY BACKUP_ALERT_EMAIL; do
  [[ -n "${!v:-}" ]] || { echo "backup: required setting $v is not set" >&2; exit 2; }
done
[[ $stamp =~ ^[0-9]{8}$ && $KEEP_DAILY =~ ^[0-9]+$ && $KEEP_WEEKLY =~ ^[0-9]+$ ]] || { echo "backup: invalid date or retention setting" >&2; exit 2; }
target="${BACKUP_TARGET_URL%/}"
export AWS_ACCESS_KEY_ID="$BACKUP_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$BACKUP_SECRET_ACCESS_KEY"
s3() { aws ${BACKUP_ENDPOINT_URL:+--endpoint-url "$BACKUP_ENDPOINT_URL"} s3 "$@"; }

cd "$STACK_DIR"
umask 077
workdir=$(mktemp -d)

# Streams go through age; no plain dump or archive touches the disk.
step=dump
docker compose exec -T db sh -c \
  'PGPASSWORD="$AIAD_OWNER_DB_PASSWORD" pg_dump -Fc -h 127.0.0.1 -U aiad_owner -d "$POSTGRES_DB"' |
  age -r "$BACKUP_ENCRYPTION_KEY" -o "$workdir/aiad-$stamp-db.dump.age"
step=uploads
docker compose exec -T api tar -C "$UPLOADS_DIR" -cf - . |
  age -r "$BACKUP_ENCRYPTION_KEY" -o "$workdir/aiad-$stamp-uploads.tar.age"

step=upload
for f in "$workdir"/*.age; do s3 cp --only-show-errors "$f" "$target/$(basename "$f")"; done

# Keep the newest KEEP_DAILY dates, plus the newest KEEP_WEEKLY Sunday dates older than that window (UTC).
step=retention
listing=$(s3 ls "$target/")
mapfile -t dates < <(sed -n 's/.* aiad-\([0-9]\{8\}\)-.*\.age$/\1/p' <<<"$listing" | sort -ur)
declare -A keep=()
for d in "${dates[@]:0:KEEP_DAILY}"; do keep[$d]=1; done
weekly=0
for d in "${dates[@]:KEEP_DAILY}"; do
  ((weekly < KEEP_WEEKLY)) || break
  [[ $(date -u -d "$d" +%u) == 7 ]] && { keep[$d]=1; weekly=$((weekly + 1)); }
done
for d in "${dates[@]}"; do
  [[ -n "${keep[$d]:-}" ]] && continue
  s3 rm --only-show-errors "$target/aiad-$d-db.dump.age"
  s3 rm --only-show-errors "$target/aiad-$d-uploads.tar.age"
done
step="done"
echo "backup: ok $stamp (${#keep[@]} dates kept)"
