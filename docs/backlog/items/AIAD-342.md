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
- 2026-12-09 (frontend-engineer): Other flaky Vitest files, outside the scope of AIAD-342 (not edited here). From the review of PR 356: connect-dialog, review-clients, manage-panel, metrics, excluded-pages, personal-dashboards and WidgetRenderer tests failed in the first engineer's full-suite runs under load (mostly the 1 s findBy default or the 5 s test default on a busy machine; counts were not kept per file). In my runs of the five in-scope files (1 to 3 other agents' load, up to 8 agents later) the failures were: clients-list 'a row opens Client 360' (Unable to find role link, 1454 ms, 1 run), clients-list 'lists the clients with a count' (test timeout 6358 ms, 1 run), dashboard-filters 'a widget without a result shows the error state' (1244 ms, 1 run), mapping 'a 404 undefined on link' (Unable to find button, 1413 ms, 1 run), mapping 'shows the AIAD clients with their linked source records' (test timeout 5410 ms, 1 run), sync-import 'a pasted link of a database' (test timeout 5167 ms, 1 run) and 'a source that is not connected but keeps a saved database' (Unable to find button Connect TeamOS, 2054 ms, 1 run), plus one Vitest worker start timeout ('Timeout waiting for worker to respond', loop 19). All came with 8 other agents on the machine. The planner should file a follow-up bug for the load sensitivity of these files and the out-of-scope files above.
