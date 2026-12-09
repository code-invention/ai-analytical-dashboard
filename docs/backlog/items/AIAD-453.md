---
key: AIAD-453
type: task
title: "Registry links: API test for the Already linked 409, lock-wait tests
  without sleeps, the old lock-timeout test, and the reconcile unlink without
  the link lock"
status: backlog
parent: AIAD-29
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
Four findings of the PR #346 review (AIAD-417, APPROVE on ca5d27e8), none blocking:
1. Finding 1 (test gap): no API test covers the new branch "code -3 → 409 Already linked" in `backend/src/aiad/admin/links.py` (line 51). Add a test in `backend/tests/admin/test_links.py`: link the source record, add a pending suggestion for another client, POST `/confirm`, then assert 409 with the title "Already linked".
2. Finding 2 (brief gap): `test_req017_a_delete_that_starts_while_a_link_is_in_flight_waits_for_its_commit` (`backend/tests/admin/test_registry.py`, line 529) still expects a lock timeout. It proves nothing specific to AIAD-417. Remove it, or assert that the waiting delete returns 0 and leaves no `core.source_ref` row.
3. Finding 3 (test robustness): `join(timeout=0.7)` (line 604) and `time.sleep(0.4)` (lines 716 and 718) depend on timing. On a slow runner a test can pass falsely or fail without a deadlock. Poll `pg_stat_activity` or `pg_locks` until the waiting backend shows `wait_event_type = 'Lock'`.
4. Finding 4 (out of scope of AIAD-417): `_UNLINK` and `_UNLINK_SOURCE` in `backend/src/aiad/sync/reconcile.py` (lines 149-160) delete `core.source_ref` and `core.link_suggestion` rows without the registry row lock or the advisory link lock. A link that runs during a reconcile delete can leave a `core.source_ref` row for a source record that no longer exists. Take the same lock order as migration 0048 (registry row, then the advisory link lock, then the rows), or show why the orphan cannot happen.

Points 1 to 3 change tests only (risk:low). Point 4 changes how the reconcile deletes link rows, so the item is risk:high. The planner can split point 4 out.

Source: PR #346 review, findings 1 to 4. Requirements: REQ-017, REQ-009 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/tests/admin/test_links.py`, `backend/tests/admin/test_registry.py`
- `backend/src/aiad/sync/reconcile.py`, `backend/tests/sync/test_reconcile.py`

## Acceptance checks
- Given a source record that is linked already, when an Admin confirms a suggestion for another client, then the API answers 409 "Already linked" (REQ-017).
- Given a link and a reconcile delete of the same source record at the same time, then no `core.source_ref` row is left for a deleted source record (REQ-017, REQ-009).
- The lock-wait tests wait for a lock state, not for a fixed time.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #346 review (findings 1 to 4)
