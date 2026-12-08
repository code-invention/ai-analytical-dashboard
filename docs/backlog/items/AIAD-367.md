---
key: AIAD-367
type: task
title: Record connector changes in the audit log with a new step type admin_change
status: done
parent: AIAD-14
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 311.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/273
---
## Goal
Every connector change that an Admin makes writes one row in `app.audit_event` with `step_type = 'admin_change'`: the Admin, the tenant, the source, the action and the time, and never a secret (REQ-002, last criterion).

Brief: [docs/tasks/AIAD-367.md](../../tasks/AIAD-367.md) · Requirements: REQ-002, REQ-055, REQ-070 · Risk: risk:high · Estimate: S · Sprint: 2 (rank 311.5) · Branch: `feat/AIAD-367-audit-connector-changes` · Approx. lines: 180 · Tokens: ≈0.6M

## Areas likely touched
- `backend/migrations/versions/0025_audit_event.py`
- `backend/src/aiad/audit/writer.py`
- `backend/migrations/versions/`
- `backend/src/aiad/admin/audit.py`
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/agent/guard.py`
- `backend/src`

## Acceptance checks
- Given an Admin who saves access for a source without stored access, when `PUT /api/admin/connectors/{source}/credentials` returns 204, then one `admin_change` row with `tool_name = connector.access_saved`, the Admin, the tenant and `source=<name>` exists (REQ-002).
- Given stored access, when the Admin saves access again, then the row says `connector.access_replaced` (REQ-002).
- Given a changed selection, when `PUT /api/admin/connectors/{source}` saves it, then one `connector.selection_changed` row exists; given a 422, then no row exists (REQ-002).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_audit.py tests/agent`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
