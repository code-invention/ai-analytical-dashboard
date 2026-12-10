#!/usr/bin/env bash
# Dry run of deploy/backup.sh and deploy/restore.sh on a real pgvector/pgvector:pg16 database (AIAD-444, AIAD-458).
# Proves REQ-061 (encrypted off-site backup), REQ-074 (restore with the same data) and REQ-063 (a failed backup alerts).
# Synthetic data only, a throwaway age key pair, a local S3 stub (motoserver/moto, Apache-2.0). Never run it on the Dev
# or Production VM: restore.sh refuses while Dev runs, and the Dev stack must keep running.
# It also compares owners, grants, default privileges and policies of the source and the restored database, and probes the
# tenant isolation of a curated view on the restored database (REQ-066), with a negative control that must fail the probe.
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
TENANT=dryrun   # tenant A
TENANT_B=dryrunb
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

# Owners, grants, default privileges and policies of the schemas agent, app, core, curated and raw, by name and not by OID.
# The items of every ACL are sorted. Used on the source and, through the docker shim, on the restored database.
cat >"$WORK/privileges.sql" <<'SQL'
-- A NULL ACL and an ACL that equals the default (all rights for the owner) mean the same. pg_dump writes no GRANT for the
-- second form, so both map to "-". t is the acldefault object type, o the owner.
create function pg_temp.acl(a aclitem[], t "char", o oid) returns text language sql as
  $$ select case when a is null or a = acldefault(t, o) then '-'
       else (select string_agg(x::text, ',' order by x::text) from unnest(a) x) end $$;
select line from (
  select 'schema ' || nspname || ' owner=' || nspowner::regrole || ' acl=' || pg_temp.acl(nspacl, 'n'::"char", nspowner) as line
    from pg_namespace where nspname in ('agent', 'app', 'core', 'curated', 'raw')
  union all
  select 'relation ' || relnamespace::regnamespace || '.' || relname || ' kind=' || relkind::text || ' owner=' || relowner::regrole
      || ' acl=' || pg_temp.acl(relacl, (case relkind when 'S' then 's' else 'r' end)::"char", relowner) || ' rls=' || relrowsecurity || ' force=' || relforcerowsecurity
    from pg_class where relnamespace::regnamespace::text in ('agent', 'app', 'core', 'curated', 'raw')
      and relkind in ('r', 'p', 'v', 'm', 'S')
  union all
  select 'column ' || c.relnamespace::regnamespace || '.' || c.relname || '.' || a.attname || ' acl=' || pg_temp.acl(a.attacl, 'c'::"char", c.relowner)
    from pg_attribute a join pg_class c on c.oid = a.attrelid
    where c.relnamespace::regnamespace::text in ('agent', 'app', 'core', 'curated', 'raw') and a.attacl is not null and not a.attisdropped
  union all
  select 'function ' || p.oid::regprocedure || ' owner=' || proowner::regrole || ' acl=' || pg_temp.acl(proacl, 'f'::"char", proowner)
    from pg_proc p where pronamespace::regnamespace::text in ('agent', 'app', 'core', 'curated', 'raw')
  union all
  select 'default ' || defaclrole::regrole || ' schema=' || coalesce(nullif(defaclnamespace::regnamespace::text, '-'), '-')
      || ' type=' || defaclobjtype::text || ' acl=' || (select string_agg(x::text, ',' order by x::text) from unnest(defaclacl) x)
    from pg_default_acl
  union all
  select 'policy ' || schemaname || '.' || tablename || ' ' || policyname || ' ' || permissive || ' roles=' || roles::text
      || ' cmd=' || cmd || ' using=' || coalesce(qual, '-') || ' check=' || coalesce(with_check, '-')
    from pg_policies where schemaname in ('agent', 'app', 'core', 'curated', 'raw')
) t order by line;
SQL
# Tenant-isolation probe (REQ-066): as aiad_app with the settings of tenant A and the Management role, a curated view
# returns "<rows of A> <rows of B>".
PROBE_VIEW=curated.v_billable_ratio
cat >"$WORK/probe.sql" <<SQL
select count(*) filter (where tenant_id = '$TENANT') || ' ' || count(*) filter (where tenant_id = '$TENANT_B')
from $PROBE_VIEW;
SQL
# Negative control: the same query, with the same settings, on a view that belongs to aiad_owner (BYPASSRLS). It must
# return rows of tenant B. The transaction is rolled back.
cat >"$WORK/control.sql" <<SQL
begin;
alter view $PROBE_VIEW owner to aiad_owner;
set local app.tenant_id = '$TENANT';
set local app.roles = 'management';
$(cat "$WORK/probe.sql")
rollback;
SQL
# The single quotes are on purpose: the variables expand inside the db container, not here.
# shellcheck disable=SC2016
export PSQL_APP='PGPASSWORD="$AIAD_APP_DB_PASSWORD" PGOPTIONS="-c app.tenant_id='"$TENANT"' -c app.roles=management" psql -Atq -v ON_ERROR_STOP=1 -h 127.0.0.1 -U aiad_app -d "$POSTGRES_DB"'
# shellcheck disable=SC2016
export PSQL_Q='PGPASSWORD="$AIAD_OWNER_DB_PASSWORD" psql -Atq -v ON_ERROR_STOP=1 -h 127.0.0.1 -U aiad_owner -d "$POSTGRES_DB"'

