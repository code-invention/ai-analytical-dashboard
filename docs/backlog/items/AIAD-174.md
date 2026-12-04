---
key: AIAD-174
type: task
title: "Run the evaluation in the deploy script: 10-case smoke on Dev, full set
  on Staging"
status: backlog
parent: AIAD-53
labels:
  - devops
  - risk:high
  - sprint-2
estimate: S
rank: 2240
---
## Goal
The deploy script runs `aiad eval` inside the environment after the health check (Dev `EVAL_SMOKE_CASES=10`, Staging and Production full synthetic set, Staging also the management set per onboarded tenant) and fails the deploy on a failed run.

Brief: [docs/tasks/AIAD-174.md](../../tasks/AIAD-174.md) · Requirements: REQ-041, REQ-080, REQ-072 · Sprint: 2 · Branch: `ci/AIAD-174-eval-in-deploy-script`

## Areas likely touched
- `deploy/deploy.sh`, `deploy/tests/*`
- `deploy/.env.example` (`EVAL_SMOKE_CASES`), `deploy/compose.yaml` (`api` environment: `AIAD_WORKER_DB_PASSWORD`), `deploy/compose.e2e.yaml` (`api.build`)
- `backend/Dockerfile` (ship `eval/cases`, set `EVAL_CASES_DIR`), `.github/workflows/deploy-dev.yml` and `.github/workflows/promote-staging.yml` (`api` build context)
- `backend/src/aiad/cli.py` (comment above `SYNTHETIC_CASES`)

## Acceptance checks
- Given an eval exit code 1, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-041).

## Dependencies
- AIAD-173
- AIAD-110

## Log
- 2026-11-10 (planner): created
- 2026-12-03 (backend-engineer): Tech Lead 2026-12-03 (PR #194 finding 1, option c): aiad eval exits 0 with a warning when no cases exist; AIAD-174 (the deploy eval step) must turn missing cases into a deploy failure once AIAD-173 adds the cases.
- 2026-12-03 (backend-engineer): PR #194 review: the deploy eval step runs aiad eval inside a container that has the worker database password (AIAD_WORKER_DB_PASSWORD) and, for --set management, the owner password (AIAD_OWNER_DB_PASSWORD). The api service in deploy/compose.yaml has neither today. With no cases the command opens no engine and exits 0, so it does not crash, but real runs need those passwords.
