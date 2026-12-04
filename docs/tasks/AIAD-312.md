# AIAD-312: Wire the approval resume job: enqueue, worker registration and deploy

**Story:** AIAD-55 · **Requirement IDs:** REQ-012, REQ-035, REQ-043, REQ-055, REQ-067, REQ-068 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — It turns on the agent turn after a widget approval in production, gives the `worker` service the `aiad_app` database password (infrastructure and production config), and changes `deploy/compose.yaml` and `deploy/.env.example`, which are always-check paths. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014, amended 2026-12-02 and 2026-12-03).
**Depends on:** AIAD-309 (the handler), AIAD-176 (the decision transaction), and the ADR-003 amendment PR (see below; it must merge first)
**Branch:** `feat/AIAD-312-resume-wiring` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`, needs an amendment), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)
**Origin:** Split from AIAD-309 after the PR #206 review (2026-12-04).

## Goal
After a user approves or rejects a widget proposal, the decision transaction enqueues one durable `agent.resume` job, and the `worker` runs the AIAD-309 handler for it. A process restart never loses the resume, the job never takes capacity from sync work, a chat turn and a resume never run on one thread at the same time, and `GET /api/approvals` changes no state.

## Before you start: ADR-003 amendment (separate PR, Tech Lead merge path)
ADR-003 line 15 says: `aiad_app` (API), `aiad_worker` (sync and jobs). With option (i) (TL decision relayed by the main session, 2026-12-04) the `worker` process also holds the `aiad_app` password and uses that role for the agent resume. This needs an ADR-003 amendment. `project/decisions/` is a Tech Lead merge path, so the amendment is a **separate PR that the Tech Lead merges, and it must merge before this PR**. The solution architect writes it, not the engineer of this task. If it is not merged, stop and report to the Orchestrator.

## Context
- **Consumer (option (i)).** The worker claims `agent.resume` with its existing loop and `aiad_worker` engine (all tenants); the handler does all data work through a new `aiad_app` engine under RLS. Register the handler from AIAD-309 (`backend/src/aiad/agent/resume.py`) in `build_registry` (`backend/src/aiad/worker.py`) with the `aiad_app` engine, the turn factory (`build_turn_factory` in `backend/src/aiad/agent/compose.py`) and a `CapGuard`. Reuse `process()` from `backend/src/aiad/sync/worker.py`. Do not write a second job loop.
- **Enqueue.** In the decision transaction of approve and reject (`backend/src/aiad/dashboards/apply.py`, or `api/approvals.py` if the transaction lives there; same session and tenant context), call `enqueue(session, tenant_id, kind="agent.resume", lane="low", payload=..., dedupe_key=f"agent.resume:{proposal_id}")` from `backend/src/aiad/sync/queue.py`. Payload: `proposalId`, `sessionId`, `userId`, `dashboardId`. No decision (the handler reads `app.widget_proposal.status`), no interrupt ID (AIAD-176 stores none; the handler finds it with `aget_state`), no spec, question, answer text or roles. If the decision rolls back, no job exists.
- **Enqueue and registration land together** in this PR: a job of an unknown kind fails at once with `UnknownJobKind` (`_process` in `sync/worker.py`).
- **Lane: `low`, on purpose.** The `high` lane carries incremental sync, webhooks, reconcile and index updates, and slot 0 takes only `high` jobs (`HIGH_ONLY` in `sync/worker.py`). A resume holds a slot for up to the answer timeout plus the lock wait, so it must not compete with sync freshness (REQ-012). The cost: a resume can wait behind a long backfill. That is accepted, because the decision and the widget are already committed and only the chat answer is late.
- **Chat turn and resume exclude each other.** `post_message` in `backend/src/aiad/api/chat.py` takes the per-thread lock from AIAD-309 (`backend/src/aiad/agent/thread_lock.py`) with the **single try** (`pg_try_advisory_lock`), before it returns the `StreamingResponse`. If the lock is busy, it returns Problem **409** ("An answer in this chat is still being finished. Try again in a moment.") and does not touch the thread or the session row.
  - Why 409 and not a wait: a resume can hold the lock for the answer timeout plus a retry continuation, and a waiting request holds an api worker and a database connection with no feedback to the user. The status must be decided before the stream starts, because a stream cannot change its status later. A 409 is explicit, and the client can resend.
  - The lock is held for the whole streamed turn, including `_with_proposals` reading the state, and released in the `finally` of the stream generator. It must also be released when the generator never starts (the client disconnects before the first byte), for example through the response's background task. Test all three ends: normal, error and disconnect.
  - Order in `post_message`: session lookup, dashboard check, cap check, then the lock, then the `chat_session` update. A 409 writes nothing.
- **Durability.** The job row commits with the decision; the lease and fence in `queue.py` hand a job of a crashed worker to the next claim.
- **Deploy change** (always-check paths; name each file and each added variable in the PR body as an FYI for the reviewer): in `deploy/compose.yaml`, the `worker` service gets `AIAD_APP_DB_PASSWORD: ${AIAD_APP_DB_PASSWORD}` and the agent settings that the `api` already has and the turn reads: `AI_ANSWER_TIMEOUT_SECONDS`, `AI_MAX_TOOL_CALLS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` (same `${...}` references). `deploy/.env.example` already lists these variables; add only what is new.
- **Architecture doc.** `docs/architecture.md` §3.3 "Database roles": the `aiad_app` row, column "Used by": add `worker` (for the agent resume). §12 "Provisional environment variable names": it already lists `AIAD_APP_DB_PASSWORD` for the worker; add `worker` only to the `AI_*` rows (`AI_ANSWER_TIMEOUT_SECONDS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP`, `AI_MAX_TOOL_CALLS`).

## Files to change or add
- `backend/src/aiad/dashboards/apply.py` (enqueue), `backend/src/aiad/api/approvals.py` (only if the transaction lives there)
- `backend/src/aiad/worker.py` (`aiad_app` engine, registration in `build_registry`)
- `backend/src/aiad/api/chat.py` (`post_message` takes the per-thread lock; 409 when busy), `backend/tests/api/test_chat.py`
- `backend/tests/api/test_approvals.py`, `backend/tests/agent/test_resume_wiring.py` (new: end-to-end through the approvals API and the worker `process()`)
- `deploy/compose.yaml`, `deploy/.env.example` (always-check paths)
- `docs/architecture.md` (§3.3 roles table, §12 environment variable table)
- Not here: `project/decisions/adr-003-...` (separate Tech Lead PR, see above).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Do not change the claim, hash or same-user checks of AIAD-176, and do not edit `docs/backlog/items/AIAD-176.md` or `docs/tasks/AIAD-176.md`.
- No new grant, migration or role membership. If one is needed, stop and report to the Orchestrator.
- One PR into `development`, Conventional Commits, under 400 changed lines; tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The handler logic (AIAD-309), the preview card (AIAD-177), the OpenAPI responses (AIAD-308).
- Registration of proposals on GET and the 50-session scan limit of AIAD-176; note a gap as a comment on the item.
- The chat UI text for the 409. Today `useChatStream.ts` shows the generic "request failed" text for it; check that the input keeps the unsent text, and note a frontend follow-up on the item if it does not.

## Done when
- [ ] The ADR-003 amendment PR (the `worker` also connects as `aiad_app` for the agent resume) is merged by the Tech Lead before this PR merges.
- [ ] Given an approve or a reject, when the decision commits, then exactly one `agent.resume` job exists in lane `low` for the proposal; given a decision that rolls back, then no job exists (REQ-043).
- [ ] Given a queued job, when the worker `process()` runs it, then the handler resumes the interrupt of this proposal and the job ends `done` (REQ-043, end to end through the approvals API).
- [ ] Given the cost cap is reached, when the worker runs the job, then the job is requeued with backoff until attempts are used up, then ends `failed`, and the committed decision stays.
- [ ] Given a model error after the resume, when the worker runs the job, then the job is retried with backoff; the retry continues the turn (AIAD-309 retry state) and the job ends `done` with the turn answered. If every attempt fails, the job ends `failed` after `max_attempts`. No retry writes a second widget or a second decision audit row.
- [ ] Given a chat message sent while a resume runs on the same thread, when `post_message` runs, then it returns Problem 409 and writes nothing; the resume finishes; a resend after the resume succeeds; the thread history holds both turns in order, no message is lost, and no two graph runs overlap on the thread.
- [ ] Given a chat turn that is streaming, when the resume job for the same thread runs, then the handler waits for the lock (no attempt used) and resumes after the chat turn ends; if the chat turn dropped the interrupt, the handler returns without a model call (AIAD-309 retry state).
- [ ] Given a streamed chat turn that ends normally, with an error, or with a client disconnect, when it ends, then the thread lock is free.
- [ ] Given a worker that stops in the middle of a resume, when the lease expires, then another claim runs the job (fenced by `attempts`).
- [ ] Given `agent.resume` jobs that occupy every general worker slot, when an incremental sync job is queued, then the high-only slot still runs it at once (REQ-012).
- [ ] Given `GET /api/approvals`, when it runs, then no job is enqueued and no model call starts (REQ-068).
- [ ] `deploy/compose.yaml` gives `worker` `AIAD_APP_DB_PASSWORD` and the four `AI_*` settings; the PR body names `deploy/compose.yaml` and `deploy/.env.example` and every added variable as FYI.
- [ ] `docs/architecture.md` §3.3 lists `worker` in "Used by" of the `aiad_app` row, and §12 lists `worker` for the `AI_*` rows.
- [ ] Tests: pytest; names contain REQ-043, REQ-012 or REQ-068 (REQ-035 for the chat lock). Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-043")`), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/agent/test_resume_wiring.py tests/api/test_approvals.py tests/api/test_chat.py tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist in the `code-host` skill all green (risk:high, ADR-014).
- [ ] Item AIAD-312 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
