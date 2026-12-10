---
key: AIAD-227
type: task
title: "Flag projects at risk: v_project_risk and the thresholds API (Jira rules)"
status: done
parent: AIAD-44
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3370
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/411
---
## Goal
`curated.v_project_risk` evaluates the Jira rules (> 20% overdue; sprint completion < 70%) with thresholds from `app.risk_threshold`; `GET /api/projects/at-risk` returns flags with rule texts; `GET/PUT /api/settings/risk-thresholds` (Management, OQ-19 default). Budget burn and margin rules are deferred.

Brief: [docs/tasks/AIAD-227.md](../../tasks/AIAD-227.md) · Requirements: REQ-032 · Sprint: 3 · Branch: `feat/AIAD-227-projects-at-risk-api`

## Areas likely touched
- `backend/migrations/versions/<NNNN>_project_risk.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/src/aiad/api/risk.py`
- `backend/tests/api/test_project_risk.py`

## Acceptance checks
- Given 25% overdue issues, when evaluated, then the project is flagged with the text of the overdue rule (REQ-032).
- Given a changed threshold, when the next evaluation runs, then it uses the new value.

## Dependencies
- AIAD-152

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-227.md.
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): (1) Migration 0057 adds app.risk_threshold (one row per tenant, percent values 1 to 100, Management reads and writes through RLS) and curated.v_project_risk. (2) Overdue issue: open (not resolved) and its sprint ended before today (Berlin time); base is all open issues of the project; flag when the share is above the threshold; no open issue means no flag. (3) Sprint completion: resolved / all issues of the last closed sprint (latest end date); flag below the threshold; no closed or an empty closed sprint means no flag. (4) A tenant without a row uses 20 and 70. (5) Both routes are Management only, as the clients routes; the view is tenant and Management scoped through core RLS. (6) PUT needs both values, 1 to 100 with two decimals, extra fields give 422, and writes one admin_change audit entry with old and new numbers. (7) The deferred budget burn and margin rules give no field and no flag; the API description says so. (8) The margin-target endpoint and the budget threshold fields leave the OpenAPI spec. (9) Projects are not filtered by status (sources use different status values); a later task can do it. (10) No ORM model for the new table, as for app.ai_cap.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Close (#411): review 2 APPROVE on 6abf9db9. Follow-ups for the planner: sprint_done joins on sprint_id only, so a sprint shared by two projects counts the other project's issues (add i.project_id = c.project_id + test); completion counts issues by current sprint (TL check: accept or sprint-history follow-up); boundary tests 20%/70%; closed-sprint tie and NULL end_date tests; view test for non-Management roles; first-save lock in PUT.
- 2026-12-10 (orchestrator): in_review -> done
