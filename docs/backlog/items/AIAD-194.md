---
key: AIAD-194
type: task
title: Add the drill-down API that returns the records behind a widget value
status: done
parent: AIAD-40
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3040
pr: "370"
---
## Goal
`POST /api/query/drilldown` takes a spec, the selected value and the filters, and returns the underlying records (time entries, issues, deals) from allowlisted curated detail views, with client IDs for the Client 360 link.

Brief: [docs/tasks/AIAD-194.md](../../tasks/AIAD-194.md) · Requirements: REQ-028 · Sprint: 3 · Branch: `feat/AIAD-194-drilldown-api`

## Areas likely touched
- `backend/src/aiad/metrics/drilldown.py`, `backend/src/aiad/api/query.py`
- `backend/tests/metrics/test_drilldown.py`

## Acceptance checks
- Given a KPI value, when drilled down, then the returned records sum to the value with the same filters (REQ-028).

## Dependencies
- AIAD-147

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): risk:medium -> risk:high: personal data (AIAD-230, PR #6 review)
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-194.md.
- 2026-12-09 (planner): brief approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): PR #370
- 2026-12-09 (orchestrator): Orchestrator decisions under the Tech Lead standing instruction of 2026-12-09 (PR #370): (1) migration 0050 with the record-level views curated.v_drill_time_entry, v_drill_issue and v_drill_deal was added, because aiad_app has no SELECT on core (the brief planned no migration); (2) the PR size of about 575 lines (283 of them tests) is accepted; (3) the views grant SELECT to aiad_app and aiad_ai, as for all curated views (migration 0032, architecture section 3). For the Tech Lead in the sprint review.
- 2026-12-09 (orchestrator): in_review -> done
