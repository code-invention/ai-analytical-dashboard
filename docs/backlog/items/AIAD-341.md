---
key: AIAD-341
type: task
title: "Test the resume job through process(): repeated answer timeouts to
  max_attempts and audit rows of both attempts"
status: done
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 309.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/260
---
## Goal
Two integration tests for the `agent.resume` job of AIAD-309, run through the queue worker loop `process()`: repeated answer timeouts end the job `failed` after `max_attempts` with `last_error = 'ResumeTimeoutError'` and keep the committed decision (REQ-072), and the audit log has the `model_call` rows of both attempts (REQ-055). Tests only. Risk: risk:high. Estimate: S.

Split out of AIAD-309 by TL decision 2026-12-05 (relayed by the Orchestrator, 2026-12-07), to keep the AIAD-309 PR under 400 changed lines (ADR-006, Amendment 2026-12-07). A first version of both tests is in the AIAD-309 WIP commit 1a1d583.

Brief: [docs/tasks/AIAD-341.md](../../tasks/AIAD-341.md).

Requirements: REQ-055, REQ-072 · Sprint: 2

## Areas likely touched
- `backend/tests/agent/test_resume.py` (the `worker_engine` fixture, the `attempts()` helper and two Postgres tests)

## Acceptance checks
- Given a model slower than the answer timeout and `max_attempts = 2`, when the job runs through `process()` twice, then it is `queued` after attempt 1 and `failed` after attempt 2 with `last_error = 'ResumeTimeoutError'`, and the proposal stays `approved` (REQ-072).
- Given a timeout on attempt 1 and success on attempt 2, then the job ends `done` and `app.audit_event` has the `model_call` rows `stopped` and `ok` for the tenant and the user (REQ-055).
- End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py`

## Dependencies
- AIAD-309

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): follow-up of AIAD-309 on TL decision 2026-12-05 (relayed by the Orchestrator, 2026-12-07); brief written; rank 309.5 (right after AIAD-309).
- 2026-12-07: backlog -> ready (dependencies done)
- 2026-12-07: ready -> in_progress
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (backend-engineer): The REQ-055 stopped-row test is xfail(strict=True, raises=AssertionError) because a model call cancelled by the answer timeout writes no stopped model_call row (production gap, bug item AIAD-354). The attempt 2 ok row is tested without xfail.
- 2026-12-07 (backend-engineer): Tech Lead 2026-12-07 via main session: option (a). AIAD-341 merges with test_req055_the_timed_out_attempt_writes_a_stopped_model_call_row as xfail(strict=True); bug AIAD-354 (REQ-055, REQ-060) closes the gap.
- 2026-12-07 (orchestrator): in_review -> done