# Every check on a database, in one place: the source runs it as "source", the shim runs it as "restored".
cat >"$WORK/check-db.sh" <<'CHECK'
#!/usr/bin/env bash
# Usage: check-db.sh <label> <compose project>
label="$1" project="$2"
d() { "$DRY_REAL_DOCKER" compose -p "$project" exec -T db sh -c "$1"; }
d "$PSQL" <"$DRY_WORK/counts.sql" >"$DRY_WORK/$label.counts" || true
d "$PSQL_Q" <"$DRY_WORK/privileges.sql" >"$DRY_WORK/$label.priv" || true
d "$PSQL_APP" <"$DRY_WORK/probe.sql" >"$DRY_WORK/$label.probe" || true
d "$PSQL_Q" <"$DRY_WORK/control.sql" >"$DRY_WORK/$label.control" || true
CHECK

# restore.sh deletes its project at exit, so the shim reads the restored counts just before `down -v`.
# It also records the alert mail of backup.sh, so that no real mail leaves this machine.
cat >"$WORK/bin/docker" <<'SHIM'
#!/usr/bin/env bash
export MSYS_NO_PATHCONV=1 # Git Bash on Windows must not rewrite container paths such as /var/lib/aiad/uploads
if [[ "$*" == "compose -p aiad-restore down"* && ! -e "$DRY_WORK/restored.counts" ]]; then
  bash "$DRY_WORK/check-db.sh" restored aiad-restore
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
dc exec -T db sh -c "$PSQL" <<<"insert into app.tenant (tenant_id, display_name, status) values ('$TENANT_B', 'Dry run B', 'onboarding');" >/dev/null
for t in "$TENANT" "$TENANT_B"; do
  dc exec -T api aiad seed-synthetic --tenant "$t" --months 2 | tail -n 3
done
# The seed fills core only. The worker would fill the curated aggregates; aiad_owner (BYPASSRLS) does the same insert here.
dc exec -T db sh -c "$PSQL" >/dev/null <<'SQL'
INSERT INTO curated.agg_hours_daily (tenant_id, day, person_id, project_id, booked_hours, billable_hours)
SELECT tenant_id, entry_date, person_id, project_id, sum(hours), COALESCE(sum(hours) FILTER (WHERE billable), 0)
FROM core.time_entry GROUP BY tenant_id, entry_date, person_id, project_id;
SQL
dc exec -T api sh -c 'echo "synthetic upload" > /var/lib/aiad/uploads/dry-run.txt'
bash "$WORK/check-db.sh" source "$SRC"
src_tables="$(dc exec -T db sh -c "$PSQL" <<<"select count(*) from information_schema.tables where table_schema in ('app','core');")"
[[ -s "$WORK/source.priv" && -s "$WORK/source.probe" ]] || die "the checks on the source database gave no result"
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
diff "$WORK/source.priv" "$WORK/restored.priv" >"$WORK/priv.diff" || { cat "$WORK/priv.diff" >&2; die "owners, grants, default privileges or policies differ"; }
[[ -s "$WORK/restored.priv" ]] || die "no privileges were read from the restored database"
diff "$WORK/source.counts" "$WORK/restored.counts" >"$WORK/counts.diff" || { cat "$WORK/counts.diff" >&2; die "table list or row counts differ"; }
[[ "$json" == *"\"tables\":$src_tables,"* ]] || die "restore.sh counted a different number of tables than the source ($src_tables)"
[[ "$json" == *'"uploadFiles":1,'* ]] || die "restore.sh found a different number of upload files"
say "restored: $(wc -l <"$WORK/restored.counts") tables in app, core and raw, table list and row counts equal the source"
say "privileges: $(wc -l <"$WORK/restored.priv") owner, grant, default privilege and policy lines (agent, app, core, curated, raw) equal the source"
read -r rows_a rows_b <"$WORK/restored.probe" || true
[[ ${rows_a:-0} -gt 0 && ${rows_b:-x} == 0 ]] || die "isolation probe on $PROBE_VIEW: tenant A rows=${rows_a:-none}, tenant B rows=${rows_b:-none}; expected A>0 and B=0"
say "probe: as aiad_app on $PROBE_VIEW, $rows_a rows of tenant A and $rows_b rows of tenant B"
read -r ctl_a ctl_b <"$WORK/restored.control" || true
[[ ${ctl_a:-0} -gt 0 && ${ctl_b:-0} -gt 0 ]] || die "negative control: the view owned by aiad_owner showed tenant A rows=${ctl_a:-none}, tenant B rows=${ctl_b:-none}; the probe cannot fail"
say "negative control: with the view owned by aiad_owner the same query returns $ctl_a rows of tenant A and $ctl_b rows of tenant B"
say "PASS"
