---
key: AIAD-148
type: task
title: Build the WidgetRenderer for KPI, line, bar and table with accessible charts
status: done
parent: AIAD-36
labels:
  - frontend
  - risk:low
  - sprint-1
estimate: M
rank: 1450
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/55
---
## Goal
One React `WidgetRenderer` takes a spec and query result and renders a KPI tile, an ECharts line or bar chart (`aria` option, decal patterns, accessible name) or a basic table, each with a "show as table" alternative; the same component serves dashboards and the chat.

Brief: [docs/tasks/AIAD-148.md](../../tasks/AIAD-148.md) · Requirements: REQ-024, REQ-076 · Sprint: 1 · Branch: `feat/AIAD-148-widget-renderer`

## Areas likely touched
- `frontend/src/widgets/WidgetRenderer.tsx`, `widgets/KpiTile.tsx`, `widgets/EChart.tsx`, `widgets/BasicTable.tsx`
- `frontend/src/widgets/*.test.tsx`

## Acceptance checks
- Given the same spec and data, when rendered in a dashboard cell and in a chat message container, then the output is the same (REQ-024).
- Given a chart, when axe-core runs, then no serious or critical violation (REQ-076).

## Dependencies
- AIAD-146
- AIAD-105

## Log
- 2026-11-10 (planner): created
- 2026-11-18 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-18 (frontend-engineer): ready -> in_progress
- 2026-11-18 (frontend-engineer): in_progress -> in_review
- 2026-11-18 (frontend-engineer): Review finding 4 (fixed 560x320 chart size) left as is: the dashboard-grid task handles resizing.
- 2026-11-18 (orchestrator): in_review -> done
- 2026-11-23 (frontend-engineer): Review fixes (PR #55): echarts 5.6.0 has moderate advisory GHSA-fgmj-fm8m-jvvx (XSS in the lines series tooltip). Not reachable now (only LineChart and BarChart are registered, built-in tooltip). Upgrade echarts to 6.1+ before any lines series or custom tooltip formatter is used.
- 2026-11-23 (frontend-engineer): Review fixes (PR #55): the consuming tasks (dashboard grid AIAD-179 and chat, REQ-035) must add an error boundary around the lazy EChart (fall back to BasicTable) and make the chart fill its container (ResizeObserver / resize()). The chart is fixed at 560x320 here. Not implemented in this task.
