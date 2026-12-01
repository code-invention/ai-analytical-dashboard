---
key: AIAD-156
type: task
title: "Show sync status and data freshness: GET /api/freshness and the header
  indicator"
status: done
parent: AIAD-25
labels:
  - frontend
  - risk:low
  - sprint-2
estimate: M
rank: 2060
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/137
---
## Goal
Vertical slice: `GET /api/freshness` returns the last successful sync time and last status per source of the active tenant; a header indicator on every data page shows them and a text warning when a source failed or is older than 60 minutes.

Brief: [docs/tasks/AIAD-156.md](../../tasks/AIAD-156.md) · Requirements: REQ-013, REQ-075, REQ-036 · Sprint: 2 · Branch: `feat/AIAD-156-freshness-indicator`

## Areas likely touched
- `backend/src/aiad/api/freshness.py`, `backend/tests/api/test_freshness.py`
- `frontend/src/components/FreshnessIndicator.tsx`, `FreshnessIndicator.test.tsx`

## Acceptance checks
- Given a source synced 70 minutes ago, when a page loads, then the indicator shows a warning with text, not only color (REQ-013).
- Given a user of tenant A, when it calls the endpoint, then it sees only tenant A sources.

## Dependencies
- AIAD-138
- AIAD-126

## Log
- 2026-11-10 (planner): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (backend-engineer): backlog -> in_progress
- 2026-12-01 (orchestrator): in_progress -> in_review
- 2026-12-01 (orchestrator): in_review -> done
