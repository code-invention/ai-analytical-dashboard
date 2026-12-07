# AIAD-309: Build the approval resume job handler

**Story:** AIAD-55 · **Requirement IDs:** REQ-039, REQ-042, REQ-043, REQ-060, REQ-066, REQ-067, REQ-072, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — The handler acts as a signed-in user (role `aiad_app`, user context from `app.user_account`) in a process without a login session, and it runs model calls that count toward the tenant's AI cost cap (auth context, personal data). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-334 (thread lock and `before_model` hook), AIAD-176 (done, PR #203)
**Follow-up:** AIAD-341 (the `process()`-based timeout test and the audit test of both attempts; Tech Lead, 2026-12-05)
**Branch:** `feat/AIAD-309-resume-handler` off `development`
**ADRs:** ADR-006, Amendment 2026-12-04 and Amendment 2026-12-07 (`project/decisions/adr-006-ai-agent-framework.md`); ADR-003, Amendment 2026-12-04 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`); ADR-007 (job queue)

## Goal
A tested `agent.resume` job handler. After a widget decision, the handler resumes the paused agent turn of that proposal, as `aiad_app` under RLS, with a cost cap check before each model call, the answer timeout and the audit callback. It uses the thread lock and the `cap_each_model_call` switch of AIAD-334. `propose_widget` refuses a second widget proposal in the same agent turn (ADR-006, Amendment 2026-12-07). Apart from this refusal, this task changes no runtime behaviour: nothing enqueues the job and the worker does not register the handler yet. AIAD-312 does the enqueue, the worker start-up, the chat lock and the deploy wiring.

## Two PRs (Tech Lead option c, 2026-12-07)
The `propose_widget` refusal, its tests and the `docs/architecture.md` row ship in PR 1 (branch `feat/AIAD-309-one-proposal-per-turn`, PR #254). This PR (PR 2) carries the handler, the registry entry and their tests, and merges after PR 1 and PR #248. The Tech Lead accepted a PR size far over 400 changed lines for PR 2 (2026-12-07).

## Continue from the WIP commit (read this first)
The work on this branch is in progress. Continue from commit `1a1d583` (`feat(agent): agent.resume handler (AIAD-309), WIP: design gap on parallel proposals`). Do not start again.
- The WIP found a design gap: LangGraph 1.2.25 holds only one pending interrupt for two `propose_widget` calls of one AI message (the WIP test that pinned it is deleted). The Tech Lead chose option (a) on 2026-12-05: one widget proposal per agent turn. The ADR text is ADR-006, Amendment 2026-12-07 (PR #248, branch `docs/adr-006-one-proposal-per-turn`). Until PR #248 merges, read it with `git show origin/docs/adr-006-one-proposal-per-turn:project/decisions/adr-006-ai-agent-framework.md`. Do not change `project/decisions/`.
- The WIP diff is about 954 changed lines (`git diff --stat origin/development...HEAD`). Cut it:
  1. Delete the parallel-proposal test above. The refusal test of this task replaces it.
  2. Move the `process()`-based tests out of this PR: `attempts()`, the `worker_engine` fixture, `test_req072_timeouts_to_max_attempts_fail_the_job_and_keep_the_decision` and `test_req055_audit_rows_of_both_attempts_are_written`. They go to AIAD-341 (follow-up PR, after this one merges). AIAD-341 takes them from commit `1a1d583`, so do not rework them here.
  3. Shorten the shared helpers and fixtures where tests repeat set-up.
- Keep the unit timeout test (`test_req072_a_slow_model_raises_the_resume_timeout`): the handler still raises `ResumeTimeoutError`.

## Context
Read the two amendments of 2026-12-04 first (ADR-006 and ADR-003, section "Amendment 2026-12-04"), then ADR-006, Amendment 2026-12-07. They are the design of this task. The points below repeat what the code needs.

### Files to add
- `backend/src/aiad/agent/resume.py`: the job kind, the payload contract and the handler factory.
- `backend/tests/agent/test_resume.py`.

### Files to change
- `backend/src/aiad/worker.py`: `build_registry` gets an optional `app_engine`; `main()` does not pass it yet.
- `backend/tests/sync/test_build_registry.py`.
- `backend/src/aiad/agent/tools/propose_widget.py`: refuse a second proposal in the same turn (see "One widget proposal per turn" below).
- `backend/tests/agent/tools/test_propose_widget.py`: the refusal tests.

### Existing code to use (read these)
- AIAD-334 (must be merged first): `thread_lock(engine, thread, *, wait_seconds)` and `ThreadBusyError` in `backend/src/aiad/agent/thread_lock.py`; `factory(context, *, dashboard_id=None, cap_each_model_call=False)` in `backend/src/aiad/agent/compose.py` (with `True`, `CapGuard.ensure_under_cap` runs right before each model call and raises `CapReachedError`). Read `docs/tasks/AIAD-334.md`.
- Job queue: `backend/src/aiad/sync/queue.py` (`Job`, `Lane`, `enqueue`, `fail`, `backoff`; default `max_attempts` is 5, migration `0010_job_queue.py`). Worker loop: `backend/src/aiad/sync/worker.py` (`Handler = Callable[[AsyncSession, Job], Awaitable[None]]`, `process()`). `process()` runs every handler inside `run_job` (`backend/src/aiad/tenancy/worker.py`): an `aiad_worker` transaction with `app.roles = 'worker'`. A raised exception requeues the job with backoff, or marks it `failed` when the attempts are used up. A normal return marks it `done`. Only the exception class name is stored (`last_error`).
- Tenant context: `backend/src/aiad/tenancy/context.py` (`TenantContext`, `tenant_session`).
- Turn factory: `backend/src/aiad/agent/compose.py` (`build_turn_factory`; `factory(context, *, dashboard_id=None)` yields `Turn(graph, callbacks)` with the audit callback of the turn). `Turn` and `TurnFactory` live in `backend/src/aiad/api/chat.py`.
- Graph: `backend/src/aiad/agent/graph.py` (`build_graph`, `turn_config`: every graph run must use `turn_config`). The `guard` node runs only from `START`, so a resume skips it.
- Cap guard: `backend/src/aiad/agent/guard.py` (`CapGuard.ensure_under_cap(context)` raises `CapReachedError`).
- Proposal tool: `backend/src/aiad/agent/tools/propose_widget.py`. The interrupt value is `{"proposal": {...}}` with `id`, `spec_hash`, `user_id`, `dashboard_id`. The tool expects the resume value `{"approved": true|false}`. The proposal ID is `uuid5(NAMESPACE_URL, f"{tool_call_id}:{spec_hash}")`.
- Proposal row: `backend/src/aiad/dashboards/apply.py` (`find(session, proposal_id)` returns `id, session_id, user_id, dashboard_id, target_widget_id, spec, spec_hash, status`). Table `app.widget_proposal` (migration `0035_widget_proposal.py`): `aiad_app` reads it when `app.roles` contains `management` and the tenant matches.
- User account: `app.user_account` (migration `0002_app_tenancy.py`), column `roles text[]` (`management`, `admin`). `aiad_app` reads it with a tenant match only.
- Checkpointer thread ID: `thread_id(tenant_id, user_id, session_id)` in `backend/src/aiad/agent/checkpointer.py`.
- Test patterns: `FakeModel` and `InMemorySaver` in `backend/tests/agent/test_graph.py`; Postgres fixtures `migrated_url`, `owner_url` (`backend/tests/db/conftest.py`) and `role_url` (`backend/tests/isolation/support.py`); a fake turn factory in `backend/tests/api/test_approvals.py` (`factory`, `propose_message`).
- LangGraph 1.2.25 (pinned in `backend/uv.lock`): `Interrupt.id`, `Command(resume={interrupt_id: value})`, `StateSnapshot.interrupts`, `StateSnapshot.next`.

### Interfaces to add
`backend/src/aiad/agent/resume.py`:
```python
KIND = "agent.resume"
LANE: Lane = "low"

