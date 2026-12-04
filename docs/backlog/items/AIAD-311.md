---
key: AIAD-311
type: task
title: Remove the stale proposal branch and docstring in agent/stream.py
status: backlog
parent: AIAD-54
labels:
  - backend
  - risk:low
estimate: S
---
## Goal
Since PR #204 (AIAD-302), `_with_proposals` in `backend/src/aiad/api/chat.py` emits the `proposal` event from the checkpoint interrupts. `propose_widget` pauses with `interrupt()` and returns no tool result, so the `"proposal"` key in the `on_tool_end` loop of `_events` (`backend/src/aiad/agent/stream.py`, `for key in ("widget", "proposal")`) never fires. Remove that branch and update the module docstring: a tool result carries `widget`, not `proposal`, and the `proposal` event comes from `api/chat.py`. No behaviour change.

Requirements: REQ-042 · Sprint: not planned

## Areas likely touched
- `backend/src/aiad/agent/stream.py`
- `backend/tests/agent/test_stream.py` (only if a test relies on a tool-result `proposal`)

## Acceptance checks
- Given a tool result with a `widget` key, when the stream runs, then it still emits the `widget` event.
- Given a dashboard chat turn that pauses in `propose_widget`, when it ends, then exactly one `proposal` event is emitted (from `api/chat.py`) before `done` (REQ-042).
- `cd backend && uv run pytest -q tests/agent/test_stream.py tests/api/test_chat.py` passes.

## Dependencies

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session). Follow-up of PR #204.
