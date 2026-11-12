#!/usr/bin/env bash
# SSH forced command for one environment. Accepts only: deploy <40-hex SHA>.
# Install root-owned in /usr/local/bin (see deploy/README.md). Stdout is one JSON line; logs go to stderr.
set -euo pipefail

STACKS_ROOT="${AIAD_STACKS_ROOT:-/opt/stacks}"
HEALTH_TRIES="${AIAD_HEALTH_TRIES:-30}"
HEALTH_DELAY="${AIAD_HEALTH_DELAY:-2}"

die() { echo "deploy: $*" >&2; exit 2; }

# (( )) evaluates its operand as arithmetic, so accept digits only.
[[ $HEALTH_TRIES =~ ^[0-9]+$ && $HEALTH_DELAY =~ ^[0-9]+$ ]] || die "invalid health settings"

# Validate everything before the first docker command.
[[ "${SSH_ORIGINAL_COMMAND:-}" =~ ^deploy\ ([0-9a-f]{40})$ ]] || die "accepted input: deploy <40-hex SHA>"
sha="${BASH_REMATCH[1]}"
case "$(id -un)" in
  deploy-dev) env_name=dev ;;
  deploy-staging) env_name=staging ;;
  *) die "unsupported user" ;;
esac
stack_dir="$STACKS_ROOT/aiad-$env_name"
[[ -d "$stack_dir" ]] || die "stack directory missing"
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
    docker compose exec -T web wget -q -O /dev/null http://127.0.0.1:8080/health && return 0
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

# EVAL_SMOKE_CASES is read from .env without printing it; empty or 0 = full set.
run_eval() {
  local n=0 line
  # Accept a trailing comment, as in .env.example; Compose strips it the same way.
  line=$(grep -E '^EVAL_SMOKE_CASES=[0-9]+([[:space:]]+#.*)?$' .env 2>/dev/null | tail -n1) || true
  [[ "$line" =~ ^EVAL_SMOKE_CASES=([0-9]+) ]] && n=${BASH_REMATCH[1]}
  docker compose exec -T api aiad eval --cases "$n"
}

[[ $status == ok ]] && step pull docker compose pull
[[ $status == ok ]] && step migrate docker compose run --rm migrate
[[ $status == ok ]] && step up docker compose up -d
[[ $status == ok ]] && step health health_check
[[ $status == ok ]] && { collect_images || { echo "deploy: image digests not found" >&2; status=failed; }; }
# The eval CLI lands in a later task; skip until `aiad eval` exists in the api image.
if [[ $status == ok ]] && docker compose exec -T api aiad eval --help >/dev/null 2>&1; then
  step eval run_eval
fi

printf '{"env":"%s","sha":"%s","pull":"%s","migrate":"%s","up":"%s","health":"%s","eval":"%s","images":%s,"status":"%s"}\n' \
  "$env_name" "$sha" "$pull" "$migrate" "$up" "$health" "$eval" "$images" "$status"
[[ $status == ok ]]
