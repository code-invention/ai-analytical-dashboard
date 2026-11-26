---
key: AIAD-244
type: task
title: Carry the request ID into the worker and jobs
status: done
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/103
---
## Goal
The worker uses the same request ID as the API. The worker entrypoint calls `configure_logging`. A job stores `get_request_id()` when it is created. The worker binds the stored value with `bind_request_id` again when it runs the job. Follow-up of AIAD-121 (REQ-070, REQ-077). AIAD-247 (Sprint 2) stores the request ID on audit entries.

Brief: [docs/tasks/AIAD-244.md](../../tasks/AIAD-244.md) · Requirements: REQ-070, REQ-077 · Sprint: 1 · Branch: `feat/AIAD-244-request-id-worker-jobs`

## Areas likely touched
- worker entrypoint
- job enqueue and worker loop (`backend/src/aiad/sync/`)
- `backend/src/aiad/logging.py` (use only)

## Acceptance checks
- Given a job that an API request created, when the worker runs it, then every log line of the job carries the request ID of that request.
- Given the worker starts, then it logs JSON lines with the redaction filter.

## Dependencies
- AIAD-121
- AIAD-115
- AIAD-128

## Log
- 2026-11-17 (orchestrator): created
- 2026-11-17 (planner): Risk raised from risk:medium to risk:high: the task adds an Alembic migration to app.job (a cross-tenant table with RLS exceptions) and writes to app.audit_event (audit of personal data access). Dependencies AIAD-128 (app.job, worker entrypoint) and AIAD-160 (app.audit_event, Sprint 2) added: the job and audit code does not exist yet.
- 2026-11-18 (planner): Split (PR #53 review, finding 1): the audit-entry half moved to AIAD-247 (sprint-2, depends on AIAD-160). This item keeps the worker and job half, which depends only on AIAD-128 (sprint-1), so it stays in sprint-1. Dependency AIAD-160 removed; title and branch changed.
- 2026-11-25 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-25 (orchestrator): ready -> in_progress
- 2026-11-25 (orchestrator): in_progress -> in_review
- 2026-11-26 (orchestrator): in_review -> done
