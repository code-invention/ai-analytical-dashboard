---
key: AIAD-205
type: task
title: Add the AI usage API per day and month with share of cap
status: done
parent: AIAD-71
labels:
  - backend
  - risk:low
  - sprint-3
estimate: S
rank: 3150
---
## Goal
`GET /api/admin/ai-usage?granularity=day|month` sums tokens and cost from `app.audit_event` for the tenant and returns the share of the current caps.

Brief: [docs/tasks/AIAD-205.md](../../tasks/AIAD-205.md) · Requirements: REQ-059, REQ-060 · Sprint: 3 · Branch: `feat/AIAD-205-ai-usage-api`

## Areas likely touched
- `backend/src/aiad/admin/ai_usage.py`
- `backend/tests/admin/test_ai_usage.py`

## Acceptance checks
- Given audit rows, when queried, then totals per day and month match (REQ-059).
- Given a cap, when queried, then usage shows as a share of it.

## Dependencies
- AIAD-160
- AIAD-169

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review (PR #349, https://github.com/code-invention/ai-analytical-dashboard/pull/349)
- 2026-12-09 (orchestrator): in_review -> done
