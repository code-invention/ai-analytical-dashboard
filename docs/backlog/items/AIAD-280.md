---
key: AIAD-280
type: task
title: "Freshness: pick the last finished run, test real run sequences,
  60-minute edge and role gate"
status: done
parent: AIAD-25
labels:
  - backend
  - risk:low
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/141
---
## Goal
`GET /api/freshness` reports the status of the most recently finished run per source, proven by a Postgres test of real run sequences; 60 minutes exactly counts as stale; the role gate has a frontend test. Follow-up of PR #137, whose REQUEST_CHANGES review was not addressed before the merge.

Brief: [docs/tasks/AIAD-280.md](../../tasks/AIAD-280.md) · Requirements: REQ-013, REQ-075 · Sprint: 2 · Branch: `fix/AIAD-280-freshness-last-finished-run`

## Areas likely touched
- `backend/src/aiad/api/freshness.py`, `backend/tests/api/test_freshness.py`
- `frontend/src/routes/` shell test

## Acceptance checks
- See the brief's Done when.

## Dependencies
- AIAD-156

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01: re-keyed from AIAD-279
- 2026-12-01 (orchestrator): backlog -> ready
- 2026-12-01 (backend-engineer): ready -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
