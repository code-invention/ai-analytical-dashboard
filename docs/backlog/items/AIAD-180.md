---
key: AIAD-180
type: task
title: Build the dashboard list, create, add-widget and share screens
status: done
parent: AIAD-45
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2300
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/179
---
## Goal
Management users list their own and shared dashboards, create one, add a widget from a metric (and later a dataset), and share it view-only with Management users of the tenant.

Brief: [docs/tasks/AIAD-180.md](../../tasks/AIAD-180.md) · Requirements: REQ-033, REQ-049 · Sprint: 2 · Branch: `feat/AIAD-180-personal-dashboards-ui`

## Areas likely touched
- `frontend/src/routes/dashboards/index.tsx`, `dashboards/$id.tsx`, `frontend/src/features/dashboards/AddWidgetDialog.tsx`, `ShareDialog.tsx`
- tests next to the components

## Acceptance checks
- Given the list, when I create a dashboard and add a widget, then it is saved as mine (REQ-033).
- Given a dashboard shared with me, when opened, then edit controls are hidden.

## Dependencies
- AIAD-179

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_review
- 2026-12-02 (orchestrator): Follow-up: dataset as widget source (REQ-049) and a Management user picker for sharing; size exception accepted by the Orchestrator, about 390 lines of product code (review #179 finding 5)
- 2026-12-02 (orchestrator): in_review -> done
