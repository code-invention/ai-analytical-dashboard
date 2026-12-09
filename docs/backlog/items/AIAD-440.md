---
key: AIAD-440
type: task
title: Show an updating cue on dashboard widgets while a new result loads
  (keepPreviousData)
status: backlog
labels:
  - frontend
  - risk:low
  - a11y
estimate: S
---
## Goal
After a global filter change, every dashboard widget keeps the old result on screen until the new result arrives (`placeholderData: keepPreviousData` in `useDashboardQuery.ts`, added by AIAD-192). The widget then shows the old result as ready, with no busy cue. Each widget shows an "updating" cue and sets `aria-busy` while `isPlaceholderData` is true.

Source: PR #326 review (APPROVE on e332a78c), finding 2. Requirements: REQ-076.

## Areas likely touched
- `frontend/src/features/dashboards/useDashboardQuery.ts`
- `frontend/src/features/dashboards/WidgetRenderer.tsx`

## Acceptance checks
- Given a widget with a result, when a global filter changes, then the widget has `aria-busy="true"` and a visible updating cue until the new result arrives (REQ-076).
- The old result stays visible while the new one loads (no flicker).

## Dependencies
- AIAD-192

## Log
- 2026-12-09 (orchestrator): created
