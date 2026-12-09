---
key: AIAD-229
type: task
title: Show comparison period change and target gap on KPI widgets
status: ready
parent: AIAD-46
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3390
---
## Goal
KPI widgets with `compare_to` and `target` show the change against the comparison period and the gap to the target with arrows and text, not color alone; the widget editor sets both; the compiler returns the comparison value.

Brief: [docs/tasks/AIAD-229.md](../../tasks/AIAD-229.md) · Requirements: REQ-034, REQ-076 · Sprint: 3 · Branch: `feat/AIAD-229-kpi-compare-target`

## Areas likely touched
- `frontend/src/widgets/KpiTile.tsx`, widget editor; `backend/src/aiad/metrics/compiler.py` (compare_to)
- tests in both packages

## Acceptance checks
- Given compare_to "previous month" and a target, when shown, then change and gap appear with symbols and text (REQ-034).

## Dependencies
- AIAD-148
- AIAD-147
- AIAD-180

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): brief names the design boards and the accessibility rule under Constraints (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
