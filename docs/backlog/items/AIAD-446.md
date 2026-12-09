---
key: AIAD-446
type: task
title: "Sync worker nits: assert the save order of the throttled budget
  snapshot, and log teamos_excluded_purged only when rows were deleted"
status: backlog
parent: AIAD-20
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
Two small findings in the sync worker:
1. `backend/tests/sync/test_factories.py:637` checks `any(s.throttled_until is not None ...)`. That proves a throttled snapshot was saved, but not that it was saved before the wait ended. Assert the order: `saved[0].throttled_until is not None and saved[1].throttled_until is None`. Source: PR #335 review (APPROVE on 1589d5f9), finding 1.
2. `backend/src/aiad/sync/reconcile.py:324` logs `teamos_excluded_purged` on every paused reconcile, also with all-zero counts. Log it only when the purge deleted rows (`any(p.raw or p.core for p in purged.values())`), and keep the test that asserts the log for a real purge. Source: PR #328 review (APPROVE on 3c1c9e07), finding 3.

Requirements: REQ-011, REQ-057, REQ-077 · Not planned in a sprint (nits; no brief).

## Areas likely touched
- `backend/tests/sync/test_factories.py`
- `backend/src/aiad/sync/reconcile.py`, `backend/tests/sync/test_reconcile.py`

## Acceptance checks
- Given one 429 answer, then the first saved snapshot has `throttled_until` set and the next one has none (REQ-011).
- Given a paused reconcile that deletes nothing, then no `teamos_excluded_purged` line is logged; given one that deletes rows, then the line has the counts and no page ID (REQ-057, REQ-077).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #335 and PR #328 reviews
