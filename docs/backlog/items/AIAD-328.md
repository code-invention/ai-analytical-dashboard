---
key: AIAD-328
type: task
title: "Fix the flaky Firefox E2E grid test: keyboard and mouse resize save the
  same layout"
status: backlog
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal
The Firefox E2E test `frontend/e2e/grid.spec.ts:81` ("[REQ-026] [REQ-076] keyboard alone moves and resizes a widget and saves the same layout as the mouse") failed in CI on PR #211 (run 47332565990, job 145039731482) although that PR changes no frontend file. The mouse resize saved `h: 3` instead of `h: 4` within the 5 s poll. Find the root cause (drag steps, timing or a missing wait for the grid to settle) and make the test deterministic. Do not add retries or skip the test.

Other intermittent frontend failures reported by agents on 2026-12-04 under local load: the REQ-027 and REQ-020 tests in `frontend/src/features/dashboards/dashboard-filters.test.tsx` and `frontend/src/features/metrics/metrics.test.tsx` (each failed once and passed on rerun). Check them in the same task.

Requirements: REQ-026, REQ-076 · Sprint: not planned

## Areas likely touched
- `frontend/e2e/grid.spec.ts`
- `frontend/src/features/dashboards/dashboard-filters.test.tsx`, `frontend/src/features/metrics/metrics.test.tsx` (only if the cause is found there)

## Acceptance checks
- Given the grid spec, when it runs 20 times in a row on Chromium and Firefox (`--repeat-each=20`), then it passes every time.
- The test still checks that the keyboard and the mouse save the same layout (REQ-026, REQ-076).

## Dependencies

## Log
- 2026-12-04 (orchestrator): created from the PR #211 CI failure.
