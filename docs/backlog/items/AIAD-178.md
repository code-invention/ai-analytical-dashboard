---
key: AIAD-178
type: task
title: Add dashboards and widgets CRUD with layout save, view-only sharing and copy
status: done
parent: AIAD-45
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2280
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/159
---
## Goal
`GET/POST /api/dashboards`, `GET/PUT/DELETE /api/dashboards/{id}`, `PUT /api/dashboards/{id}/layout`, `POST /api/dashboards/{id}/shares` (Management users of the same tenant, view only), `POST /api/dashboards/{id}/copy`, `POST /api/dashboards/{id}/widgets`, `PUT/DELETE /api/widgets/{id}`; every save validates the spec.

Brief: [docs/tasks/AIAD-178.md](../../tasks/AIAD-178.md) · Requirements: REQ-033, REQ-026, REQ-024 · Sprint: 2 · Branch: `feat/AIAD-178-dashboards-crud-share`

## Areas likely touched
- `backend/src/aiad/api/dashboards.py`, `backend/src/aiad/dashboards/service.py`
- `backend/migrations/versions/0023_dashboards.py`
- `backend/tests/api/test_dashboards.py`

## Acceptance checks
- Given my dashboard shared with a Management user of my tenant, when that user edits it, then AIAD returns 403; when the user opens it, then it loads (REQ-033).
- Given a share target in another tenant, when shared, then AIAD returns 422.
- Given an invalid widget spec, when saved, then 422 and nothing saved (REQ-024).

## Dependencies
- AIAD-146
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (orchestrator): Follow-up (PR #159 review, low): check x + w <= 12 in LayoutBody; map IntegrityError between owner check and insert to 404/409 instead of 500.
- 2026-12-02 (orchestrator): in_review -> done
