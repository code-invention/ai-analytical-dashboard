#!/usr/bin/env bash
# Dry run of deploy/backup.sh and deploy/restore.sh on a real pgvector/pgvector:pg16 database (AIAD-444).
# Proves REQ-061 (encrypted off-site backup), REQ-074 (restore with the same data) and REQ-063 (a failed backup alerts).
# Synthetic data only, a throwaway age key pair, a local S3 stub (motoserver/moto, Apache-2.0). Never run it on the Dev
# or Production VM: restore.sh refuses while Dev runs, and the Dev stack must keep running.
# Needs: bash, docker with the compose plugin, age, age-keygen, the AWS CLI. Free ports are not needed (the S3 stub binds a random one).
# Usage: bash deploy/tests/dry-restore.sh
# Env (optional): IMAGE_TAG (40-hex tag of the api image; default the HEAD commit; built when missing),
#   DRY_SRC_PROJECT (default aiad-dry-src), DRY_S3_HOST (host that reaches the S3 stub port; default 127.0.0.1),
#   DRY_S3_BIND (address that the stub port binds to; default 127.0.0.1).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="${DRY_SRC_PROJECT:-aiad-dry-src}"
RESTORE_PROJECT=aiad-restore # fixed in restore.sh
NET="$SRC-net"
S3_NAME="$SRC-s3"
BUCKET=aiad-dry-run
TENANT=dryrun
MOTO_IMAGE=motoserver/moto:latest
IMAGE_TAG="${IMAGE_TAG:-$(git -C "$ROOT" rev-parse HEAD)}"
REAL_DOCKER="$(command -v docker)"
WORK=""
started=""

say() { printf 'dry-restore: %s\n' "$*"; }
die() { printf 'dry-restore: FAIL: %s\n' "$*" >&2; exit 1; }

for tool in docker age age-keygen aws; do
  command -v "$tool" >/dev/null || die "$tool is not installed"
done
[[ $IMAGE_TAG =~ ^[0-9a-f]{40}$ ]] || die "IMAGE_TAG must be a 40-hex commit SHA"
cd "$ROOT"

# Compose settings for the source stack, read by backup.sh and the restore project as well.
export COMPOSE_PROJECT_NAME="$SRC" COMPOSE_PATH_SEPARATOR=: COMPOSE_FILE=deploy/compose.yaml:deploy/compose.e2e.yaml
export COMPOSE_ENV_FILES=deploy/.env.example IMAGE_TAG
export AIAD_OWNER_DB_PASSWORD=dry-run-not-a-secret AIAD_APP_DB_PASSWORD=dry-run-not-a-secret AIAD_WORKER_DB_PASSWORD=dry-run-not-a-secret
export AI_PROVIDER=openai OPENAI_BASE_URL=https://dry-run.invalid/v1 OPENAI_API_KEY=dry-run-not-a-secret
export AI_CHAT_MODEL=dry-run-model AI_EMBEDDING_MODEL=dry-run-model AI_SMALL_MODEL=dry-run-model
export AI_PRICE_TABLE='{"dry-run-model": {"input_per_1m": 1, "output_per_1m": 1, "released": "2026-01-01"}}'
dc() { docker compose "$@"; }

for p in "$SRC" "$RESTORE_PROJECT"; do
  [[ -z "$(docker compose -p "$p" ps -a -q)" ]] || die "compose project $p already has containers; remove it first"
done

cleanup() {
  local rc=$?
  set +e
  if [[ -n $started ]]; then
    say "cleanup"
    docker compose -p "$SRC" down -v --remove-orphans >/dev/null 2>&1
    docker rm -f "$S3_NAME" >/dev/null 2>&1
    docker network rm "$NET" >/dev/null 2>&1
  fi
  [[ -z $WORK ]] || rm -rf "$WORK"
  exit "$rc"
}
trap cleanup EXIT

umask 077
WORK="$(mktemp -d)"
mkdir "$WORK/bin" "$WORK/tmp" "$WORK/check"
started=1

say "step 1: throwaway age key pair"
age-keygen -o "$WORK/identity.txt" 2>/dev/null
recipient="$(age-keygen -y "$WORK/identity.txt")"

