---
key: AIAD-229
type: task
title: Show comparison period change and target gap on KPI widgets
status: done
parent: AIAD-46
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3390
pr: "394"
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
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): Design: compared against docs/design/boards/08-dashboard-templates-a-e.png (template A stat card: value, delta, sub line) and 05-components*.png (badge, form fields and validation); built from existing ui components and semantic tokens. No Artifact tool call (sprint 3 decision). The change line is neutral (arrow and text) because no metric has a known good direction.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (frontend-engineer): Design source (Tech Lead decision 2026-12-10): compared against the design Artifact files project/Dashboards.dc.html (stat card: value, mono delta beside it, sub line 'vs previous period'), project/Components.dc.html (inputs, labels, error text with icon, badge) and read the Artifact file list. project/States.dc.html and project/ds/code-invention/tokens.json were not read in this round; existing semantic tokens only. Change line is neutral (no known good direction).
- 2026-12-10 (frontend-engineer): Design check finished: project/States.dc.html read completely (empty text and field error match existing tokens), project/ds/code-invention/tokens.json read for the colour part only (first 140 of 858 lines; palette, no change needed).
- 2026-12-10 (orchestrator): Bot review APPROVE on 45e1a7ad (PR #394, review 5, after the merge of AIAD-438 with two conflicts, both sides kept). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) result field compareRows; the editor offers previous_period and previous_year only; (2) a relative comparison without a usable date range and a comparison on a snapshot metric give compareRows null with a note (compare_needs_date_range, compare_not_supported), never a batch error; the comparison is built only in POST /api/query; (3) GET /api/metrics returns supportsCompare; (4) the change line is neutral, arrow plus text; (5) one PR of about 706 changed lines. The design source follows the Tech Lead decision of 2026-12-10 (docs/plan.md, PR #400).
- 2026-12-10 (orchestrator): in_review -> done
