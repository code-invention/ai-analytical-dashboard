---
key: AIAD-179
type: task
title: Build the dashboard grid with drag, resize and keyboard move and resize
  controls
status: done
parent: AIAD-38
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2290
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/166
---
## Goal
react-grid-layout renders the dashboard; editors drag and resize widgets; each widget has keyboard controls (move up/down/left/right, grow, shrink) with visible focus and announcements; the layout saves through `PUT /api/dashboards/{id}/layout`.

Brief: [docs/tasks/AIAD-179.md](../../tasks/AIAD-179.md) · Requirements: REQ-026, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-179-dashboard-grid-keyboard`

## Areas likely touched
- `frontend/src/features/dashboards/DashboardGrid.tsx`, `dashboards/WidgetFrame.tsx`
- tests next to the components; `frontend/e2e/grid.spec.ts`

## Acceptance checks
- Given only a keyboard, when a user moves and resizes a widget, then the saved layout equals the mouse result (REQ-026).
- Given a shared (view-only) dashboard, when opened, then no move or resize control is shown.

## Dependencies
- AIAD-279
- AIAD-178
- AIAD-148

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (planner): Depends on AIAD-279 (design tokens theme), so this task builds on the token theme (Tech Lead 2026-12-01).
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (frontend-engineer): ready -> in_progress
- 2026-12-02 (frontend-engineer): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
