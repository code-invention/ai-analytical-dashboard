---
key: AIAD-334
type: task
title: Add the agent thread lock and the per-model-call cap hook
status: done
parent: AIAD-55
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/235
---
## Goal
Two building blocks for the approval resume, with tests and no runtime change: the per-thread advisory lock `agent/thread_lock.py` (`thread_lock`, `ThreadBusyError`), and an optional `before_model` hook in `build_graph` with a `cap_each_model_call` switch in the turn factory, so a resumed turn checks the cost cap right before each model call. Risk: risk:medium. Estimate: M.

Split from AIAD-309 after the review of planning PR #226 (2026-12-04), because AIAD-309 was size L. This split moves the lock to a predecessor task of AIAD-309; PR #234 (open, Tech Lead merge path) proposes to change ADR-006, Amendment 2026-12-04 to name AIAD-334 for the lock module; until it merges, the ADR still names AIAD-309. The design does not change.

Brief: [docs/tasks/AIAD-334.md](../../tasks/AIAD-334.md) · Requirements: REQ-035, REQ-060, REQ-081 · Sprint: 2

## Areas likely touched
- `backend/src/aiad/agent/thread_lock.py` (new), `backend/src/aiad/agent/graph.py` (`before_model`), `backend/src/aiad/agent/compose.py` (`cap_each_model_call`)
- `backend/tests/agent/test_thread_lock.py` (new), `backend/tests/agent/test_graph.py`, `backend/tests/agent/test_compose.py`

## Acceptance checks
- Given a held lock, when a second holder tries once (`wait_seconds=0`), then it gets `ThreadBusyError` at once; with a wait longer than the hold, it gets the lock (REQ-035).
- Given two different threads, then neither lock blocks the other; after a normal exit, an exception or a cancellation, the lock is free (REQ-035).
- Given `before_model` that raises, when the turn would call the model, then the model gets no call; with the default `None`, the existing graph tests pass unchanged (REQ-060, REQ-081).
- Given `cap_each_model_call=True` and a tenant at its cap, then the provider gets no call (REQ-060, REQ-081).
- End-to-end check: `cd backend && uv run pytest -q tests/agent/test_thread_lock.py tests/agent/test_graph.py tests/agent/test_compose.py tests/api/test_chat.py`

## Dependencies
- None.

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (planner): Created by the planner from the second review of PR #226 (2026-12-04): split from AIAD-309.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): Tech Lead decisions 2026-12-04 recorded in AIAD-309 and AIAD-312 (lock wait bound, no fair-share limiter); no change to this brief.
- 2026-12-04 (planner): PR #234 (open, Tech Lead merge path) proposes that the ADR-006 amendment names AIAD-334 for agent/thread_lock.py; item and brief text updated.
- 2026-12-04 (backend-engineer): ready -> in_progress
- 2026-12-04 (backend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
