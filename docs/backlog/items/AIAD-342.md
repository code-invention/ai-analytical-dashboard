---
key: AIAD-342
type: task
title: Fix the flaky local Vitest tests of Client 360, the clients list and the
  dashboard filters
status: backlog
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3400
---
## Goal
Three Vitest files fail locally sometimes, never in CI (Tech Lead answer 5 of 2026-12-05, relayed by the Orchestrator on 2026-12-07): `frontend/src/features/client360/client360.test.tsx`, `frontend/src/features/client360/clients-list.test.tsx` and `frontend/src/routes/dashboards/dashboard-filters.test.tsx`. Reproduce the failure with repeated local runs, find the root cause and fix it. Retries, skipped tests or global timeout changes are not a fix. Risk: risk:low. Estimate: S.

Brief: [docs/tasks/AIAD-342.md](../../tasks/AIAD-342.md).

Requirements: REQ-024, REQ-027, REQ-030, REQ-076 · Sprint: 3

## Areas likely touched
- the three test files above; `frontend/src/test-setup.ts` or `frontend/vite.config.ts` only if the root cause is shared set-up

## Acceptance checks
- The PR states the root cause, with the failing test names, the error messages and the failure rate before the fix.
- 20 consecutive local runs of the Vitest suite pass after the fix.
- End-to-end check: `cd frontend && for i in $(seq 1 20); do npx vitest run src/features/client360 src/routes/dashboards/dashboard-filters.test.tsx || exit 1; done && npm test`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): re-keyed from AIAD-341
- 2026-12-07 (planner): brief written (Tech Lead answer 5, 2026-12-05, relayed by the Orchestrator on 2026-12-07); sprint-3, rank 3400.
