# AIAD-344: Run the eval as a one-off Compose service like migrate, so the api container no longer holds AIAD_WORKER_DB_PASSWORD

**Story:** AIAD-53 · **Requirement IDs:** REQ-041, REQ-067 · **Labels:** devops · **Estimate:** S · **Sprint:** not planned (the Tech Lead assigns it)
**Risk:** risk:high — It changes the deploy script and the Compose file of every host (infrastructure), and the database credentials a container holds. `deploy/` is an always-check path. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-343 (the eval must pass on Dev first, so a red eval step has one cause at a time)
**Branch:** `ci/AIAD-344-eval-one-off-service` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`), ADR-003 (roles)

## Goal
The deploy script runs `aiad eval` in a one-off Compose service, the same way it runs `migrate`. The long-running `api` container no longer has `AIAD_WORKER_DB_PASSWORD` (IT Operations request, 2026-12-07; REQ-067, least privilege).

## Context
- Today (AIAD-174, `55913dd`): `deploy/deploy.sh`, `run_eval`, runs `docker compose exec -T api aiad eval --cases "$n"`. So `deploy/compose.yaml` gives the `api` service `AIAD_WORKER_DB_PASSWORD` (comment: "`aiad eval` in this container stores its run rows as the worker role (AIAD-174)"). The api process itself does not need it.
- Pattern to copy: the `migrate` service in `deploy/compose.yaml` (`<<: [*service, *api-image]`, `profiles: [migrate]`, its own `environment`, `depends_on: db`). `deploy.sh` runs it with `docker compose run --rm migrate`. Do not copy `restart: "no"`: `scripts/check-compose.mjs` allows it only for `migrate`, and `scripts/` is out of scope. Keep `restart: unless-stopped` from `*service`; `docker compose run --rm` still runs the service once and returns the exit code of the command.
- What the eval needs (read `backend/src/aiad/cli.py`, `_eval`, and `backend/src/aiad/eval/`): the database settings (`*database`), `AIAD_APP_DB_PASSWORD` (the agent tools run as `aiad_app`), `AIAD_WORKER_DB_PASSWORD` (the run rows), the AI provider settings (`*ai`), the agent limits that `build_turn_factory` reads (`AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP`, `AI_MAX_TOOL_CALLS`, `backend/src/aiad/agent/compose.py`) with the same values as the `api` service, so the eval tests the deployed limits (REQ-041), and `EVAL_CASES_DIR` (set in the image by AIAD-174). Give the new service exactly what `_eval` reads for the synthetic set, nothing more. `AIAD_OWNER_DB_PASSWORD` is for `--set management` only: do not add it.
- The eval of a deploy must test the images of that deploy: the service uses the api image with the same `IMAGE_TAG`, and it must run after `up` and `health`, as today. Check whether the synthetic run needs the running `api` service (it calls the graph in-process; it should not). Networks: unlike `migrate` (only the `internal` network, which has `internal: true` and no internet access), the eval service calls the AI provider, so it joins both `internal` and `egress`, as `api` does. Add a test that the eval service is on `egress`.
- `run_eval` result rules stay the same: a non-zero exit fails the step, and `NO_CASES_WARNING` in the output fails the step. Keep the `EVAL_SMOKE_CASES` parsing as it is.
- CI checks `deploy/compose.yaml` with `docker compose ... --profile '*' config --format json | node scripts/check-compose.mjs` (`.github/workflows/ci.yml`). Read `scripts/check-compose.mjs` to see the rules the new service must meet (do not change `scripts/`: it is a Tech Lead merge path).
- Files to change: `deploy/compose.yaml`, `deploy/deploy.sh`, `deploy/tests/test_deploy.py` (and fixtures in `deploy/tests/fixtures/`), `docs/runbook.md` (how to run the eval by hand). `deploy/.env.example` only if a variable changes.
- IT Operations installs `deploy.sh` and `compose.yaml` on the VMs after the merge. Name the files they must install in the PR body.

## Constraints
- No change to the image, the CLI or the eval logic.
- `api` keeps every variable it needs to serve requests; only `AIAD_WORKER_DB_PASSWORD` leaves it.
- No secret or `.env` value in the PR or the logs. `shellcheck deploy/deploy.sh` stays clean.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The failing injection cases: AIAD-343.
- The Staging management set and `AIAD_OWNER_DB_PASSWORD`.
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given a deploy, when the `eval` step runs, then `deploy.sh` runs the one-off service with `docker compose run --rm`, and a failed or empty eval still fails the step (tests in `deploy/tests/test_deploy.py`, REQ-041).
- [ ] `docker compose --env-file deploy/.env.example -f deploy/compose.yaml --profile '*' config --format json` shows no `AIAD_WORKER_DB_PASSWORD` under `api`, and shows it under the new service (REQ-067). The same output shows the new service on the `internal` and `egress` networks, and the same `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` and `AI_MAX_TOOL_CALLS` values as `api` (REQ-041); a test in `deploy/tests/` asserts both.
- [ ] After the merge and the IT Operations install, the Dev deploy JSON summary has `"eval":"ok"` (read it with the `deploy` skill), and `docker compose exec api env` on Dev has no `AIAD_WORKER_DB_PASSWORD` (ask the Orchestrator; IT Operations checks it). Comment the run ID on the item.
- [ ] End-to-end check: `cd deploy && uvx --from pytest==8.4.2 pytest -q tests && cd .. && docker compose --env-file deploy/.env.example -f deploy/compose.yaml --profile '*' config --format json | node scripts/check-compose.mjs && shellcheck deploy/deploy.sh`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-344 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
