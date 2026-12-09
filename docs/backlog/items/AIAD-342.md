---
key: AIAD-342
type: task
title: Fix the flaky local Vitest tests of Client 360, the clients list and the
  dashboard filters
status: in_review
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3400
---
## Goal
Three Vitest files fail locally sometimes, never in CI (Tech Lead answer 5 of 2026-12-05, relayed by the Orchestrator on 2026-12-07): `frontend/src/features/client360/client360.test.tsx`, `frontend/src/features/client360/clients-list.test.tsx` and `frontend/src/routes/dashboards/dashboard-filters.test.tsx`. Reproduce the failure with repeated local runs, find the root cause and fix it. Retries, skipped tests or global timeout changes are not a fix. If 20 or more runs (alone and under load) do not reproduce it, record the runs as a comment on this item and escalate to the Orchestrator; no guessed fix. Risk: risk:low. Estimate: S.

Parent AIAD-42 covers REQ-030 (the two Client 360 files). `dashboard-filters.test.tsx` covers REQ-024 and REQ-027 (AIAD-36).

Known evidence (2026-12-07): three agents saw full `npm test --prefix frontend` runs on the Windows host fail 1 or 2 tests, a different one each run (client360 "a fully linked client ... passes axe" with the 5 s chart timeout, clients-list, dashboard-filters). Each file passes alone.

Brief: [docs/tasks/AIAD-342.md](../../tasks/AIAD-342.md).

Requirements: REQ-024, REQ-027, REQ-030, REQ-076 · Sprint: 3

## Areas likely touched
- the three test files above; `frontend/src/test-setup.ts` or `frontend/vite.config.ts` only if the root cause is shared set-up

## Acceptance checks
- The PR states the root cause, with the failing test names, the error messages and the failure rate before the fix.
- 20 consecutive local runs of the whole Vitest suite and one run under load (`--maxWorkers` above the CPU count) pass after the fix.
- End-to-end check: `cd frontend && for i in $(seq 1 20); do npx vitest run || exit 1; done && npx vitest run --maxWorkers=$(( $(node -p "require('os').availableParallelism()") * 2 )) && npm test`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): re-keyed from AIAD-341
- 2026-12-07 (planner): brief written (Tech Lead answer 5, 2026-12-05, relayed by the Orchestrator on 2026-12-07); sprint-3, rank 3400.
- 2026-12-07 (planner): review of PR #250 (16291ba): fetch-stub hypothesis removed (all three files unstub in afterEach); no-reproduction path and the known evidence of 2026-12-07 added; end-to-end check loops the whole suite plus one loaded run; parent scope noted.
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (planner): AIAD-328 is deleted (replaced by AIAD-441 for the E2E grid test). Its Vitest note: frontend/src/features/metrics/metrics.test.tsx also failed once under local load on 2026-12-04 (REQ-020); check it in the same repeated runs.
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (frontend-engineer): PR: https://github.com/code-invention/ai-analytical-dashboard/pull/356