# Counts of every table in app, core and raw. Used on the source and, through the docker shim, on the restored database.
cat >"$WORK/counts.sql" <<'SQL'
select table_schema || '.' || table_name || ' ' ||
  (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', table_schema, table_name), false, true, '')))[1]::text
from information_schema.tables
where table_schema in ('app', 'core', 'raw') and table_type = 'BASE TABLE'
order by 1;
SQL
# The single quotes are on purpose: the variables expand inside the db container, not here.
# shellcheck disable=SC2016
export PSQL='PGPASSWORD="$AIAD_OWNER_DB_PASSWORD" psql -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -U aiad_owner -d "$POSTGRES_DB"'

# restore.sh deletes its project at exit, so the shim reads the restored counts just before `down -v`.
# It also records the alert mail of backup.sh, so that no real mail leaves this machine.
cat >"$WORK/bin/docker" <<'SHIM'
#!/usr/bin/env bash
if [[ "$*" == "compose -p aiad-restore down"* && ! -e "$DRY_WORK/restored.counts" ]]; then
  "$DRY_REAL_DOCKER" compose -p aiad-restore exec -T db sh -c "$PSQL" <"$DRY_WORK/counts.sql" >"$DRY_WORK/restored.counts" || true
fi
exec "$DRY_REAL_DOCKER" "$@"
SHIM
cat >"$WORK/bin/mail" <<'MAIL'
#!/usr/bin/env bash
{ printf 'mail %s\n' "$*"; cat; } >>"$DRY_WORK/mail.log"
MAIL
chmod +x "$WORK/bin/docker" "$WORK/bin/mail"
export DRY_WORK="$WORK" DRY_REAL_DOCKER="$REAL_DOCKER"

say "step 2: source stack ($SRC) with synthetic data"
if ! docker image inspect "ghcr.io/code-invention/ai-analytical-dashboard/api:$IMAGE_TAG" >/dev/null 2>&1; then
  say "building the api image (a few minutes)"
  dc build api
fi
dc run --rm migrate >&2
# The api healthcheck is not needed here (it can time out on a busy machine): only exec into the container.
dc up -d api >&2
dc exec -T db sh -c "$PSQL" <<<"insert into app.tenant (tenant_id, display_name, status) values ('$TENANT', 'Dry run', 'onboarding');" >/dev/null
dc exec -T api aiad seed-synthetic --tenant "$TENANT" --months 2 | tail -n 3
dc exec -T api sh -c 'echo "synthetic upload" > /var/lib/aiad/uploads/dry-run.txt'
dc exec -T db sh -c "$PSQL" <"$WORK/counts.sql" >"$WORK/source.counts"
src_tables="$(dc exec -T db sh -c "$PSQL" <<<"select count(*) from information_schema.tables where table_schema in ('app','core');")"
[[ $(wc -l <"$WORK/source.counts") -gt 3 ]] || die "the source has too few tables"
awk '$1 ~ /^core\./ {n += $2} END {exit n > 0 ? 0 : 1}' "$WORK/source.counts" || die "the synthetic seed wrote no core rows"
say "source: $(wc -l <"$WORK/source.counts") tables in app, core and raw"

say "step 3: S3 stub ($MOTO_IMAGE)"
docker network create "$NET" >/dev/null
docker run -d --name "$S3_NAME" --network "$NET" -p "${DRY_S3_BIND:-127.0.0.1}::5000" "$MOTO_IMAGE" >/dev/null
port="$(docker port "$S3_NAME" 5000/tcp | head -n 1 | sed 's/.*://')"
export BACKUP_ENDPOINT_URL="http://${DRY_S3_HOST:-127.0.0.1}:$port"
export BACKUP_TARGET_URL="s3://$BUCKET/aiad" BACKUP_ACCESS_KEY_ID=dry-run-key BACKUP_SECRET_ACCESS_KEY=dry-run-not-a-secret
export BACKUP_ENCRYPTION_KEY="$recipient" BACKUP_ALERT_EMAIL=dry-run@example.invalid BACKUP_IDENTITY_FILE="$WORK/identity.txt"
export AWS_DEFAULT_REGION=eu-central-1 AWS_ACCESS_KEY_ID="$BACKUP_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$BACKUP_SECRET_ACCESS_KEY"
s3() { aws --endpoint-url "$BACKUP_ENDPOINT_URL" s3 "$@"; }
for _ in $(seq 1 30); do s3 mb "s3://$BUCKET" >/dev/null 2>&1 && break; sleep 1; done
s3 ls "s3://$BUCKET" >/dev/null || die "the S3 stub does not answer"

# From here the stub tools (mail) come first on PATH, for backup.sh and restore.sh.
export PATH="$WORK/bin:$PATH" AIAD_STACK_DIR="$ROOT"
stamp="$(date -u +%Y%m%d)"

say "step 4: backup.sh"
TMPDIR="$WORK/tmp" bash deploy/backup.sh >&2
[[ -z "$(ls -A "$WORK/tmp")" ]] || die "backup.sh left files in its work directory"
mapfile -t objects < <(s3 ls "s3://$BUCKET/aiad/" | awk '{print $4}')
[[ ${#objects[@]} -eq 2 ]] || die "expected 2 objects in the bucket, found ${#objects[@]}"
for o in "${objects[@]}"; do
  s3 cp --only-show-errors "s3://$BUCKET/aiad/$o" "$WORK/check/$o"
  [[ "$(head -c 21 "$WORK/check/$o")" == "age-encryption.org/v1" ]] || die "$o is not age-encrypted"
  say "object $o: age header ok"
done
[[ ! -e "$WORK/mail.log" ]] || die "the good backup sent an alert mail"

say "step 4b: backup.sh with a broken upload target (REQ-063)"
rc=0
BACKUP_TARGET_URL="s3://no-such-bucket/aiad" TMPDIR="$WORK/tmp" bash deploy/backup.sh >"$WORK/broken.out" 2>&1 || rc=$?
[[ $rc -ne 0 ]] || die "backup.sh exited 0 with a broken upload target"
grep -q 'FAILED at step "upload"' "$WORK/broken.out" || die "backup.sh did not name the failed step"
grep -q 'AIAD backup failed' "$WORK/mail.log" || die "backup.sh sent no alert mail"
say "broken target: backup.sh exited $rc, step upload named, alert mail recorded"

say "step 5: restore.sh $stamp"
dc stop >/dev/null 2>&1
bash deploy/restore.sh "$stamp" >"$WORK/restore.json" 2>"$WORK/restore.err" || { cat "$WORK/restore.err" >&2; die "restore.sh failed"; }
json="$(tail -n 1 "$WORK/restore.json")"
say "restore JSON: $json"
[[ -s "$WORK/restored.counts" ]] || die "no counts were read from the restored database"
diff "$WORK/source.counts" "$WORK/restored.counts" >"$WORK/counts.diff" || { cat "$WORK/counts.diff" >&2; die "table list or row counts differ"; }
[[ "$json" == *"\"tables\":$src_tables,"* ]] || die "restore.sh counted a different number of tables than the source ($src_tables)"
[[ "$json" == *'"uploadFiles":1,'* ]] || die "restore.sh found a different number of upload files"
say "restored: $(wc -l <"$WORK/restored.counts") tables in app, core and raw, table list and row counts equal the source"
say "PASS"
