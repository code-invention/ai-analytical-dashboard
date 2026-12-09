---
key: AIAD-440
type: task
title: Show an updating cue on dashboard widgets while a new result loads
  (keepPreviousData)
status: done
parent: AIAD-37
labels:
  - frontend
  - risk:low
  - a11y
  - sprint-3
estimate: S
rank: 3047
pr: "375"
---
## Goal
After a global filter change, every dashboard widget keeps the old result on screen until the new result arrives (`placeholderData: keepPreviousData` in `useDashboardQuery.ts`, added by AIAD-192). The widget then shows the old result as ready, with no busy cue. Each widget shows an "updating" cue and sets `aria-busy` while `isPlaceholderData` is true.

Source: PR #326 review (APPROVE on e332a78c), finding 2. Requirements: REQ-076, REQ-024.

Brief: [docs/tasks/AIAD-440.md](../../tasks/AIAD-440.md) · Risk: risk:low (frontend only, no data path) · Estimate: S (≈90 lines, ≈0.5M tokens) · Sprint: 3 (rank 3047; planner 2026-12-09: a user-visible state gap, so it gets `sprint-3`)

## Areas likely touched
- `frontend/src/routes/dashboards/$id.tsx` (the widget status, line 86)
- `frontend/src/widgets/WidgetRenderer.tsx` and `frontend/src/widgets/WidgetRenderer.test.tsx`
- `frontend/src/routes/dashboards/dashboard-filters.test.tsx`
- (Corrected 2026-12-09: `WidgetRenderer.tsx` is in `frontend/src/widgets/`; `useDashboardQuery.ts` needs no change.)

## Acceptance checks
- Given a widget with a result, when a global filter changes, then the widget has `aria-busy="true"` and a visible updating cue until the new result arrives (REQ-076).
- The old result stays visible while the new one loads (no flicker).

## Dependencies
- AIAD-192

## Log
- 2026-12-09 (orchestrator): created
- 2026-12-09 (planner): Brief added; parent AIAD-37, label sprint-3, rank 3047 (planner, sprint-3 follow-ups). Shares useDashboardQuery and the dashboard route with AIAD-436 and AIAD-438: not in one batch with them.
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09: PR #375
- 2026-12-09 (orchestrator): in_review -> done
