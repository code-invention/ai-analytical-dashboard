---
key: AIAD-227
type: task
title: "Flag projects at risk: v_project_risk, thresholds and margin targets API"
status: backlog
parent: AIAD-44
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 3370
---
## Goal
`curated.v_project_risk` evaluates the rules (budget burn >= 90%; burn > 15 pp ahead of elapsed time; margin below target; > 20% overdue; sprint completion < 70%) with thresholds from `app.risk_threshold` and targets from `app.margin_target`; `GET /api/projects/at-risk` returns flags with rule texts; `GET/PUT /api/settings/risk-thresholds` and `PUT /api/projects/{id}/margin-target` (Management, OQ-19 default).

Brief: [docs/tasks/AIAD-227.md](../../tasks/AIAD-227.md) · Requirements: REQ-032 · Sprint: 3 · Branch: `feat/AIAD-227-projects-at-risk-api`

## Areas likely touched
- `backend/migrations/versions/0030_project_risk.py`
- `backend/src/aiad/api/risk.py`
- `backend/tests/api/test_project_risk.py`

## Acceptance checks
- Given burn 92%, when evaluated, then the project is flagged with the text "Budget burn ≥ 90%" (REQ-032).
- Given no margin target, when evaluated, then the margin rule does not apply.
- Given a changed threshold, when the next evaluation runs, then it uses the new value.

## Dependencies
- AIAD-152
- AIAD-141

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
