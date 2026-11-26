---
key: AIAD-142
type: task
title: Add versioned metric definitions with Management approval and the draft label
status: done
parent: AIAD-32
labels:
  - backend
  - risk:high
  - sprint-1
estimate: M
rank: 1390
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/106
---
## Goal
`app.metric_definition` (key, version, text, status draft/approved, approver, approved_at); `GET /api/metrics`, `GET /api/metrics/{key}`, `POST /api/metrics/{key}/versions` (Admin drafts), `POST …/versions/{v}/approve` (Management); the approved version stays in use until a new one is approved; seed drafts for the nine metrics.

Brief: [docs/tasks/AIAD-142.md](../../tasks/AIAD-142.md) · Requirements: REQ-020, REQ-019 · Sprint: 1 · Branch: `feat/AIAD-142-metric-definitions-approval`

## Areas likely touched
- `backend/src/aiad/metrics/definitions.py`, `backend/src/aiad/api/metrics.py`
- `backend/migrations/versions/0013_metric_definition.py`
- `backend/tests/metrics/test_definitions.py`

## Acceptance checks
- Given a draft, when a Management user approves it, then approver, date and version are saved and the status is "approved" (REQ-020).
- Given an approved definition, when an Admin edits it, then a new draft version exists and the approved one stays in use.
- Given a metric with no approved version, when the query API returns it, then it carries `"definition_status":"draft"` (REQ-019).

## Dependencies
- AIAD-140
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-25 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-26 (orchestrator): ready -> in_progress
- 2026-11-26 (orchestrator): Tech Lead decisions 2026-11-26: (1) Four-eyes rule: a user must not approve a version they created. DB: CHECK (approver IS DISTINCT FROM created_by) in 0016; API: 403 'You cannot approve a version you created.' before the UPDATE; tested with a user holding Admin and Management (f4f91ed). (2) Size +858/-23 accepted, no split. (3) Audit event on approval: no new task; noted in AIAD-160 (the task that builds app.audit_event).
- 2026-11-26 (orchestrator): in_progress -> in_review
- 2026-11-26 (orchestrator): in_review -> done
