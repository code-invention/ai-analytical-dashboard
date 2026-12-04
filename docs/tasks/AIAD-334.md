# AIAD-334: Add the agent thread lock and the per-model-call cap hook

**Story:** AIAD-55 · **Requirement IDs:** REQ-035, REQ-060, REQ-081 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — It adds a lock that will serialise chat turns and resumes on one thread, and a hook on the AI cost cap check. It touches no auth path, no personal data, no migration and no deploy file. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-334-thread-lock-cap-hook` off `development`
**ADRs:** ADR-006, Amendment 2026-12-04 (`project/decisions/adr-006-ai-agent-framework.md`); ADR-003 (database roles)
**Origin:** Split from AIAD-309 after the review of planning PR #226 (2026-12-04): AIAD-309 was size L. This split moves the lock to a predecessor task of AIAD-309; PR #234 (open, Tech Lead merge path) proposes to change ADR-006, Amendment 2026-12-04 to name AIAD-334 for the lock module; until it merges, the ADR still names AIAD-309 for it. The design does not change.

## Goal
Two building blocks for the approval resume (AIAD-309), with tests and with no runtime change:
- a per-thread advisory lock, `agent/thread_lock.py`, that the resume and (later) the chat turn take, so only one graph run writes to a checkpointer thread at a time;
- an optional `before_model` hook in `build_graph`, and a `cap_each_model_call` switch in the turn factory, so a resumed turn checks the cost cap right before each model call (REQ-060).

## Context
Read ADR-006, section "Amendment 2026-12-04" (parts "Context" and "Decision": the lock and the cap check). The points below repeat what the code needs.

### Files to add
- `backend/src/aiad/agent/thread_lock.py`, `backend/tests/agent/test_thread_lock.py`.

### Files to change
- `backend/src/aiad/agent/graph.py`: the optional `before_model` hook.
- `backend/src/aiad/agent/compose.py`: the `cap_each_model_call` keyword of the turn factory.
- `backend/tests/agent/test_graph.py`, `backend/tests/agent/test_compose.py`.

### Existing code to use (read these)
- Graph: `backend/src/aiad/agent/graph.py` (`build_graph`; the nodes `guard`, `agent`, `answer`; the `guard` node runs only from `START`, so a resumed run skips it).
- Turn factory: `backend/src/aiad/agent/compose.py` (`build_turn_factory`; `factory(context, *, dashboard_id=None)`). The API calls `factory(context)` or `factory(context, dashboard_id=...)` (`backend/src/aiad/api/chat.py`, `post_message`).
- Cap guard: `backend/src/aiad/agent/guard.py` (`CapGuard.ensure_under_cap(context)` raises `CapReachedError`). `guard.py` imports `graph.py`, so `graph.py` must not import `guard.py` (import cycle): the hook raises the error itself.
- An existing advisory lock in the code: `_LOCK` in `backend/src/aiad/sync/queue.py`.
- Test patterns: `FakeModel` in `backend/tests/agent/test_graph.py`; Postgres fixtures `migrated_url`, `owner_url` (`backend/tests/db/conftest.py`) and `role_url` (`backend/tests/isolation/support.py`).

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
- The lock touches no table, so it needs no tenant context. `aiad_app` has EXECUTE on the advisory lock functions (PUBLIC default; only `set_config` is revoked, ADR-003).

`build_graph(..., before_model: Callable[[], Awaitable[None]] | None = None)`: when set, the `agent` node and the `answer` node await it right before their model call. The hook raises to stop the turn. The default `None` keeps the API path unchanged.

`factory(context, *, dashboard_id=None, cap_each_model_call=False)` in `compose.py`: with `True`, the graph gets a `before_model` hook that awaits `cap_guard.ensure_under_cap(context)`. The API does not pass the keyword, so the chat path does not change.

## Constraints
- No runtime change: no caller of `thread_lock` and no caller of `cap_each_model_call=True` in this task. AIAD-309 and AIAD-312 add the callers.
- No change to `api/`, `worker.py` or `deploy/`. No migration, no new grant.
- No new runtime dependency.
- Synthetic data only in code and tests (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 400 changed lines; stop and tell the Orchestrator if it grows.
- Stack per ADR-001; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The resume handler and its registry entry: AIAD-309.
- The lock in `post_message` (Problem 409) and the enqueue: AIAD-312.
- Anything else not named in the Goal; note it as a comment on the item.

## Done when
- [ ] Given a held lock on a thread, when a second holder calls `thread_lock` with `wait_seconds=0`, then it raises `ThreadBusyError` at once (REQ-035).
- [ ] Given a lock held for less than `wait_seconds`, when a second holder waits, then it gets the lock after the first one releases it. Given a lock held longer than `wait_seconds`, then the second holder raises `ThreadBusyError` after about `wait_seconds` (REQ-035).
- [ ] Given two different threads, then neither lock blocks the other (REQ-035).
- [ ] Given a holder that exits normally, raises an exception, or is cancelled, then the lock is free afterwards, and a pooled connection returned to the pool holds no lock (REQ-035).
- [ ] All `thread_lock` tests run on Postgres with role `aiad_app` (`role_url`).
- [ ] Given `before_model` that raises on its second call, when a turn makes two model calls, then the model is called once and the error reaches the caller. Given `before_model=None`, then the existing `test_graph.py` tests pass unchanged (REQ-060, REQ-081).
- [ ] Given `cap_each_model_call=True` and a tenant at its cap, when the turn runs, then the provider gets no call and `CapReachedError` reaches the caller. Given the default, then the graph has no `before_model` hook (REQ-060, REQ-081).
- [ ] Tests: unit and integration tests; every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_thread_lock.py tests/agent/test_graph.py tests/agent/test_compose.py tests/api/test_chat.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-334 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
