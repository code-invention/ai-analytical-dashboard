---
key: AIAD-263
type: task
title: Show the approver name on the metrics screen from app.user_account
status: done
parent: AIAD-32
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1405
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/121
---
## Goal
Tech Lead decision "Option A", 2026-11-26 (AIAD-143 follow-up). REQ-020 says that the metrics screen shows the approver; AIAD-143 criterion 1 says "with name and date". The AIAD-142 API returns the approver as a user ID only. After this task, `GET /api/metrics` and `GET /api/metrics/{key}` (and the approve response) return `approverName` from `app.user_account.display_name` of the same tenant, and the "Approved by" field on the screen shows the name. No `createdByName` (data minimisation). No migration.

Brief: [docs/tasks/AIAD-263.md](../../tasks/AIAD-263.md) · Requirements: REQ-020 · Sprint: 1 · Branch: `feat/AIAD-263-metric-approver-name`

## Areas likely touched
- `backend/src/aiad/metrics/definitions.py` (join in `_VERSIONS`, CTE in `_APPROVE`, `Version`, `summarize`)
- `backend/tests/metrics/test_definitions.py`
- `docs/api/openapi.yaml` (`MetricVersion`, `MetricSummary`), `docs/architecture.md` §9 (one cell)
- `frontend/src/features/metrics/MetricsScreen.tsx`, `api.ts`, `metrics.test.tsx`, `frontend/src/strings.ts`

## Acceptance checks
- An approved metric lists `approverName` (display name) and `approvedBy` (user ID) in the list, the detail and the approve response.
- A draft, a seed row or an approver without a user account gives `approverName: null`, and the request succeeds.
- A reader of another tenant never gets a name of the first tenant.
- The screen shows the approver name and date, never the user ID; an unknown approver shows "Unknown user".

## Dependencies
- AIAD-142
- AIAD-143

## Log
- 2026-11-26 (planner): created
- 2026-11-26 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-30 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> done
