---
key: AIAD-247
type: task
title: Store the request ID on audit entries
status: done
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/165
---
## Goal
Every audit entry stores the request ID of the request that caused it. The audit writer fills the request ID column of `app.audit_event` from `get_request_id()`. An entry that a worker job writes stores the request ID that AIAD-244 binds for the job. Split from AIAD-244 (PR #53 review). Follow-up of AIAD-121 (REQ-070, REQ-077).

Brief: [docs/tasks/AIAD-247.md](../../tasks/AIAD-247.md) · Requirements: REQ-070, REQ-077 · Sprint: 2 · Branch: `feat/AIAD-247-request-id-audit`

## Areas likely touched
- `backend/src/aiad/audit/writer.py` (from AIAD-160)
- `backend/tests/audit/test_audit_request_id.py`

## Acceptance checks
- Given an audit entry that an API request writes, then it stores the request ID of that request.
- Given an audit entry that a worker job writes, then it stores the request ID of the request that created the job.

## Dependencies
- AIAD-121
- AIAD-160
- AIAD-244

## Log
- 2026-11-18 (planner): created; split from AIAD-244 (PR #53 review, finding 1). Sprint 2 because it depends on AIAD-160 (sprint-2), which builds app.audit_event.
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
