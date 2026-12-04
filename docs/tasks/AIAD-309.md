# AIAD-309: Build the approval resume job handler

**Story:** AIAD-55 · **Requirement IDs:** REQ-039, REQ-043, REQ-055, REQ-060, REQ-066, REQ-067, REQ-072, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — The handler acts as a signed-in user (role `aiad_app`, user context from `app.user_account`) in a process without a login session, and it runs model calls that count toward the tenant's AI cost cap (auth context, personal data). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-176 (done, PR #203)
**Branch:** `feat/AIAD-309-resume-handler` off `development`
**ADRs:** ADR-006, Amendment 2026-12-04 (`project/decisions/adr-006-ai-agent-framework.md`); ADR-003, Amendment 2026-12-04 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`); ADR-007 (job queue)

## Goal
A tested `agent.resume` job handler and a per-thread advisory lock. After a widget decision, the handler resumes the paused agent turn of that proposal, as `aiad_app` under RLS, with a cost cap check before each model call, the answer timeout and the audit callback. This task changes no runtime behaviour: nothing enqueues the job and the worker does not register the handler yet. AIAD-312 does the enqueue, the worker start-up, the chat lock and the deploy wiring.

## Context
Read the two amendments of 2026-12-04 first (ADR-006 and ADR-003, section "Amendment 2026-12-04"). They are the design of this task. The points below repeat what the code needs.

### Files to add
- `backend/src/aiad/agent/thread_lock.py`: the per-thread advisory lock (the ADR names this module).
- `backend/src/aiad/agent/resume.py`: the job kind, the payload contract and the handler factory.
- `backend/tests/agent/test_thread_lock.py`, `backend/tests/agent/test_resume.py`.

### Files to change
- `backend/src/aiad/agent/graph.py`: an optional `before_model` hook in `build_graph`.
- `backend/src/aiad/agent/compose.py`: the turn factory passes the hook through on request.
- `backend/src/aiad/worker.py`: `build_registry` gets an optional `app_engine`; `main()` does not pass it yet.
- `backend/tests/agent/test_graph.py`, `backend/tests/sync/test_build_registry.py`.

### Existing code to use (read these)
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
`backend/src/aiad/agent/thread_lock.py`:
```python
class ThreadBusyError(Exception): ...

@asynccontextmanager
async def thread_lock(engine: AsyncEngine, thread: str, *, wait_seconds: float) -> AsyncIterator[None]:
    """Hold the advisory lock of one checkpointer thread; ThreadBusyError when not taken in time.
    wait_seconds=0 makes exactly one try (the chat turn of AIAD-312)."""
