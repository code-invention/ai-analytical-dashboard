# AIAD-341: Test the resume job through process(): repeated answer timeouts to max_attempts and audit rows of both attempts

**Story:** AIAD-55 · **Requirement IDs:** REQ-055, REQ-072 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — The tests run the `agent.resume` handler of AIAD-309 as role `aiad_app` under RLS and as `aiad_worker` through the job queue, and they check the audit rows of AI activity (auth context, personal data in the audit log). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-309 (the handler, `backend/tests/agent/test_resume.py` and its Postgres fixtures)
**Branch:** `test/AIAD-341-resume-process-tests` off `development`, after AIAD-309 is merged
**ADRs:** ADR-006, Amendment 2026-12-04 and Amendment 2026-12-07 (`project/decisions/adr-006-ai-agent-framework.md`); ADR-003, Amendment 2026-12-04; ADR-007 (job queue)

## Goal
Two integration tests prove the `agent.resume` job end to end through the queue worker loop: repeated answer timeouts end the job `failed` after `max_attempts` and keep the committed decision (REQ-072), and the audit log has the `model_call` rows of every attempt (REQ-055). This task adds tests only. It changes no production code.

## Context
The Tech Lead split these two tests out of AIAD-309 on 2026-12-05 (relayed by the Orchestrator, 2026-12-07) to keep the AIAD-309 PR small. ADR-006, Amendment 2026-12-07 records the split. Read `docs/tasks/AIAD-309.md` for the handler design: steps 1 to 8, the timeout (`asyncio.timeout(settings.ai_answer_timeout_seconds)`, `ResumeTimeoutError`) and the log events.

### A first version of the tests exists
The AIAD-309 WIP commit `1a1d583` has both tests. Start from them, do not write them again:
```
git show 1a1d583:backend/tests/agent/test_resume.py
```
If the commit is not in your clone, fetch the head of the AIAD-309 PR (`git fetch origin pull/<PR number>/head`; the PR link is in `docs/backlog/items/AIAD-309.md`, field `pr`). Take these parts from the end of that file:
- the `worker_engine` fixture (role `aiad_worker`, `role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD")`);
- the helper `attempts(owner, app_engine, worker_engine, scripted, n)`: it queues one `agent.resume` job with `max_attempts = 2`, then `n` times sets `run_after = now()`, claims the job with `claim(worker_engine, "w1", ALL_LANES, ...)` and runs `process(worker_engine, {resume.KIND: handler}, claimed)`, and returns the `app.job` row after each attempt;
- `test_req072_timeouts_to_max_attempts_fail_the_job_and_keep_the_decision`;
- `test_req055_audit_rows_of_both_attempts_are_written`.

Compare them with `backend/tests/agent/test_resume.py` on `development` (merged by AIAD-309). Reuse its fixtures and helpers (`owner`, `store`, `app_engine`, `settings`, `job`, `turns`, `run_turn`, `pending_proposals`, `model`). The names can differ from the WIP; adapt the moved code to the merged names.

### Files to change
- `backend/tests/agent/test_resume.py`: add the fixture, the helper and the two tests in the Postgres section.

### Existing code to use (read these)
- Handler: `backend/src/aiad/agent/resume.py` (`KIND`, `make_resume_handler`, `ResumeTimeoutError`).
- Queue: `backend/src/aiad/sync/queue.py` (`Job`, `claim`, `fail`, `backoff`); worker loop: `backend/src/aiad/sync/worker.py` (`ALL_LANES`, `process()`); `run_job` in `backend/src/aiad/tenancy/worker.py`. `process()` stores only the exception class name in `last_error`.
- Audit: `AuditCallback` (`backend/src/aiad/audit/callback.py`) and `AuditWriter` (`backend/src/aiad/audit/writer.py`). A model call stopped by the timeout writes a `model_call` row with status `stopped`.
- Postgres fixtures: `migrated_url`, `owner_url` (`backend/tests/db/conftest.py`), `role_url` (`backend/tests/isolation/support.py`).

## Constraints
- Tests only: no change under `backend/src/`, no migration, no new dependency.
- Keep the tests fast: a slow model of a few seconds at most, and an answer timeout set low in `settings()`; `max_attempts = 2`.
- Synthetic data only (ADR-008, REQ-078): the `resume-` test tenants of the shared fixture. No real record, no secret, no `.env` value.
- The tests clean up their rows (the shared `owner` fixture wipes `app.job` and `app.audit_event` of the `resume-` tenants).
- One PR into `development`, Conventional Commits, under 400 changed lines (expected about 100).

## Out of scope
- Any change to the handler or to `propose_widget` (AIAD-309).
- The enqueue, the worker start-up and the deploy wiring (AIAD-312).
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given a model slower than the answer timeout and a job with `max_attempts = 2`, when the job runs through `process()` twice, then the job is `queued` after attempt 1 and `failed` after attempt 2, `last_error` is `ResumeTimeoutError`, and the `app.widget_proposal` row keeps status `approved` (REQ-072).
- [ ] Given a timeout on attempt 1 and success on attempt 2, when the job runs through `process()`, then the job ends `done`, and `app.audit_event` has the `model_call` rows of both attempts for the tenant and the user, in order `stopped`, `ok` (REQ-055).
- [ ] Both tests carry the requirement ID in the name and `@pytest.mark.req(...)`, and `@pytest.mark.integration`, so `node scripts/trace.mjs` links them.
- [ ] The existing tests of `test_resume.py` pass unchanged.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-341 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
