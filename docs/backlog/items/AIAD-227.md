---
key: AIAD-227
type: task
title: "Flag projects at risk: v_project_risk and the thresholds API (Jira rules)"
status: in_progress
parent: AIAD-44
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3370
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
