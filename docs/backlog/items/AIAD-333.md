---
key: AIAD-333
type: task
title: "Load the settings of owner-role CLI commands on Staging: check the app
  DB password and the session secret where they are used, not in every Settings
  load"
status: done
labels:
  - backend
  - devops
  - risk:high
  - sprint-2
estimate: S
rank: 2095
---
## Goal
Bug since AIAD-315 (PR #211), root cause older. Outside dev, `Settings._require_db_password_outside_dev` (`backend/src/aiad/config.py:98-104`) requires `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` at every settings load. The `migrate` and `worker` services in `deploy/compose.yaml` get neither, so on Staging `aiad data-status` (run by `deploy/deploy.sh`), `aiad seed-dashboards`, `aiad moco-areas`, `aiad tenant-groups` and, by the code, the worker fail at start. The deploy does not fail: it degrades to `"data": null` with a warning, and the worker restarts. Fix: check each value where it is used (`database_url()`, `create_app`), as `owner_database_url()` already does; no secret goes to containers that do not use it.

Brief: [docs/tasks/AIAD-333.md](../../tasks/AIAD-333.md) · Requirements: REQ-062, REQ-068, REQ-070, REQ-013, REQ-058, REQ-066 · Sprint: 2 · Branch: `fix/AIAD-333-staging-settings-checks`

## Areas likely touched
- `backend/src/aiad/config.py`, `backend/src/aiad/main.py`
- `backend/tests/test_config.py`, `backend/tests/test_health.py`, `backend/tests/ops/test_cli.py`, `backend/tests/tenancy/test_context.py`
- No change in `deploy/` or `scripts/` (stop and tell the Orchestrator if one is needed).

## Acceptance checks
- Given `AIAD_ENV=staging` and only the `migrate` variables, when `aiad data-status` runs, then it exits 0 and prints one JSON line (REQ-013, REQ-058).
- Given `AIAD_ENV=staging` and only the `worker` variables, when the worker loads its settings and worker URL, then no error is raised (REQ-066).
- Given `AIAD_ENV` staging or production and an empty app password or session secret, when the API starts (`create_app`), then it refuses with the variable name and no value (REQ-062, REQ-068, REQ-070).
- Given the next Staging deploy after the merge, when the Orchestrator reads the summary, then `data` is not `null` and the worker runs with a stable restart count.

## Dependencies
- none

## Related
- AIAD-329 (data-status JSON validation in `deploy.sh`): same `data` block, other cause and other files; keep separate.

## Log
- 2026-12-04 (planner): created
- 2026-12-04: re-keyed from AIAD-332
- 2026-12-04 (planner): brief written (bug report from the Orchestrator, verified in the code on development)
- 2026-12-04 (planner): backlog -> ready
- 2026-12-04 (orchestrator): ready -> done
