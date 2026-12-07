---
key: AIAD-354
type: bug
title: A model call that the answer timeout cancels on the approval resume path
  writes no stopped audit row
status: backlog
parent: AIAD-67
labels:
  - backend
  - risk:high
estimate: S
rank: 4065
---
Linked story: AIAD-67 · Requirements: REQ-055, REQ-060

Environment: all environments (code path), `development` at c724c34, langchain-core 1.8.5; found by the AIAD-341 engineer in the tests of PR #260 (branch `test/AIAD-341-resume-process-tests`, CI run 47821527955).

## Steps to reproduce
1. Pause a chat turn on `propose_widget` and decide the proposal, so that the `agent.resume` job runs (`backend/src/aiad/agent/resume.py`).
2. Let the answer timeout (`asyncio.timeout` around `turn.graph.ainvoke`) fire while a model call runs.
3. Read the rows of the run in `app.audit_event`.

## Expected / Actual
Expected: a `model_call` row with status `stopped` for the cancelled call, besides the `tool_call` and `question` rows (REQ-055).
Actual: only `('tool_call', 'ok')` and `('question', 'stopped')`. `ainvoke` takes the non-streaming `agenerate` path; its `asyncio.gather(..., return_exceptions=True)` calls `on_llm_error` only after the gather returns, so a `CancelledError` skips it and `AuditCallback` never writes `stopped`.

Severity: major

Brief: [docs/tasks/AIAD-354.md](../../tasks/AIAD-354.md). Requirements: REQ-055, REQ-060 · Risk: risk:high (audit gap for AI activity on business and personal data; the timed-out attempt is also left out of the cost cap) · Estimate: S · Sprint: not planned (rank 4065; the Tech Lead assigns it)

## Acceptance checks
- Given a resume whose model call the answer timeout cancels, then `app.audit_event` has the `model_call` row with status `stopped`.
- The `xfail(strict=True, raises=AssertionError)` marker is removed from `test_req055_the_timed_out_attempt_writes_a_stopped_model_call_row` in `backend/tests/agent/test_resume.py`, and the test passes in CI.
- End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/audit`

## Dependencies
- AIAD-341

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): Created at the request of the Orchestrator (review round 1 of PR #263, 2026-12-07) from the AIAD-341 engineer's finding. risk:high (audit gap, REQ-055). No sprint label; rank 4065. It depends on AIAD-341, because PR #260 adds the xfail test that this fix turns green.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: option (a), AIAD-341 merges with the strict xfail; AIAD-354 closes the REQ-055 stopped gap.
