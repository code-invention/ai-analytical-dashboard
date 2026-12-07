# AIAD-354: A model call that the answer timeout cancels on the approval resume path writes no stopped audit row

**Story:** AIAD-67 · **Requirement IDs:** REQ-055, REQ-060 · **Labels:** backend · **Estimate:** S · **Sprint:** not planned (rank 4065; the Tech Lead assigns it)
**Risk:** risk:high — It changes which rows the audit log (`app.audit_event`) gets for AI activity on business and personal data. A missing row is an audit gap in production (REQ-055). The cap check reads `app.audit_event` (`backend/src/aiad/agent/guard.py`, line ~28), so the missing row also leaves the timed-out attempt out of the cost cap (REQ-060). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-341 (PR #260 adds the test with the `xfail` marker)
**Branch:** `fix/AIAD-354-resume-stopped-model-call-audit` off `development`

## Goal
When the answer timeout cancels a model call on the approval resume path, the audit log gets a `model_call` row with status `stopped`, as on the chat path (REQ-055). Then the timed-out attempt is also in the table that the cap check reads (REQ-060). A cancelled call has no token count from the provider; record the tokens that are known (0 if none) and write the choice in the PR.

## Context
- Found by the AIAD-341 engineer (PR #260), relayed by the Orchestrator on 2026-12-07.
- The resume path: `backend/src/aiad/agent/resume.py`, `make_resume_handler`, lines ~176-187. It runs `turn.graph.ainvoke(command, config)` inside `asyncio.timeout(timeout)`. When the deadline fires during a model call, only the rows `('tool_call', 'ok')` and `('question', 'stopped')` are written. The `model_call` row of the cancelled call is missing.
- Cause (langchain-core 1.8.5, `langchain_core/language_models/chat_models.py`):
  - `ainvoke` takes the non-streaming `agenerate` path, because `_should_stream` is false: no `stream=True`, no `streaming=True` and no streaming callback handler.
  - `agenerate` runs `asyncio.gather(..., return_exceptions=True)` (about line 1869) and calls `on_llm_error` only after the gather returns. A `CancelledError` skips that call, so `AuditCallback` never maps it to `stopped`.
  - The streaming path handles `CancelledError` (about line 1289). So the chat path (`backend/src/aiad/agent/stream.py`, `graph.astream_events`, line ~110) most likely has no gap. Check it with a test; do not assume it.
- The callback: `backend/src/aiad/audit/callback.py`, `AuditCallback`. `on_chat_model_start` begins a `model_call` step; `on_llm_end` and `on_llm_error` finish it; `_status()` maps `asyncio.CancelledError` to `stopped`; `_finish` is shielded, so a cancelled answer still writes its row. `on_chain_error` of the root run writes the `question` row as `stopped`.
- Tests: `backend/tests/agent/test_resume.py`, test `test_req055_the_timed_out_attempt_writes_a_stopped_model_call_row` with `@pytest.mark.xfail(strict=True, raises=AssertionError)` (added by PR #260). Its neighbour `test_req055_attempt_two_ends_done_and_writes_an_ok_model_call_row` is not xfail and must keep passing; `backend/tests/audit/test_audit.py`.

## Fix options
1. Preferred: in `AuditCallback`, when the root run ends with an error (`on_chain_error` for the root `run_id`), finish every step that began and has no end yet, with the same status (`stopped` for a `CancelledError`). This covers every path that uses the callback, and it needs no change in the resume handler.
2. Or: the resume handler finishes the open steps as `stopped` in its `TimeoutError` branch, through a method of the callback.
3. Or: make the resume path stream (as the chat path), so that langchain-core calls `on_llm_error` with the `CancelledError`.
Write the choice and the reason in the PR.

## Constraints
- Never write two rows for one step: a step that already has its end row gets no second row.
- No change to the audit table, the writer contract or the summary rules (AIAD-347 owns the input summaries).
- No new dependency; no upgrade of langchain-core in this PR.
- Synthetic data only in tests (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- The input summary text of audit rows: AIAD-347.
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given a resume whose model call the answer timeout cancels, when the handler ends, then `app.audit_event` has the `model_call` row with status `stopped`, besides the `tool_call` and `question` rows (REQ-055).
- [ ] The `xfail(strict=True, raises=AssertionError)` marker is removed from `test_req055_the_timed_out_attempt_writes_a_stopped_model_call_row` in `backend/tests/agent/test_resume.py`, and the test passes in CI (REQ-055).
- [ ] Given a chat turn whose model call the answer timeout cancels (`stream.py`), then the `model_call` row has status `stopped` exactly once. Add this test if none exists (REQ-055).
- [ ] Given a model call that ends normally, then it has exactly one `ok` row (no double row) (REQ-055).
- [ ] Tests: integration tests. Every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-055")` (or `REQ-060` for a cap test), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/audit`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-354 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
