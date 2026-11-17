---
key: AIAD-244
type: task
title: Carry the request ID into the worker, jobs and audit entries
status: backlog
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
---
## Goal
The worker and the audit trail use the same request ID as the API. The worker entrypoint calls `configure_logging` and `bind_request_id`. A job or an audit entry stores `get_request_id()` when it is created. The worker binds the stored value again when it runs the job. Follow-up of AIAD-121 (REQ-070, REQ-077).

Brief: [docs/tasks/AIAD-244.md](../../tasks/AIAD-244.md) · Requirements: REQ-070, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-244-request-id-worker-jobs-audit`

## Areas likely touched
- worker entrypoint
- job and audit tasks
- `backend/src/aiad/logging.py` (use only)

## Acceptance checks
- Given a job that an API request created, when the worker runs it, then every log line of the job carries the request ID of that request.
- Given an audit entry, then it stores the request ID of the request that caused it.
- Given the worker starts, then it logs JSON lines with the redaction filter.

## Dependencies
- AIAD-121
- AIAD-115
- AIAD-128
- AIAD-160

## Log
- 2026-11-17 (orchestrator): created
- 2026-11-17 (planner): Risk raised from risk:medium to risk:high: the task adds an Alembic migration to app.job (a cross-tenant table with RLS exceptions) and writes to app.audit_event (audit of personal data access). Dependencies AIAD-128 (app.job, worker entrypoint) and AIAD-160 (app.audit_event, Sprint 2) added: the job and audit code does not exist yet.
