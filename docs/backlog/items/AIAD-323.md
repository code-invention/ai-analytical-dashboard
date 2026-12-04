---
key: AIAD-323
type: task
title: "Restyle the widgets: KPI stat card, quiet charts, data table and widget
  states"
status: done
parent: AIAD-36
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2123
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/229
---
## Goal
Widgets look like the design system: a KPI widget is a stat card (label, large value, target and comparison as a status badge with a word), charts follow the quiet chart rules (legend above, `border-subtle` gridlines, mono muted axis labels, series 1 brand blue, latest bar highlighted), tables follow the DS table, and every widget has the same loading skeleton, empty state ("No data yet") and error state with retry. Today the KPI is a bare number and the states are plain text.

Brief: [docs/tasks/AIAD-323.md](../../tasks/AIAD-323.md) · Requirements: REQ-024, REQ-034, REQ-076 · Sprint: 2 · Branch: `feat/AIAD-323-widget-visuals`

## Areas likely touched
- `frontend/src/widgets/WidgetRenderer.tsx`, `KpiTile.tsx`, `EChart.tsx`, `BasicTable.tsx`, `frontend/src/lib/theme.ts` (+ `theme.test.ts`), `frontend/src/widgets/WidgetRenderer.test.tsx` and the REQ-024 snapshots (check the diff: no empty `fill`), new `frontend/e2e/screens/aiad-323.spec.ts`.

## Acceptance checks
- Given a KPI widget with value 1234.5 hours and target 1200, when it renders, then it shows "1,234.5" with the unit and a success badge "Above target" (word plus colour) (REQ-024, REQ-034, REQ-076).
- Given a bar chart, when it renders, then the legend is above, gridlines use the `border-subtle` value, axis labels use the mono font, and the chart has `role="img"` and an `aria-label` (REQ-024, REQ-076).
- Given a widget whose query returns no rows, when it renders, then it shows the "No data yet" empty state; given a failed query, then it shows the error state and "Retry" runs the query again.
- Given the REQ-024 snapshots, when they update, then every fill is a token colour and none is empty.

## Dependencies
- AIAD-313
- AIAD-314

## Log
- 2026-12-04 (planner): created (Tech Lead request 2026-12-04: UI from the design boards and real data on Dev, docs/plan.md §13)
- 2026-12-04 (planner): depends on AIAD-313 too (review of PR #209: the widget states use the shell icons package)
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): brief updated: board screenshot files in docs/design/boards/ for the screenshot check (Tech Lead, docs/plan.md §13)
- 2026-12-04 (frontend-engineer): ready -> in_progress
- 2026-12-04 (frontend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
