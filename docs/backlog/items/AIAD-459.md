---
key: AIAD-459
type: task
title: "Chat limiter follow-ups: release the lock on a client disconnect, no
  duplicate question after a first-call 429, tests for the pump error paths"
status: backlog
parent: AIAD-93
labels:
  - backend
  - risk:medium
estimate: M
---
## Goal
Four non-blocking findings of the PR #366 review (AIAD-449, APPROVE on 82b6b8e3). Line numbers are at that head.
1. Finding 1 (correctness): on a client disconnect under uvicorn (ASGI 2.3, anyio path), anyio cancels `await asyncio.wait({task})` again, so `stop()` never reaches the shielded `lock.aclose()` (`backend/src/aiad/api/chat.py` lines 127-142, `backend/src/aiad/agent/stream.py` line 199). The `BackgroundTask` then frees the lock while the turn still closes. If `pump` is cancelled while it waits on `queue.put`, `frames` is not closed until the garbage collector runs. The reviewer reproduced both. The direct path (limiter off) has the same weakness. Fix: iterate with `contextlib.aclosing(frames)`, shield cancel, wait and `lock.aclose()` as one unit, do the same in `sse_frames`, and add a test with an ASGI scope of `spec_version: "2.3"`.
2. Finding 2 (requirement): a 429 on the first provider call leaves the question in the thread checkpoint, and the session title and `updated_at` are saved already (`chat.py` line 357). A client that retries after `Retry-After` creates a duplicate question. Remove the pending input on a refusal, or write the behaviour in OpenAPI and `docs/architecture.md` section 6.
3. Finding 4 (tests): no test covers the exception and race paths of `_start_pump` (`chat.py` lines 121, 133-134, 151-154, 161): the turn raises before the first frame, the turn raises after frames, or a frame comes before the first `acquire`. Add one API test with a factory that raises while the limiter is on, and assert the status, a free lock and no task left.
4. Finding 5 (tests, acceptance check 2): `backend/tests/api/test_chat.py` line 524 shows the other tenant served only before the refusal. Add `assert (await _ask(other)).status_code == 200` after the refused request.

Not in scope: finding 3 (PR size; the Orchestrator accepted one PR).

Source: PR #366 review, findings 1, 2, 4 and 5. Requirements: REQ-081 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `backend/src/aiad/api/chat.py`, `backend/src/aiad/agent/stream.py`
- `backend/tests/api/test_chat.py`
- `docs/api/openapi.yaml`, `docs/architecture.md` section 6 (if the duplicate question stays)

## Acceptance checks
- Given the limiter on and a client that disconnects in mid-stream under an ASGI 2.3 scope, then the turn task ends and the lock is free before the response task ends (REQ-081).
- Given a first-call 429 and a retry after `Retry-After`, then the thread holds the question once, or the API contract says that it does not (REQ-081).
- Given a refused request of one tenant, then a request of another tenant still gets 200 (REQ-081).

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #366 review (findings 1, 2, 4 and 5)
