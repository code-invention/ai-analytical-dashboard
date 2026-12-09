---
key: AIAD-461
type: task
title: "Standard dashboards notice: test for a deleted dashboard after a done
  seed job, the AIAD-378 waiting-text screenshots, no wrong text before the
  connectors load"
status: backlog
parent: AIAD-359
labels:
  - backend
  - frontend
  - risk:low
estimate: S
---
## Goal
Non-blocking findings of the PR #371 review (AIAD-433, APPROVE on 9e023623):
1. Finding 1: the brief case "a `done` seed job and an Admin who deleted one standard dashboard gives the state `none`, the neutral text and Create now" has no test. `_state` (`backend/src/aiad/admin/prebuilt_dashboards.py` lines 31-37) handles it. Add a `[REQ-094]` backend test: seed, mark the job `done`, delete one dashboard, assert that `GET` returns `none`, then assert that an incremental sync success queues no new seed job.
2. Finding 3: `docs/design/screens/aiad-378/none-1280.png` and `none-200pct.png` now show the Create now state (change at `frontend/e2e/screens/aiad-378.spec.ts` lines 44-45). No e2e test and no screenshot covers the waiting text in state `none` now. Add a `none` case with a connector that has not imported yet, and restore the waiting-text images.
3. Finding 4 (REQ-076): on the first load, the prebuilt state can come before `connectors.data`. While the connectors load, `importDone` is false (`frontend/src/features/data-sources/DataSources.tsx` line 56). A tenant whose import is finished then sees the waiting text for a moment, and the live region (`StandardDashboardsNotice.tsx` line 24) can announce it. Choose the text, or render the notice, only after the connectors have loaded.
4. Finding 5 (nit, optional): "Create now" has no keyboard e2e test with axe, as "Try again" has (`aiad-378.spec.ts` lines 75-88).

Not in scope: finding 2 (screenshots in the PR body of a merged PR).

Source: PR #371 review, findings 1, 3, 4 and 5. Requirements: REQ-094, REQ-076 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/tests/admin/test_prebuilt_dashboards.py`
- `frontend/src/features/data-sources/DataSources.tsx`, `StandardDashboardsNotice.tsx` and their tests
- `frontend/e2e/screens/aiad-378.spec.ts`, `docs/design/screens/aiad-378/`

## Acceptance checks
- Given a done seed job and one deleted standard dashboard, then the state is `none` and a sync success queues no new seed job (REQ-094).
- Given a tenant with a finished import, when the Data sources page loads, then the waiting text is never shown or announced (REQ-076).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #371 review (findings 1, 3, 4 and 5)
