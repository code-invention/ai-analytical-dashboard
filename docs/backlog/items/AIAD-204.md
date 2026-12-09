---
key: AIAD-204
type: task
title: Add the audit log review API with OQ-05 content rules
status: done
parent: AIAD-68
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3140
pr: "363"
---
## Goal
`GET /api/admin/audit?user=&from=&to=&tool=` returns the tenant's entries; Admins without Management get metadata only (user, time, step, tool, tokens, cost, duration, status); Management of the same tenant also gets question, SQL and result summary (OQ-05 default).

Brief: [docs/tasks/AIAD-204.md](../../tasks/AIAD-204.md) · Requirements: REQ-056, REQ-055 · Sprint: 3 · Branch: `feat/AIAD-204-audit-review-api`

## Areas likely touched
- `backend/src/aiad/admin/audit.py`
- `backend/tests/admin/test_audit_review.py`

## Acceptance checks
- Given filters, when queried, then only matching entries of my tenant return (REQ-056).
- Given an Admin without Management, when an entry is opened, then question and SQL text are absent.

## Dependencies
- AIAD-160
- AIAD-125

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09: PR #363
- 2026-12-09 (orchestrator): in_review -> done