def dedupe_key(proposal_id: UUID) -> str:          # "agent.resume:<proposal_id>", one open job per proposal
def resume_payload(proposal_id: UUID, user_id: str) -> dict[str, str]   # {"proposal_id": ..., "user_id": ...}

class ResumeTimeoutError(Exception): ...           # stored as last_error at the answer timeout

def make_resume_handler(
    app_engine: AsyncEngine,
    settings: Settings,
    *,
    turn_factory: TurnFactory | None = None,       # test seam; default build_turn_factory(settings, app_engine, cap_guard=...)
    cap_guard: CapGuard | None = None,             # default CapGuard(app_engine)
) -> Handler:
```
- AIAD-312 calls `enqueue(session, tenant_id, KIND, LANE, payload=resume_payload(...), dedupe_key=dedupe_key(...))` in the decision transaction. Keep these three names stable.
- When `build_turn_factory` returns `None` (no `AI_PROVIDER`), `make_resume_handler` raises `ValueError`, so the worker stops at start-up. The worker already requires the AI settings (`build_registry` calls `build_provider`).

`build_registry(engine, settings, app_engine: AsyncEngine | None = None)`: with `app_engine`, the registry also maps `KIND` to `make_resume_handler(app_engine, settings)`. Only this handler receives `app_engine`. `main()` does not pass `app_engine` in this task.

### Handler steps
The handler ignores the `aiad_worker` session that `process()` gives it. It does all data work through `app_engine` (ADR-003, Amendment 2026-12-04).
1. Validate the payload with a Pydantic model (`extra="forbid"`, `proposal_id: UUID`, `user_id: UUID`). A bad payload ends the job (`done`) with the log event `agent_resume_skipped`, `reason="bad_payload"`.
2. Transaction 1 (`tenant_session(app_engine, TenantContext(job.tenant_id, user_id, ()))`): read `roles` from `app.user_account` for that user. Take the roles only from this row, never from the payload. No row, or no `management` role: end with `agent_resume_skipped`, `reason="not_management"`. The job ends `done` with no retry (Tech Lead decision 2026-12-04, relayed by the Orchestrator).
3. Transaction 2 (`TenantContext(job.tenant_id, user_id, roles)`): `apply.find(session, proposal_id)`. End with `agent_resume_skipped` when the row is missing (`reason="no_proposal"`), when `row.user_id` is not the payload user (`reason="user_mismatch"`), or when `row.status` is `pending` (`reason="undecided"`). The decision is `row.status == "approved"`. Take it only from this row, never from the payload.
4. `thread = thread_id(job.tenant_id, user_id, str(row.session_id))`.
5. `async with thread_lock(app_engine, thread, wait_seconds=lock_wait)`. A `ThreadBusyError` propagates, so it counts as one attempt (retry with the ADR-007 backoff). A wait within the bound costs no attempt. `lock_wait = settings.ai_answer_timeout_seconds + 15`, computed in code, with no new setting (Tech Lead decision 2026-12-04, relayed by the Orchestrator). Today the chat path does not use `AI_ANSWER_TIMEOUT_SECONDS`: `post_message` calls `run_events` without `timeout_seconds`, so a chat turn stops at the hard-coded 30 s (`agent/stream.py`). AIAD-312 passes `settings.ai_answer_timeout_seconds` to `run_events`. The chat lock is also held after the deadline, through `_with_proposals` and the SSE drain; the 15 s margin covers that tail.
6. Inside the lock: `async with factory(context, dashboard_id=row.dashboard_id, cap_each_model_call=True) as turn`. Pass `row.dashboard_id` always, so the tool set has `propose_widget` again (the tool re-runs from the top on resume). Read `await turn.graph.aget_state({"configurable": {"thread_id": thread}})`.
   - If an interrupt in `state.interrupts` has `value["proposal"]["id"] == str(proposal_id)`: the input is `Command(resume={interrupt.id: {"approved": decision}})`. Never use a bare `Command(resume=...)`.
   - Else, if the thread is in the safe retry state (below): the input is `None` (continue from the checkpoint).
   - Else: end with `agent_resume_skipped`, `reason="nothing_to_resume"`, and no model call.
7. Run `await turn.graph.ainvoke(input, config)` inside `turn_config(thread, turn.callbacks)` and `asyncio.timeout(settings.ai_answer_timeout_seconds)`. The lock wait is outside this timeout.
   - `TimeoutError`: log `agent_resume_timeout` (error level) and raise `ResumeTimeoutError`, so the job is retried; `max_attempts` bounds repeated timeouts. The audit callback records the stopped steps.
   - `CapReachedError` (from `before_model`): log `agent_resume_capped` and return (`done`). Do not reschedule the job.
   - Any other exception (a model error) propagates, so the job is retried.
8. Log `agent_resume_done`.

**Safe retry state** (ADR-006, Amendment 2026-12-04). Continue from the checkpoint only when all of these hold:
- The proposal's `ToolMessage` is in the thread. Find it by `tool_call_id`: the `propose_widget` tool call whose `uuid5(NAMESPACE_URL, f"{call_id}:{row.spec_hash}")` equals the proposal ID. Do not parse the message text: `run_tools` wraps every tool result in a data block.
- No `AIMessage` reply and no `HumanMessage` follow that `ToolMessage`.
- No interrupt is pending on the thread.
- `state.next` is not empty.

**Live lookup results on resume (expected behaviour).** Live lookup results of the paused run live only in memory, keyed by run ID (`_RAW` in `agent/tools/live_lookup.py`), and `turn_config` drops them when that run ends. The resumed turn has a new run ID and runs in another process. So the resumed model sees each lookup result of the paused run as the placeholder `REMOVED` ("[Live lookup result removed after the turn.]"). This is expected (REQ-039, REQ-077): do not persist lookup results to the checkpoint, the job payload or anywhere else to "fix" it. Add one test that pins this behaviour.

**Log events.** Use `structlog.get_logger()` as in `sync/worker.py`. Fields: `tenant_id`, `proposal_id`, `attempt` (`job.attempts`), `reason`. Never log message text, the spec, the payload as a whole or an exception text (REQ-077); the exception class name only.

### One widget proposal per turn (ADR-006, Amendment 2026-12-07)
An agent turn holds at most one widget proposal. A turn starts at the last `HumanMessage` of the thread and includes the resumed part of the turn.
- `propose_widget` refuses a `propose_widget` call when an earlier call of the turn counts as the proposal: it has no result yet, or its result is not an error. A call that returned an error (invalid spec, unknown widget, refusal) does not count. The current call never counts, and only calls before it in the same AI message count. This ships in PR 1 (#254). A refused call creates no interrupt. So it creates no proposal row either: `api/approvals.py` registers the `app.widget_proposal` row only from a pending interrupt (`apply.register`). Its tool result tells the model that only one widget proposal per turn is allowed and that the user can ask for the next widget in a new message. Use plain text with no spec or argument echo (REQ-077).
- The refusal must be deterministic. The tool re-runs from the top on resume, and `ToolNode` re-runs every call of the AI message, so the same call must get the same answer on every run. Decide from the thread messages, not from a counter in the tool closure. A counter also resets in the resumed run of the worker, and an interrupt there has no approval card (the worker has no `_with_proposals`). One way: read the messages with `InjectedState` and find the first `propose_widget` tool call in the `AIMessage`s after the last `HumanMessage`. Only that call ID may pause.
- Check the refusal before the spec validation and the interrupt, so a refused call never pauses.
- The existing behaviour of a single proposal does not change: the proposal ID, the interrupt value and the resume value stay as they are.

## Constraints
- No runtime change except the `propose_widget` refusal: no enqueue, no change to `main()` in `worker.py`, no change to `api/chat.py` or `api/approvals.py`, no change to `deploy/`.
- No migration, no new grant, policy, role membership or role (ADR-003, Amendment 2026-12-04, Limits). The isolation suite and the grant tests do not change and still pass.
- The handler never writes a widget, a `widget_proposal` row or a decision audit row (REQ-067). Its only writes are the checkpoints of the turn and the audit rows of the audit callback.
- Every transaction sets the tenant context with `tenant_session` (`set_config(..., true)`).
- No new runtime dependency.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines. The tests make up most of the diff: share one fixture for the tenant, user, dashboard, chat session and paused thread. The `process()`-based timeout and audit tests are already split out to AIAD-341 (see "Continue from the WIP commit"). If the diff is still over 400 lines after the cuts, stop and tell the Orchestrator with the changed lines per file. Do not drop a "Done when" test to get under the limit.
- Stack per ADR-001; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The thread lock and the `before_model` hook: AIAD-334.
- The enqueue in the approve and reject transaction, the `aiad_app` engine in `worker.main()`, the chat lock with Problem 409 in `post_message`, `deploy/compose.yaml`, the REQ-081 check for resumed turns and the architecture follow-ups: AIAD-312.
- The `process()`-based timeout test (repeated `ResumeTimeoutError` until `max_attempts`) and the audit test (`model_call` rows of both attempts): AIAD-341.
- Two widget proposals in one turn: not supported (ADR-006, Amendment 2026-12-07). No handler logic for a second pending interrupt.
- Rescheduling a capped resume after the month boundary (ADR-006: not done).
- Streaming a resumed answer into an open chat (ADR-006, Limits).
- Anything else not named in the Goal; note it as a comment on the item.

## Done when
- [ ] Given an approved proposal and a thread paused on its interrupt, when the handler runs, then it resumes that interrupt by its ID, the `propose_widget` result says `approved`, the model runs, and the thread ends with an AI reply (REQ-043). The same for a rejected proposal with `rejected`.
- [ ] Given one AI message with two `propose_widget` calls (A first, B second), when the turn runs, then the thread has exactly one pending interrupt (proposal A) and B creates no interrupt. When the handler resumes A, then the thread has one result per call: `approved` or `rejected` for A, the one-proposal-per-turn refusal for B, and the model runs once. Test this in `test_propose_widget.py` and in `test_resume.py` (REQ-042, REQ-043).
- [ ] Given a `propose_widget` call the tool rejected with an error (invalid spec), when the model calls it again in the same turn with a corrected spec, then the corrected call raises the interrupt: only a call that passed validation counts as the turn's proposal (REQ-042).
- [ ] Given a resumed turn whose model calls `propose_widget` again, when the tool runs, then it returns the refusal and the thread has no pending interrupt (REQ-042, REQ-043).
- [ ] Given a new `HumanMessage` after a turn with a proposal, when the model calls `propose_widget` in the new turn, then it pauses with a new proposal as before (REQ-042). The existing tests in `test_propose_widget.py` pass unchanged.
- [ ] Given a stale proposal, when the handler runs, then it ends with `reason="nothing_to_resume"` and no model call. Test two stale cases: a thread that went on after the proposal's result (an AI reply or a `HumanMessage`), and a proposal of turn 1 whose dangling call the `guard` node of turn 2 removed (REQ-043).
- [ ] Given a model error on attempt 1 after the resume, when the job runs again, then the thread is in the safe retry state, the handler continues from the checkpoint, the model runs once more, and the thread has exactly one result for the proposal (REQ-043).
- [ ] Given the thread lock held by another holder for less than the bound, when the handler runs, then it waits and then resumes. Given the lock held longer than the bound, then the handler raises `ThreadBusyError` (one attempt). The lock itself is tested in AIAD-334.
- [ ] Given a tenant at its cost cap, when the handler runs, then the model gets no call, the log has `agent_resume_capped`, and the job ends `done` (REQ-060). The hook itself is tested in AIAD-334.
- [ ] Given a model slower than the answer timeout, when the handler runs, then it logs `agent_resume_timeout` and raises `ResumeTimeoutError` (unit test, REQ-072). The run through `process()` until `max_attempts` and the audit rows of both attempts are AIAD-341.
- [ ] Given a payload user without the `management` role in `app.user_account`, a payload user who is not the proposal's user, an undecided proposal, or a proposal of another tenant, when the handler runs, then the model gets no call and nothing is written (REQ-066, REQ-067).
- [ ] Given any handler run, then the counts of `app.widget`, the `app.widget_proposal` rows and the `approval` audit rows do not change (REQ-067).
- [ ] Given a paused turn with a live lookup result before the proposal, when the handler resumes it, then the resumed model sees the `REMOVED` placeholder in place of that result, and no lookup result is in the checkpoint (REQ-039, REQ-077).
- [ ] Given `build_registry(engine, settings, app_engine=sentinel)`, when every handler factory that `build_registry` calls is patched with a recorder, then only `make_resume_handler` receives the sentinel, and `KIND` is in the registry. Without `app_engine`, `KIND` is not in the registry (ADR-003, Amendment 2026-12-04, technical control; REQ-067).
- [ ] At least one handler test runs on Postgres: role `aiad_app` (`role_url`), the Postgres checkpointer (`open_checkpointer`), a synthetic tenant, user, dashboard, chat session and decided proposal (REQ-066).
- [ ] The existing tests of `test_graph.py`, `tests/api/test_chat.py`, `tests/api/test_chat_wiring.py`, `tests/api/test_approvals.py`, `tests/isolation` and `tests/db/test_roles.py` pass unchanged.
- [ ] The parallel-proposal test of the WIP and the `process()`-based timeout and audit tests are not in this PR (they are replaced by the refusal tests, or moved to AIAD-341). The PR has under 400 changed lines, or the Orchestrator has the per-file count.
- [ ] Tests: unit and integration tests; every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/agent/tools/test_propose_widget.py tests/agent/test_graph.py tests/sync/test_build_registry.py tests/api/test_approvals.py tests/api/test_chat_wiring.py tests/isolation tests/db/test_roles.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-309 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
