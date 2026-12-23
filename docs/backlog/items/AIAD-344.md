---
key: AIAD-344
type: task
title: Run the eval as a one-off Compose service like migrate, so the api
  container no longer holds AIAD_WORKER_DB_PASSWORD
status: ready
parent: AIAD-53
labels:
  - devops
  - risk:high
estimate: S
rank: 4010
---
## Goal
IT Operations request (2026-12-07): run the deploy eval as a one-off Compose service, like `migrate`, not with `docker compose exec api`. Then the long-running `api` container no longer holds `AIAD_WORKER_DB_PASSWORD` (REQ-067, least privilege). AIAD-174 added that password to `api` only because the eval runs inside it. Risk: risk:high (deploy script, Compose file, infrastructure). Estimate: S.

Brief: [docs/tasks/AIAD-344.md](../../tasks/AIAD-344.md).

Requirements: REQ-041, REQ-067 · Sprint: not planned (rank 4010, after sprint 3; the Tech Lead assigns the sprint)

## Areas likely touched
- `deploy/compose.yaml` (a new one-off `eval` service with its own profile; `api` loses `AIAD_WORKER_DB_PASSWORD`), `deploy/deploy.sh` (`run_eval`), `deploy/tests/test_deploy.py`, `docs/runbook.md`

## Acceptance checks
- Given a deploy, when the eval step runs, then it uses the one-off service (`docker compose run --rm ...`), and the result rules of `run_eval` stay the same (no cases = failed step, non-zero exit = failed step).
- Given the running `api` container, then its environment has no `AIAD_WORKER_DB_PASSWORD`.
- End-to-end check: `cd deploy && uvx --from pytest==8.4.2 pytest -q tests && cd .. && docker compose --env-file deploy/.env.example -f deploy/compose.yaml --profile '*' config --format json | node scripts/check-compose.mjs && shellcheck deploy/deploy.sh`

## Dependencies
- AIAD-343

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): created on the IT Operations request (Dev facts of 2026-12-07, relayed by the Orchestrator). No sprint label; rank 4010. Not labelled external: the change is in our deploy/ files; IT Operations installs it.
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
