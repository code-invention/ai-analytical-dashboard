# AIAD-309: Build the approval resume job handler (lock, timeout, tests; no runtime change)

**Story:** AIAD-55 · **Requirement IDs:** REQ-043, REQ-055, REQ-060, REQ-067 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — It builds the job handler that drives the agent turn after a widget approval, the only AI-triggered write path. It changes no runtime behaviour by itself: nothing registers or enqueues the job until AIAD-312. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014, amended 2026-12-02 and 2026-12-03).
**Depends on:** AIAD-176 (approvals API, PR #203; it only commits the decision and does not resume the graph)
**Followed by:** AIAD-312 (enqueue, worker registration, deploy wiring)
**Branch:** `feat/AIAD-309-resume-handler` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)
**Origin:** Tech Lead decision 2026-12-04 (relayed by the main session) after five code reviews of PR #203 (AIAD-176). Split into AIAD-309 and AIAD-312 after the PR #206 review.

## Goal
A tested `agent.resume` job handler exists in `backend/src/aiad/agent/resume.py`. Given a decided widget proposal, it verifies the user, checks the cost cap, and resumes the paused LangGraph turn by interrupt ID with the stored decision, under the answer timeout and a per-thread lock. The lock helper is shared: AIAD-312 makes a chat turn on the same thread take the same lock, so a resume and a chat turn never run on one thread at the same time. It never writes or changes a widget. This task does not register the handler in the worker and does not enqueue a job (AIAD-312 does both), so production behaviour does not change.