```
- One dedicated connection of the given engine and one open transaction for the whole hold. Take the lock with `pg_try_advisory_xact_lock(hashtextextended('aiad.agent.thread:' || :thread, 0))`. Poll with a short sleep until it is taken or `wait_seconds` runs out.
- Use the transaction-level lock: the end of the transaction (commit, rollback, closed connection, a pooled connection that is reset) always releases it. Do not use the session-level `pg_advisory_lock`: a pooled connection can keep it.
- The lock touches no table, so it needs no tenant context. `aiad_app` has EXECUTE on the advisory lock functions (PUBLIC default; only `set_config` is revoked).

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

`build_graph(..., before_model: Callable[[], Awaitable[None]] | None = None)`: when set, the `agent` node and the `answer` node await it right before their model call. The hook raises to stop the turn. The default `None` keeps the API path unchanged.

`factory(context, *, dashboard_id=None, cap_each_model_call=False)` in `compose.py`: with `True`, the graph gets `before_model` that awaits `cap_guard.ensure_under_cap(context)`. The API does not pass the keyword, so the chat path does not change.

`build_registry(engine, settings, app_engine: AsyncEngine | None = None)`: with `app_engine`, the registry also maps `KIND` to `make_resume_handler(app_engine, settings)`. Only this handler receives `app_engine`. `main()` does not pass `app_engine` in this task.

### Handler steps
The handler ignores the `aiad_worker` session that `process()` gives it. It does all data work through `app_engine` (ADR-003, Amendment 2026-12-04).
1. Validate the payload with a Pydantic model (`extra="forbid"`, `proposal_id: UUID`, `user_id: UUID`). A bad payload ends the job (`done`) with the log event `agent_resume_skipped`, `reason="bad_payload"`.
2. Transaction 1 (`tenant_session(app_engine, TenantContext(job.tenant_id, user_id, ()))`): read `roles` from `app.user_account` for that user. Take the roles only from this row, never from the payload. No row, or no `management` role: end with `agent_resume_skipped`, `reason="not_management"` (see open question Q2 in the item).
3. Transaction 2 (`TenantContext(job.tenant_id, user_id, roles)`): `apply.find(session, proposal_id)`. End with `agent_resume_skipped` when the row is missing (`reason="no_proposal"`), when `row.user_id` is not the payload user (`reason="user_mismatch"`), or when `row.status` is `pending` (`reason="undecided"`). The decision is `row.status == "approved"`. Take it only from this row, never from the payload.
4. `thread = thread_id(job.tenant_id, user_id, str(row.session_id))`.
5. `async with thread_lock(app_engine, thread, wait_seconds=lock_wait)`. A `ThreadBusyError` propagates, so it counts as one attempt (retry with the ADR-007 backoff). A wait within the bound costs no attempt. `lock_wait = settings.ai_answer_timeout_seconds + 15`. This value is a planner proposal, see open question Q1 in the item. Today the chat path does not use `AI_ANSWER_TIMEOUT_SECONDS`: `post_message` calls `run_events` without `timeout_seconds`, so a chat turn stops at the hard-coded 30 s (`agent/stream.py`). AIAD-312 passes `settings.ai_answer_timeout_seconds` to `run_events`. The chat lock is also held after the deadline, through `_with_proposals` and the SSE drain; the 15 s margin covers that tail.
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

## Constraints
- No runtime change: no enqueue, no change to `main()` in `worker.py`, no change to `api/chat.py` or `api/approvals.py`, no change to `deploy/`.
- No migration, no new grant, policy, role membership or role (ADR-003, Amendment 2026-12-04, Limits). The isolation suite and the grant tests do not change and still pass.
- The handler never writes a widget, a `widget_proposal` row or a decision audit row (REQ-067). Its only writes are the checkpoints of the turn and the audit rows of the audit callback.
- Every transaction sets the tenant context with `tenant_session` (`set_config(..., true)`).
- No new runtime dependency.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines. The tests make up most of the diff. If it grows past 400 lines, stop and tell the Orchestrator; the split point is `thread_lock.py` with its tests.
- Stack per ADR-001; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The enqueue in the approve and reject transaction, the `aiad_app` engine in `worker.main()`, the chat lock with Problem 409 in `post_message`, `deploy/compose.yaml`, the REQ-081 check for resumed turns and the architecture follow-ups: AIAD-312.
- Rescheduling a capped resume after the month boundary (ADR-006: not done).
- Streaming a resumed answer into an open chat (ADR-006, Limits).
- Anything else not named in the Goal; note it as a comment on the item.

## Done when
- [ ] Given an approved proposal and a thread paused on its interrupt, when the handler runs, then it resumes that interrupt by its ID, the `propose_widget` result says `approved`, the model runs, and the thread ends with an AI reply (REQ-043). The same for a rejected proposal with `rejected`.
- [ ] Given two pending proposals on one thread, when the job of proposal A runs, then only interrupt A gets a decision and proposal B stays pending. When the job of B runs, then B gets its own decision. Pin the observed LangGraph 1.2.25 behaviour for two `propose_widget` calls in one AI message in the test. If LangGraph cannot pause both, test two proposals in two turns and say so in the PR (REQ-043).
- [ ] Given a stale proposal whose interrupt is gone and a thread that went on (an AI reply or a `HumanMessage` after its result), when the handler runs, then it returns with no model call (REQ-043).
- [ ] Given a model error on attempt 1 after the resume, when the job runs again, then the thread is in the safe retry state, the handler continues from the checkpoint, the model runs once more, and the thread has exactly one result for the proposal (REQ-043).
- [ ] Given the thread lock held by another holder for less than the bound, when the handler runs, then it waits and then resumes. Given the lock held longer than the bound, then the handler raises `ThreadBusyError` (one attempt). Given `wait_seconds=0` and a held lock, then `thread_lock` raises at once. Given two different threads, then neither blocks the other. The lock is released after a normal exit, an exception and a cancellation (Postgres test, role `aiad_app`).
- [ ] Given a tenant at its cost cap, when the handler runs, then the model gets no call, the log has `agent_resume_capped`, and the job ends `done` (REQ-060). Given the cap reached between two model calls of the resumed turn, then the second call does not happen (`before_model` test in `test_graph.py`).
- [ ] Given a model slower than the answer timeout, when the job runs through `process()` until `max_attempts`, then every attempt raises `ResumeTimeoutError`, the job ends `failed` with `last_error = 'ResumeTimeoutError'`, and the committed decision and widget stay (REQ-072).
- [ ] Given a timeout on attempt 1 and success on attempt 2, then `app.audit_event` has `model_call` rows of both attempts for the tenant and the user (REQ-055).
- [ ] Given a payload user without the `management` role in `app.user_account`, a payload user who is not the proposal's user, an undecided proposal, or a proposal of another tenant, when the handler runs, then the model gets no call and nothing is written (REQ-066, REQ-067).
- [ ] Given any handler run, then the counts of `app.widget`, the `app.widget_proposal` rows and the `approval` audit rows do not change (REQ-067).
- [ ] Given a paused turn with a live lookup result before the proposal, when the handler resumes it, then the resumed model sees the `REMOVED` placeholder in place of that result, and no lookup result is in the checkpoint (REQ-039, REQ-077).
- [ ] Given `build_registry(engine, settings, app_engine=sentinel)`, when every handler factory that `build_registry` calls is patched with a recorder, then only `make_resume_handler` receives the sentinel, and `KIND` is in the registry. Without `app_engine`, `KIND` is not in the registry (ADR-003, Amendment 2026-12-04, technical control; REQ-067).
- [ ] At least one handler test runs on Postgres: role `aiad_app` (`role_url`), the Postgres checkpointer (`open_checkpointer`), a synthetic tenant, user, dashboard, chat session and decided proposal (REQ-066).
- [ ] The existing tests of `test_graph.py`, `tests/api/test_chat.py`, `tests/api/test_approvals.py`, `tests/isolation` and `tests/db/test_roles.py` pass unchanged.
- [ ] Tests: unit and integration tests; every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/agent/test_thread_lock.py tests/agent/test_graph.py tests/sync/test_build_registry.py tests/api/test_approvals.py tests/isolation tests/db/test_roles.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-309 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
