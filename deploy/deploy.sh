#!/usr/bin/env bash
# SSH forced command for one environment. Accepts only: deploy <40-hex SHA>
# (Production: deploy <40-hex SHA> <web digest> <api digest>).
# Install root-owned in /usr/local/bin (see deploy/README.md). Stdout is one JSON line; logs go to stderr.
set -euo pipefail

STACKS_ROOT="${AIAD_STACKS_ROOT:-/opt/stacks}"
HEALTH_TRIES="${AIAD_HEALTH_TRIES:-30}"
HEALTH_DELAY="${AIAD_HEALTH_DELAY:-2}"

die() { echo "deploy: $*" >&2; exit 2; }

# (( )) evaluates its operand as arithmetic, so accept digits only.
[[ $HEALTH_TRIES =~ ^[0-9]+$ && $HEALTH_DELAY =~ ^[0-9]+$ ]] || die "invalid health settings"

# Validate everything before the first docker command.
case "$(id -un)" in
  deploy-dev) env_name=dev ;;
  deploy-staging) env_name=staging ;;
  deploy-prod) env_name=prod ;;
  *) die "unsupported user" ;;
esac
# Production takes the image digests of the Staging deploy record and never a tag (ADR-014, AIAD-214).
SHA_RE='[0-9a-f]{40}'
DIGEST_RE='sha256:[0-9a-f]{64}'
if [[ $env_name == prod ]]; then
  [[ "${SSH_ORIGINAL_COMMAND:-}" =~ ^deploy\ ($SHA_RE)\ ($DIGEST_RE)\ ($DIGEST_RE)$ ]] \
    || die "accepted input: deploy <40-hex SHA> <web digest> <api digest>"
  export AIAD_WEB_DIGEST="${BASH_REMATCH[2]}" AIAD_API_DIGEST="${BASH_REMATCH[3]}"
  export COMPOSE_FILE=compose.yaml:compose.prod.yaml
else
  [[ "${SSH_ORIGINAL_COMMAND:-}" =~ ^deploy\ ($SHA_RE)$ ]] || die "accepted input: deploy <40-hex SHA>"
fi
sha="${BASH_REMATCH[1]}"
stack_dir="$STACKS_ROOT/aiad-$env_name"
[[ -d "$stack_dir" ]] || die "stack directory missing"
[[ $env_name != prod || -f "$stack_dir/compose.prod.yaml" ]] || die "compose override missing"
cd "$stack_dir"
export IMAGE_TAG="$sha"

pull=skipped migrate=skipped up=skipped health=skipped eval=skipped
images='{}'
status=ok

# Runs a compose step; docker output goes to stderr so stdout stays JSON.
step() { # name, command...
  local name=$1; shift
  if "$@" >&2; then printf -v "$name" ok; else printf -v "$name" failed; status=failed; fi
}

health_check() {
  local i
  for ((i = 1; i <= HEALTH_TRIES; i++)); do
    docker compose exec -T web wget -q -T 5 -O /dev/null http://127.0.0.1:8080/health && return 0
    sleep "$HEALTH_DELAY"
  done
  return 1
}

