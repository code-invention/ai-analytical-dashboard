---
key: AIAD-125
type: task
title: Add route role guards so Admin-only users get 403 on data APIs
status: done
parent: AIAD-65
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
rank: 1220
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/82
---
## Goal
FastAPI dependencies `require_management` and `require_admin` protect every router; a registry test fails if a new data route has no guard.

Brief: [docs/tasks/AIAD-125.md](../../tasks/AIAD-125.md) · Requirements: REQ-053 · Sprint: 1 · Branch: `feat/AIAD-125-route-role-guards`

## Areas likely touched
- `backend/src/aiad/auth/guards.py`
- `backend/tests/auth/test_guards.py`

## Acceptance checks
- Given an Admin without Management, when the Admin calls any dashboard, query, chat, upload or client route, then AIAD returns 403 (REQ-053).
- Given the route table, when the registry test runs, then every route except `/health` and `/api/auth/*` has a guard.

## Dependencies
- AIAD-124

## Log
- 2026-11-10 (planner): created
- 2026-11-24 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24: ready -> in_progress
- 2026-11-24: in_progress -> in_review
- 2026-11-24 (orchestrator): Malformed JSON gets 422 before the role guard; no data exposed (review #82).
- 2026-11-24 (orchestrator): in_review -> done
