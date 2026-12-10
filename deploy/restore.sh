#!/usr/bin/env bash
# Restore test (REQ-061, REQ-074): restore one backup into a temporary `aiad-restore` Compose project with a
# memory limit, check it, report the duration, and delete the project. Run at night by IT Operations with Dev stopped.
# Usage: restore.sh <YYYYMMDD>
# Env: the BACKUP_* settings of backup.sh, plus BACKUP_IDENTITY_FILE (age private key; kept offline, not on the VM).
set -euo pipefail

STACK_DIR="${AIAD_STACK_DIR:-/opt/stacks/aiad-prod}"
export DB_MEMORY="${RESTORE_MEMORY:-1536m}"
export IMAGE_TAG="0000000000000000000000000000000000000000" # the db service does not use it; compose needs a value
stamp="${1:-}"
[[ $stamp =~ ^[0-9]{8}$ ]] || { echo "usage: restore.sh <YYYYMMDD>" >&2; exit 2; }
: "${BACKUP_TARGET_URL:?}" "${BACKUP_ACCESS_KEY_ID:?}" "${BACKUP_SECRET_ACCESS_KEY:?}" "${BACKUP_IDENTITY_FILE:?}"
target="${BACKUP_TARGET_URL%/}"
export AWS_ACCESS_KEY_ID="$BACKUP_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$BACKUP_SECRET_ACCESS_KEY"
s3() { aws ${BACKUP_ENDPOINT_URL:+--endpoint-url "$BACKUP_ENDPOINT_URL"} s3 "$@"; }
dc() { docker compose -p aiad-restore "$@"; }

cd "$STACK_DIR"
dev_ids=$(docker compose -p "${AIAD_DEV_PROJECT:-aiad-dev}" ps -q) || { echo "restore: cannot check Dev" >&2; exit 3; }
[[ -z "$dev_ids" ]] || { echo "restore: Dev is running; stop it first (shared VM)" >&2; exit 3; }
umask 077
workdir=$(mktemp -d)
cleanup() {
  local rc=$?
  if ! dc down -v --remove-orphans >&2; then
    echo "restore: cleanup FAILED, remove project aiad-restore by hand" >&2
    [[ $rc -ne 0 ]] || rc=5
  fi
  rm -rf "$workdir"
  exit "$rc"
}
trap cleanup EXIT

start=$SECONDS
s3 cp --only-show-errors "$target/aiad-$stamp-db.dump.age" "$workdir/db.age"
s3 cp --only-show-errors "$target/aiad-$stamp-uploads.tar.age" "$workdir/uploads.age"
dc up -d --wait db >&2
# Two pg_restore runs as aiad_owner, no superuser and no --no-owner (AIAD-458). pg_restore applies the ACL entries
# after all other entries, so one run sets "ALTER VIEW curated.* OWNER TO aiad_curated_owner" before the schema grant
# that gives that role CREATE on the schema, and it fails. Run 1 restores the schemas and their ACL entries. Run 2
# restores the rest. Every object keeps its owner, grant, default privilege and policy from the dump. The plain dump
# stays in /tmp of the temporary db container, which `down -v` deletes. The password stays in the container environment.
# The single quotes are on purpose: the variables expand inside the db container, not here.
# shellcheck disable=SC2016
age -d -i "$BACKUP_IDENTITY_FILE" "$workdir/db.age" |
  dc exec -T db sh -ec '
    export PGPASSWORD="$AIAD_OWNER_DB_PASSWORD"
    umask 077
    cat >/tmp/db.dump
    pg_restore -l /tmp/db.dump >/tmp/all.list
    awk '"'"'$4 == "SCHEMA" || ($4 == "ACL" && $5 == "-" && $6 == "SCHEMA")'"'"' /tmp/all.list >/tmp/schemas.list
    grep -vxFf /tmp/schemas.list /tmp/all.list >/tmp/rest.list || true
    [ -s /tmp/schemas.list ] && [ -s /tmp/rest.list ]
    for list in schemas rest; do
      pg_restore -h 127.0.0.1 -U aiad_owner -d "$POSTGRES_DB" --exit-on-error --no-comments -L "/tmp/$list.list" /tmp/db.dump
    done
    rm -f /tmp/db.dump'
# shellcheck disable=SC2016
tables=$(dc exec -T db sh -c 'PGPASSWORD="$AIAD_OWNER_DB_PASSWORD" psql -At -h 127.0.0.1 -U aiad_owner -d "$POSTGRES_DB" \
  -c "select count(*) from information_schema.tables where table_schema in ('"'"'app'"'"','"'"'core'"'"')"')
files=$(age -d -i "$BACKUP_IDENTITY_FILE" "$workdir/uploads.age" | tar -tf - | awk '$0 != "./" {n++} END {print n + 0}')
[[ "$files" =~ ^[0-9]+$ && $files -gt 0 ]] || { echo "restore: check failed, uploads archive is empty" >&2; exit 4; }
age_hours=$(( ($(date -u +%s) - $(date -u -d "$stamp" +%s)) / 3600 ))
[[ "$tables" =~ ^[0-9]+$ && $tables -gt 0 ]] || { echo "restore: check failed, no tables restored" >&2; exit 4; }
printf '{"backup":"%s","tables":%s,"uploadFiles":%s,"backupAgeHours":%s,"durationSeconds":%s}\n' "$stamp" "$tables" "$files" "$age_hours" "$((SECONDS - start))"
