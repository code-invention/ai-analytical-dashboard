---
key: AIAD-338
type: task
title: Show the widget loading, error with Retry and not-connected states on the
  dashboard page
status: done
parent: AIAD-36
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2128
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/242
---
## Goal
On the dashboard detail page each widget shows its own state: the skeleton of its type while loading, the error state with a working Retry (it runs `/api/query` again) when its data fails, and the "not connected" empty state. `routes/dashboards/$id.tsx` passes `status`, `onRetry` and `notConnected` to `WidgetRenderer`; the Retry button no longer shows without `onRetry`. Also removes the 8 stray `aiad-318-*.png` files from `docs/design/screens/aiad-322/` (PR #228 finding 1). From review finding 1 and the Tech Lead check line on PR #229. Risk: risk:low. Estimate: M.

Brief: [docs/tasks/AIAD-338.md](../../tasks/AIAD-338.md) · Requirements: REQ-024, REQ-033, REQ-076 · Sprint: 2

## Areas likely touched
- `frontend/src/features/dashboards/useDashboardQuery.ts` (also changed by AIAD-300), `frontend/src/widgets/WidgetRenderer.tsx` and its test, `frontend/src/routes/dashboards/dashboard-filters.test.tsx`, `frontend/e2e/screens/aiad-323.spec.ts`, `frontend/e2e/screens/aiad-338.spec.ts` (new), `docs/design/screens/aiad-322/aiad-318-*.png` (deleted)
- Shared with AIAD-335: `frontend/src/routes/dashboards/$id.tsx` and `frontend/src/routes/dashboards/dashboard-route.test.tsx`. Do not batch AIAD-335 and AIAD-338 together.

## Acceptance checks
- Given a slow query, then each widget shows its skeleton with "Loading the widget data" (REQ-024, REQ-076).
- E2E: given one widget without a result, then it shows the error state; Retry sends `/api/query` again and the widget shows the data of the second response (REQ-024, REQ-076).
- Given a result with no rows and every source `not_connected`, then the widget shows "The source is not connected yet." (REQ-024).
- `docs/design/screens/aiad-322/` has no `aiad-318-*.png`.
- Board screenshots at 1280×800 and 1536×900 next to boards 06 and 08 frame A, no waiver; axe 0 serious or critical (REQ-076).
- End-to-end check: see the brief.

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
