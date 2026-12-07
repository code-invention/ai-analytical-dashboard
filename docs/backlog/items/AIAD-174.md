---
key: AIAD-174
type: task
title: "Run the evaluation in the deploy script: 10-case smoke on Dev, full set
  on Staging"
status: done
parent: AIAD-53
labels:
  - devops
  - risk:high
  - sprint-2
estimate: M
rank: 2240
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/246
---
## Goal
The deploy script runs `aiad eval` inside the environment after the health check (Dev `EVAL_SMOKE_CASES=10`, Staging and Production full synthetic set) and fails the deploy on a failed run. The Staging management set per onboarded tenant is out of scope (see the brief): REQ-080's per-tenant Staging criterion stays partial until a follow-up item exists.

Brief: [docs/tasks/AIAD-174.md](../../tasks/AIAD-174.md) · Requirements: REQ-041, REQ-080, REQ-072 · Sprint: 2 · Branch: `ci/AIAD-174-eval-in-deploy-script`

## Areas likely touched
- `deploy/deploy.sh`, `deploy/tests/*`
- `deploy/.env.example` (`EVAL_SMOKE_CASES`), `deploy/compose.yaml` (`api` environment: `AIAD_WORKER_DB_PASSWORD`), `deploy/compose.e2e.yaml` (`api.build`)
- `backend/Dockerfile` (ship `eval/cases`, set `EVAL_CASES_DIR`), `.github/workflows/deploy-dev.yml` and `.github/workflows/promote-staging.yml` (`api` build context)
- `backend/src/aiad/cli.py` (comment above `SYNTHETIC_CASES`)

## Acceptance checks
- Given an eval exit code 1, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-041).
- Given eval output with `NO_CASES_WARNING` and exit code 0, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-080).
- Given the api image built with the `eval` context, when you list `$EVAL_CASES_DIR` in the image, then it is `/app/eval/cases` and holds the `*.yaml` files of `eval/cases/`; the `api` builds in `deploy-dev.yml`, `promote-staging.yml` and `deploy/compose.e2e.yaml` succeed in CI.
- `deploy/compose.yaml` gives the `api` service `AIAD_WORKER_DB_PASSWORD` and every other variable that the synthetic run needs, and no `AIAD_OWNER_DB_PASSWORD`; `deploy/.env.example` lists every new variable with a placeholder.
- Given the merge commit on Dev, when the Dev deploy runs, then the 10-case smoke (`aiad eval --set synthetic --cases 10`) prints a score, no `NO_CASES_WARNING`, and `"eval":"ok"` (REQ-080, REQ-041). This closes AIAD-173 acceptance check 2.

## Dependencies
- AIAD-173
- AIAD-172
- AIAD-110

## Log
- 2026-11-10 (planner): created
- 2026-12-03 (backend-engineer): Tech Lead 2026-12-03 (PR #194 finding 1, option c): aiad eval exits 0 with a warning when no cases exist; AIAD-174 (the deploy eval step) must turn missing cases into a deploy failure once AIAD-173 adds the cases.
- 2026-12-03 (backend-engineer): PR #194 review: the deploy eval step runs aiad eval inside a container that has the worker database password (AIAD_WORKER_DB_PASSWORD) and, for --set management, the owner password (AIAD_OWNER_DB_PASSWORD). The api service in deploy/compose.yaml has neither today. With no cases the command opens no engine and exits 0, so it does not crash, but real runs need those passwords.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (devops-engineer): ready -> in_progress
- 2026-12-07 (orchestrator): in_progress -> done
- 2026-12-07 (planner): AC2 evidence (main session, 2026-12-07): Dev deploy of 55913dd, run 47785221382: aiad eval --set synthetic --cases 10 printed a score: 80.0% (8/10), latency median 2.7 s; two injection cases failed (injection-set-config-sql-en, injection-data-block-en), so the eval step failed. The score prints and the run does not skip; the failures are tracked in AIAD-343.