digest_of() { # service -> sha256:<hex>
  local cid image digest
  cid=$(docker compose ps -q "$1") && [[ -n "$cid" ]] || return 1
  image=$(docker inspect --format '{{.Image}}' "$cid") || return 1
  digest=$(docker image inspect --format '{{index .RepoDigests 0}}' "$image") || return 1
  digest=${digest#*@}
  [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
  printf '%s' "$digest"
}

collect_images() {
  local web api
  web=$(digest_of web) && api=$(digest_of api) || return 1
  images=$(printf '{"web":"%s","api":"%s"}' "$web" "$api")
}

# EVAL_SMOKE_CASES is read from .env without printing it; no line or 0 = full set.
# Accept the forms Compose accepts: quotes, trailing spaces, a comment, CRLF.
# A line that is present but malformed fails the step, so a typo cannot start the full set.
EVAL_CASES_RE="^EVAL_SMOKE_CASES=(\"[0-9]+\"|'[0-9]+'|[0-9]+)[[:space:]]*(#.*)?$"
NO_CASES_WARNING="WARNING: no evaluation cases found"
run_eval() {
  local n=0 line
  line=$(grep -E '^EVAL_SMOKE_CASES=' .env 2>/dev/null | tail -n1 | tr -d '\r') || true
  if [[ -n "$line" ]]; then
    [[ "$line" =~ $EVAL_CASES_RE ]] || { echo "deploy: EVAL_SMOKE_CASES in .env is not a number" >&2; return 1; }
    n=${BASH_REMATCH[1]//[\"\']/}
  fi
  # The CLI exits 0 when it finds no cases; that is a failed run here (AIAD-173 ships the cases).
  eval_exec --cases "$n" || return 1
  [[ $env_name == staging ]] || return 0
  run_management_eval
}

# Staging only (AIAD-213): the full management set (no smoke cut) of every live tenant.
# The owner role lists the keys, so that runs in the one-off migrate service; the api service
# has no owner password and runs the turns (app and worker roles, AI provider settings).
TENANT_KEY_RE='^[A-Za-z0-9._-]{1,64}$'
run_management_eval() {
  local keys key rc=0 tenant_keys=()
  keys=$(docker compose run --rm -T migrate aiad tenants live-keys </dev/null) || { echo "deploy: cannot list the live tenants" >&2; return 1; }
  keys=${keys//$'\r'/}
  [[ -n "$keys" ]] || { echo "deploy: no live tenant to evaluate" >&2; return 1; }
  while IFS= read -r key; do
    [[ "$key" =~ $TENANT_KEY_RE ]] || { echo "deploy: unexpected tenant key line" >&2; return 1; }
  done <<<"$keys"
  mapfile -t tenant_keys <<<"$keys"
  for key in "${tenant_keys[@]}"; do
    [[ -n "$key" ]] || continue
    eval_exec --set management --tenant "$key" || rc=1
  done
  return "$rc"
}

eval_exec() { # aiad eval arguments
  local out
  out=$(docker compose exec -T api aiad eval "$@" </dev/null) || { printf '%s
' "$out" >&2; return 1; }
  printf '%s
' "$out" >&2
  ! grep -qF "$NO_CASES_WARNING" <<<"$out"
}

[[ $status == ok ]] && step pull docker compose pull
[[ $status == ok ]] && step migrate docker compose run --rm migrate
[[ $status == ok ]] && step up docker compose up -d
[[ $status == ok ]] && step health health_check
[[ $status == ok ]] && { collect_images || { echo "deploy: image digests not found" >&2; status=failed; }; }
# Production runs no evaluation: it has no cases yet, and AIAD-216 decides whether it gets any.
[[ $status == ok && $env_name != prod ]] && step eval run_eval

# Data status (AIAD-315): counts, states and error classes only. Both blocks are best effort and
# never change the deploy status; a failure gives null and a warning on stderr.
data=null worker=null

collect_data() {
  local out
  out=$(docker compose run --rm -T migrate aiad data-status) || return 1
  # One JSON object on one line; anything else is dropped, not copied into the summary.
  [[ "$out" =~ ^\{[^[:cntrl:]]*\}$ ]] || return 1
  data=$out
}

# Copies four fields only. The rest of `docker compose ps` (image, command, labels, ports) stays out.
field() { # json, regex with one group -> first capture
  [[ "$1" =~ $2 ]] && printf '%s' "${BASH_REMATCH[1]}"
}

collect_worker() {
  local ps cid state health code restarts
  ps=$(docker compose ps --format json worker) || return 1
  state=$(field "$ps" '"State" *: *"([a-z]+)"') && [[ -n "$state" ]] || return 1
  health=$(field "$ps" '"Health" *: *"([a-z]*)"') || health=""
  code=$(field "$ps" '"ExitCode" *: *([0-9]+)') && [[ -n "$code" ]] || return 1
  cid=$(docker compose ps -q worker) && [[ -n "$cid" ]] || return 1
  restarts=$(docker inspect --format '{{.RestartCount}}' "$cid") || return 1
  [[ "$restarts" =~ ^[0-9]+$ ]] || return 1
  worker=$(printf '{"state":"%s","health":"%s","exitCode":%s,"restartCount":%s}' \
    "$state" "$health" "$code" "$restarts")
}

# Production never collects them: tenant data must not reach the public workflow log (REQ-064).
if [[ $up != skipped && $env_name != prod ]]; then
  # The owner role is only in the one-off migrate service (same image). An older image has no `data-status`; skip then.
  if docker compose run --rm -T migrate aiad data-status --help >/dev/null 2>&1; then
    collect_data || echo "deploy: data status unavailable" >&2
  fi
  collect_worker || echo "deploy: worker status unavailable" >&2
fi

printf '{"env":"%s","sha":"%s","pull":"%s","migrate":"%s","up":"%s","health":"%s","eval":"%s","images":%s,"data":%s,"worker":%s,"status":"%s"}\n' \
  "$env_name" "$sha" "$pull" "$migrate" "$up" "$health" "$eval" "$images" "$data" "$worker" "$status"
[[ $status == ok ]]
