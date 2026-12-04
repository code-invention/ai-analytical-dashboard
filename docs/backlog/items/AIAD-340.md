---
key: AIAD-340
type: bug
title: "Fix the flaky thread lock waiter test: it asserts task completion, not
  lock order"
status: done
parent: AIAD-55
labels:
  - backend
  - risk:low
  - sprint-2
estimate: S
---
Environment: CI; development at 890a2f6, PR #235 test from AIAD-334.

## Steps to reproduce
1. Run `backend/tests/agent/test_thread_lock.py::test_req035_a_waiter_gets_the_lock_after_the_release` in CI.
2. It failed with `assert holder.done()` -> False on PR #244 (run 47409466419) and PR #243 (run 47412123114). Development push CI was green.

## Expected / Actual
Expected: the test proves the waiter gets the lock only after the holder released it.
Actual: the advisory lock is transaction-level. COMMIT in the holder's `async with` exit releases it. The waiter can take it before the holder task ends (connection return, task completion), so `holder.done()` is legitimately False. The test asserts task completion, not lock order.

Fix: the holder sets an asyncio.Event just before it leaves the `async with`. The waiter asserts the event is set once it holds the lock. No production change.

Severity: minor

Linked story: AIAD-55, requirement: REQ-035

## Log
- 2026-12-04 (backend-engineer): created
- 2026-12-04 (backend-engineer): backlog -> in_progress
- 2026-12-04 (backend-engineer): in_progress -> in_review
- 2026-12-04 (backend-engineer): PR https://github.com/code-invention/ai-analytical-dashboard/pull/245
- 2026-12-04: re-keyed from AIAD-339
- 2026-12-04 (orchestrator): in_review -> done