## Context
- **Decision path (AIAD-176, PR #203).** `POST /api/approvals/{id}/approve|reject` (`backend/src/aiad/api/approvals.py`, `backend/src/aiad/dashboards/apply.py`) commit one transaction: claim the pending row of `app.widget_proposal`, write the widget as `aiad_app` (approve only), write the audit row. It does not resume the graph. Read the merged code first; names may differ from this brief.
- **Earlier resume code, for reference only:** PR #203 head `82115e6` (`git show 82115e6:backend/src/aiad/api/approvals.py`): `_scan`, `_resume_all`, `_stale_plans`. Do not bring back the GET retry or the `BackgroundTask`.
- **Failure cases to cover.** Read the five `## Code review` comments on PR #203 (`gh pr view 203 --comments`). In short:
  1. The checkpointer uses its own autocommit connection (`backend/src/aiad/agent/checkpointer.py`), so the resume is never part of the decision transaction.
  2. A bare `Command(resume=...)` on the session thread can give the decision to the wrong interrupt (a stale proposal P1, or parallel proposals P1 and P2 in one turn). Resume by interrupt ID.
  3. On resume, `propose_widget` is bound only when the turn factory gets `dashboard_id` (`backend/src/aiad/agent/compose.py`, `factory(context, *, dashboard_id=None)`). Without it, `allowed()` in `backend/src/aiad/agent/graph.py` refuses the call and the model hears `NOT_ALLOWED`.
  4. The resume model call must respect the cost cap: `CapGuard.ensure_under_cap` in `backend/src/aiad/agent/guard.py` raises `CapReachedError`. The graph `guard` node runs only from `START`, so it does not protect a resume.
  5. A later chat message removes the unanswered tool call (`_dangling_calls` in `graph.py`), so the interrupt of an old proposal can be gone.
  6. A chat turn (`post_message` in `backend/src/aiad/api/chat.py`) and a resume on the same thread must never run at the same time: two graph runs write checkpoints to one thread, the chat turn's `guard` node removes the proposal's AI message before its `ToolMessage` exists, and the resume then writes on a stale parent checkpoint (lost messages or a forked thread). Both take one per-thread lock; this task builds the helper, AIAD-312 adds it to `post_message`.
- **Job contract (ADR-007).** A handler in the worker registry gets `(session, job)`. `_process` in `backend/src/aiad/sync/worker.py` completes the job when the handler returns, and calls `queue.fail(..., retry=True)` (backoff, counts toward `max_attempts`) when it raises. **Raise to retry, return to complete.** The handler never calls `queue.fail` or `queue.complete` itself. `Job` and `backoff()` are in `backend/src/aiad/sync/queue.py`; the worker lease is 15 minutes, renewed by the heartbeat.
- **Payload (written by AIAD-312, read here).** `proposalId`, `sessionId`, `userId` (the proposing and deciding user), `dashboardId`. No decision, no interrupt ID, no spec, question, answer text or roles. AIAD-176 stores no interrupt ID (migration `0035` has no such column), so the handler finds the interrupt with `aget_state`. The decision comes only from `app.widget_proposal.status` (step 2): `aiad_worker` can insert any job for a tenant (policy `worker_insert`), so the payload is not a trusted source for it.
- **Data access (option (i), TL decision relayed by the main session, 2026-12-04).** The worker claims with its `aiad_worker` engine; the handler does all its data work through an `aiad_app` engine under RLS. In this task the handler takes that engine and the turn factory as parameters (for example `make_resume_handler(app_engine, factory, cap_guard, settings)`), so the tests pass a test engine. AIAD-312 builds the production engine and registers the handler.
- **Proposal and interrupt.** `backend/src/aiad/agent/tools/propose_widget.py` pauses with `interrupt({"proposal": proposal})`. The thread is `thread_id(tenant_id, user_id, session_id)` from `aiad.agent.checkpointer`. `graph.aget_state(config).interrupts` lists the pending interrupts with their IDs.

## Handler steps
Never put a role in the context that `app.user_account` does not hold.
1. **Verify the user first.** As `aiad_app`, in a transaction with only `app.tenant_id` set to the job's tenant (no user, no roles), run `SELECT roles FROM app.user_account WHERE user_id = :u` with `:u` = the payload `userId`. Policy `tenant_rw` (migration `0002`) allows this with a tenant match only. Do not use the `session_*` or login database functions. If no row comes back, the roles are empty, or they do not hold the Management role that the approvals routes require, return with no model call and log `agent_resume_skipped`. The roles reflect the user's last login; the brief accepts that.
2. Build the `TenantContext` from the tenant, the user and exactly the roles from step 1. Read the proposal row through `aiad_app` with that context (RLS applies). If the row is missing, its user differs from `userId`, or its `status` is not a decision (`approved` or `rejected`), return with no model call and log `agent_resume_skipped`. The decision for the rest of the run is `status == 'approved'`.
3. **Cost cap.** Call `cap_guard.ensure_under_cap(context)` right before each model call: before the resume in step 6 and before `ainvoke` in step 7. A job that returns without a model call never waits on the cap. Let `CapReachedError` raise, so the job is retried with backoff; when attempts are used up, it ends `failed` and the decision stays committed. Log `agent_resume_capped` with tenant and job only.
4. Take the per-thread lock (see below).
5. Open the turn with `factory(context, dashboard_id=<proposal dashboard>)`, so `propose_widget` is bound.
6. Work inside `turn_config(thread, turn.callbacks)` (`backend/src/aiad/agent/graph.py`). This config attaches the `AuditCallback` of the factory (REQ-055) and drops the in-memory lookup results when the turn ends. Call `aget_state` and find the interrupt whose `value["proposal"]["id"]` equals the proposal ID. If it exists, check the cost cap (step 3), then resume that interrupt by its ID with `{"approved": <decision from step 2>}` (check the LangGraph 1.x API, for example `Command(resume={interrupt_id: value})`, and prove it with two parallel proposals). Run the resumed turn under `asyncio.timeout(settings.ai_answer_timeout_seconds)`; a timeout raises, so the job is retried.
7. **Retry state.** If no interrupt for this proposal exists, continue only when **all** of these hold:
   - the thread holds the `propose_widget` tool result for this proposal (the `ToolMessage` of the proposal's tool call);
   - no `HumanMessage` comes after that `ToolMessage` (no later chat turn started on the thread);
   - no interrupt is pending on the thread (`state.interrupts` is empty, so no later turn is paused at another proposal);
   - `state.next` is not empty (the turn did not finish).

   Then an earlier attempt resumed the interrupt, LangGraph checkpointed the tools step, and the turn failed (model error or timeout). Check the cost cap (step 3), then continue with `graph.ainvoke(None, config)` inside the same `turn_config` and under the same `asyncio.timeout`. In every other case (the interrupt was dropped by a later message, a later turn exists or is paused, or the turn finished) return with no model call and log `agent_resume_no_interrupt`.

   With parallel proposals (P1 and P2 in one turn), the turn goes on only after the last pending interrupt is resumed. A P1 job that runs while P2 is still pending resumes P1 in step 6; if it then reaches step 7 on a retry, it returns because an interrupt is pending, and the P2 job finishes the turn. That is correct.
8. A model, timeout or checkpointer error raises, so the job is retried, and the retry reaches step 6 or step 7. The handler never writes a widget, a decision or a decision audit row.

**Per-thread lock.** No two graph runs on one thread may overlap: not two resumes (parallel proposals), and not a resume and a chat turn. Build one helper, `backend/src/aiad/agent/thread_lock.py`: a session-level advisory lock on a dedicated `aiad_app` connection, keyed by `hashtextextended(<thread ID>, 0)`, released and closed in `finally`. It offers a bounded wait (for this handler) and a single try (`pg_try_advisory_lock`, for `post_message` in AIAD-312) that raises a `ThreadBusyError`. Steps 6 and 7 both run under the lock, so a retry that continues the turn is excluded too. **Lock contention must not count toward `max_attempts`**, so wait for the lock inside the handler with its own explicit bound (for example 120 s: longer than the 30 s answer timeout of the other holder, a resume or a chat turn, and shorter than the 15-minute lease). Only a wait past the bound raises, and that counts as one attempt. Do not requeue on contention.

## Files to change or add
- `backend/src/aiad/agent/resume.py` (new)
- `backend/src/aiad/agent/thread_lock.py` (new: the shared per-thread lock helper)
- `backend/tests/agent/test_resume.py`, `backend/tests/agent/test_thread_lock.py` (new)
- Not changed in this task: `backend/src/aiad/api/chat.py`, `backend/src/aiad/worker.py`, `dashboards/apply.py`, `api/approvals.py`, `deploy/` (AIAD-312).
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/`, `deploy/`, `eval/cases/`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- The agent keeps no write path to `app` (REQ-067). The handler never writes or changes a widget.
- Logs carry only allow-listed keys (`aiad/logging.py`): no proposal spec, question, answer or SQL text.
- No new grant, migration or role membership. If one is needed, stop and report to the Orchestrator.
- One PR into `development`, Conventional Commits, under 400 changed lines; tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The enqueue, the worker registration, the production `aiad_app` engine in the worker, the lock in `post_message`, `deploy/` and the architecture and ADR updates (AIAD-312).
- The preview card (AIAD-177) and the OpenAPI responses (AIAD-308).
- Showing the resumed answer in an open chat. The answer is in the session history when the user reopens it.

## Done when
- [ ] Given a decided proposal, when the handler runs, then it resumes the interrupt of this proposal with the decision, `propose_widget` returns `approved` or `rejected` (not `NOT_ALLOWED`), and the turn ends (REQ-043).
- [ ] Given two proposals pending in one turn, when P1 (approved) and P2 (rejected) are handled, then each interrupt gets its own decision, and the two resumes never run at the same time.
- [ ] Given the P2 job while the P1 resume holds the thread lock, when P1 finishes within the wait bound, then P2 takes the lock and resumes its interrupt, and the handler does not raise (contention costs no attempt).
- [ ] Given a user whose `app.user_account` row is missing, has no roles or lacks Management, when the handler runs, then it reads no proposal row, makes no model call and returns; no context ever holds a role that the row does not hold.
- [ ] Given a payload `userId` that differs from the proposal's user, when the handler runs, then it returns with no model call.
- [ ] Given an interrupt dropped by a later message, when the handler runs, then it returns with no model call.
- [ ] Given a first run that resumed the interrupt and then failed on the model call (or timed out), when the handler runs again, then it finds the proposal's tool result, no later `HumanMessage`, no pending interrupt and a non-empty `state.next`, checks the cost cap, continues with `ainvoke(None, config)` and the turn finishes with an answer; no second widget, decision or decision audit row appears (REQ-043, REQ-067).
- [ ] Given a finished turn (empty `state.next`), when the handler runs again, then it returns with no model call.
- [ ] Given a retry of P1 while a later turn on the thread is paused at a new proposal P3, when the handler runs, then it returns without `ainvoke` and without a model call (a pending interrupt and a later `HumanMessage` both block the continue).
- [ ] Given a later `HumanMessage` after P1's `ToolMessage` and a non-empty `state.next`, when the P1 retry runs, then it returns without `ainvoke`.
- [ ] Given the handler holds the thread lock, when another connection tries the same thread with the single-try form, then it gets `ThreadBusyError`; after the handler ends (normally or with an error), the try succeeds.
- [ ] Given a job payload that carries a decision field, when the handler runs, then it ignores it and uses `app.widget_proposal.status`.
- [ ] Given the cost cap is reached, when the handler is about to resume or continue a turn, then it raises `CapReachedError` before any model call (REQ-060); when it has nothing to do (no interrupt and no retry state), it returns without a cap check.
- [ ] Given a resumed turn longer than `AI_ANSWER_TIMEOUT_SECONDS`, when the handler runs, then the turn is cancelled and the handler raises.
- [ ] Given a resumed turn, when it ends, then its model and tool calls have audit rows with the tenant and user of the job (REQ-055).
- [ ] Given any handler run, when it ends, then no widget, no decision and no decision audit row changed (REQ-067).
- [ ] Tests: pytest with a fake model and the real checkpointer on the test database; names contain REQ-043 (REQ-055, REQ-060, REQ-067 where they apply). Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-043")`), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist in the `code-host` skill all green (risk:high, ADR-014).
- [ ] Item AIAD-309 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
