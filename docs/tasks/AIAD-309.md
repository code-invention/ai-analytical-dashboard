# AIAD-309: Resume the agent graph after an approval through the job queue

**Story:** AIAD-55 · **Requirement IDs:** REQ-012, REQ-043, REQ-055, REQ-060, REQ-067, REQ-068 · **Labels:** backend · **Estimate:** L, as a planned split into two PRs of size M (see Delivery plan) · **Sprint:** 2
**Risk:** risk:high — It drives the only AI-triggered write path (the agent turn after a widget approval), runs model calls from a background job, and gives the `worker` service the `aiad_app` database password (TL decision relayed by the main session, 2026-12-04, option (i)). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014, amended 2026-12-02 and 2026-12-03).
**Depends on:** AIAD-176 (approvals API, PR #203; after the Tech Lead decision of 2026-12-04 it only commits the decision and does not resume the graph)
**Branches:** `feat/AIAD-309-resume-handler` (PR 1), then `feat/AIAD-309-resume-wiring` (PR 2), both off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)
**Origin:** Tech Lead decision 2026-12-04 (relayed by the main session) after five code reviews of PR #203 (AIAD-176).

## Goal
After a user approves or rejects a widget proposal, the paused agent turn finishes reliably: the decision transaction enqueues one durable job, and a single consumer resumes the LangGraph checkpoint by interrupt ID with the stored decision. A process restart, a model error or the monthly cost cap never loses the resume, never runs it twice at the same time, and never applies a widget (the widget is already applied, or not, by the committed decision).

## Context
- **Decision path (AIAD-176, PR #203).** `POST /api/approvals/{id}/approve|reject` in `backend/src/aiad/api/approvals.py` and `backend/src/aiad/dashboards/apply.py` commit one transaction: claim the pending row of `app.widget_proposal` (`UPDATE ... WHERE status = 'pending' RETURNING`), write the widget as `aiad_app` (approve only), write the audit row. The cut-down PR #203 does not resume the graph. Read the merged code first; names may differ from this brief.
- **Earlier resume code, for reference only:** PR #203 head `82115e6` (`git show 82115e6:backend/src/aiad/api/approvals.py`): `_scan`, `_resume_all`, `_stale_plans` and the GET retry. Do not bring back the GET retry or the `BackgroundTask`.
- **Failure cases to cover.** Read the five `## Code review` comments on PR #203 (`gh pr view 203 --comments`). In short:
  1. The checkpointer uses its own autocommit connection (`backend/src/aiad/agent/checkpointer.py`), so the resume is never part of the decision transaction. The decision commits first; the resume follows.
  2. A bare `Command(resume=...)` on the session thread can give the decision to the wrong interrupt (a stale proposal P1, or parallel proposals P1 and P2 in one turn). Resume by interrupt ID.
  3. On resume, `propose_widget` is bound only when the turn factory gets `dashboard_id` (`backend/src/aiad/agent/compose.py`, `tools_for` and `factory(context, *, dashboard_id=None)`). Without it, `allowed()` in `backend/src/aiad/agent/graph.py` refuses the call and the model hears `NOT_ALLOWED`.
  4. The resume model call must respect the cost cap: `CapGuard.ensure_under_cap` in `backend/src/aiad/agent/guard.py` raises `CapReachedError`. The graph `guard` node runs only from `START`, so it does not protect a resume.
  5. A GET that starts model runs is a side effect on a safe method (REQ-068) and lets two GETs resume the same checkpoint at once.
  6. A later chat message removes the unanswered tool call (`_dangling_calls` in `graph.py`), so the interrupt of an old proposal can be gone.
- **Job queue (ADR-007, `docs/architecture.md` §5).** `app.job` (migration `0010_job_queue.py`), `backend/src/aiad/sync/queue.py`: `enqueue(session, tenant_id, kind, lane, payload=, dedupe_key=, run_after=)` inserts in the caller's transaction (one open job per tenant and `dedupe_key`); `claim` uses `FOR UPDATE SKIP LOCKED` with a lease and fences a stale holder by `attempts`; `fail(..., retry=True)` requeues with `backoff()` (30 s doubling, capped at 1 h) until `max_attempts`; `complete` ends it. Handlers by kind: `build_registry` in `backend/src/aiad/worker.py`; the loop with heartbeat is `backend/src/aiad/sync/worker.py`.
- **Proposal and interrupt.** `backend/src/aiad/agent/tools/propose_widget.py` pauses with `interrupt({"proposal": proposal})`; the proposal ID derives from stable inputs. The thread is `thread_id(tenant_id, user_id, session_id)` from `aiad.agent.checkpointer`. `graph.aget_state(config).interrupts` lists the pending interrupts with their IDs.

## Consumer process (TL decision relayed by the main session, 2026-12-04: option (i))
The resume needs the agent composition (model, tools, checkpointer in schema `agent`). Only `aiad_app` has read and write on schema `agent` and is a member of `aiad_ai` (migration `0001_roles_schemas.py`); `aiad_worker` has neither.
- **Decided: the consumer runs in the `worker` service.** Reading of option (i): the worker claims with its existing `aiad_worker` engine (all tenants), and does all data work through a new `aiad_app` engine under RLS. In detail, the worker claims `agent.resume` jobs from `app.job` with its existing loop and `aiad_worker` engine: register the handler in `build_registry` (`backend/src/aiad/worker.py`) and reuse `process()` from `backend/src/aiad/sync/worker.py`. The handler does all its data work (proposal row, user roles, checkpointer, agent tools) through a new `aiad_app` engine with the tenant and user context, so RLS applies. Do not write a second job loop.
- **Deploy change:** in `deploy/compose.yaml`, the `worker` service gets `AIAD_APP_DB_PASSWORD: ${AIAD_APP_DB_PASSWORD}` and the agent settings that the `api` already has and the turn reads: `AI_ANSWER_TIMEOUT_SECONDS`, `AI_MAX_TOOL_CALLS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` (same `${...}` references, so both services use the same values). `deploy/.env.example` already lists the `AI_*` variables; add only what is new. Both files are always-check paths: name them and every added variable in the PR body as an FYI for the reviewer.
- No new grant, migration or role membership is expected, because `aiad_app` already has what the turn needs. If one turns out to be necessary, stop and report to the Orchestrator.

## Delivery plan (two PRs)
The whole task is about 600 to 800 changed lines with tests, so it is planned as two PRs on two branches, each under 400 lines:
- **PR 1** `feat/AIAD-309-resume-handler`: `backend/src/aiad/agent/resume.py` (the handler, the per-thread lock, the timeout) and `backend/tests/agent/test_resume.py`. The handler is not registered in production and nothing enqueues `agent.resume` yet, so this PR changes no runtime behaviour.
- **PR 2** `feat/AIAD-309-resume-wiring`: the enqueue in the decision transaction, the registration in `build_registry` with the `aiad_app` engine, the `deploy/compose.yaml` and `deploy/.env.example` changes, and the end-to-end test through the approvals API.
- Do not merge the enqueue before the registration: a job of an unknown kind fails at once with `UnknownJobKind` (`_process` in `sync/worker.py`). PR 2 adds both together.
- The item moves to `done` after PR 2.

## Behaviour
- **Enqueue.** In the decision transaction of approve and reject (same session, same tenant context), call `enqueue(..., kind="agent.resume", lane="low", dedupe_key=f"agent.resume:{proposal_id}", payload={...})`. The payload holds only IDs and the decision: `proposalId`, `sessionId`, `userId` (the proposing and deciding user), `dashboardId`, `interruptId` (if AIAD-176 stores it; else the handler finds it, see below), `approved`. No spec, question, answer text or roles. If the decision rolls back, no job exists.
- **Lane: `low`, on purpose.** The `high` lane carries incremental sync, webhooks, reconcile and index updates, and slot 0 of the worker takes only `high` jobs (`HIGH_ONLY` in `sync/worker.py`). A resume holds a slot for up to the answer timeout plus the lock wait, so it must not compete with sync work for freshness (REQ-012). In the `low` lane it runs only on the general slots and only when no `high` job is queued. The cost: a resume can wait behind a long backfill. That is accepted, because the decision and the widget are already committed and only the chat answer is late.
- **Handler contract: raise to retry, return to complete.** A handler in the registry gets `(session, job)` and never calls `queue.fail` or `queue.complete` itself. `_process` in `backend/src/aiad/sync/worker.py` completes the job when the handler returns, and calls `queue.fail(..., retry=True)` (backoff, counts toward `max_attempts`) when it raises. Every "complete" below is a plain return; every "retry" is a raised exception.
- **Handler steps.** Never put a role in the context that `app.user_account` does not hold.
  1. Verify the user first. Read `app.user_account` (the role source, written at login from the Entra groups) through `aiad_app` with a context that has the tenant of the job, the `userId` of the payload and **no roles** (tenant match only). Read it the way `backend/src/aiad/auth/roles.py` and `auth/session.py` do, through the same table or database function, and check in the PR which one `aiad_app` may use. Never take roles from the payload. If the user row is missing, has no roles, or does not hold the Management role that the approvals routes require, return with no model call and log `agent_resume_skipped`. Note: the roles reflect the user's last login; the brief accepts that.
  2. Build the `TenantContext` from the tenant, the user and exactly the roles that step 1 read. Read the proposal row through `aiad_app` with that context (RLS applies). If the row is missing, not decided, or its user differs from `userId`, return with no model call and log `agent_resume_skipped`.
  3. Call `cap_guard.ensure_under_cap(context)`. Let `CapReachedError` raise: the job is retried with backoff; when attempts are used up, it ends `failed` and the decision stays committed. Log `agent_resume_capped` with tenant and job only.
  4. Open the turn with `factory(context, dashboard_id=<proposal dashboard>)`, so `propose_widget` is bound.
  5. Work inside `turn_config(thread, turn.callbacks)` (`backend/src/aiad/agent/graph.py`). This config attaches the `AuditCallback` of the factory (REQ-055) and drops the in-memory lookup results when the turn ends. Call `aget_state` on the thread and find the interrupt whose `value["proposal"]["id"]` equals the proposal ID. Resume that interrupt by its ID with `{"approved": <decision>}` (check the LangGraph 1.x API for resume by interrupt ID, for example `Command(resume={interrupt_id: value})`, and prove it with a test that has two parallel proposals). Run the resumed turn under `asyncio.timeout(settings.ai_answer_timeout_seconds)`; a timeout raises, so the job is retried.
  6. If no interrupt for this proposal exists (dropped by a later message, or already resumed), return with no model call and log `agent_resume_no_interrupt`.
  7. A model, timeout or checkpointer error raises, so the job is retried. The decision and the widget do not change on any retry.
- **Single consumer per thread.** The `dedupe_key` allows one open job per proposal. Two jobs on the same thread (parallel proposals) must not resume at the same time. Hold a lock per thread, for example `pg_advisory_lock` on a hash of the thread ID on a dedicated connection, released in `finally`. **Lock contention must not count toward `max_attempts`.** So wait for the lock inside the handler, with its own explicit bound (for example 120 s, longer than the 30 s answer deadline `AI_ANSWER_TIMEOUT_SECONDS` of the other resume and shorter than the lease that the heartbeat renews). Only a wait that passes the bound raises, and that counts as one attempt. Do not requeue on contention.
- **Durability.** The job row commits with the decision, and the lease and fence in `queue.py` hand a job of a crashed process to the next claim. Do not keep resume state in memory.
- **No state change on GET (REQ-068).** `GET /api/approvals` starts no resume and enqueues no job.
- **Audit.** The resumed turn runs with the `AuditCallback` of the factory (REQ-055), so its model and tool calls get audit rows as in a chat turn.

## Files to change or add
- `backend/src/aiad/dashboards/apply.py` (enqueue in the decision transaction), `backend/src/aiad/api/approvals.py` (only if the enqueue sits there)
- `backend/src/aiad/agent/resume.py` (new: the `agent.resume` handler), `backend/src/aiad/worker.py` (registration in `build_registry`, the `aiad_app` engine)
- Tests: `backend/tests/agent/test_resume.py` (new), `backend/tests/api/test_approvals.py`
- `deploy/compose.yaml` (`worker`: `AIAD_APP_DB_PASSWORD` and the `AI_*` agent settings), `deploy/.env.example` (always-check paths; PR 2 names them in its body as FYI)
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/`, `deploy/`, `eval/cases/`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- The agent keeps no write path to `app` (REQ-067). The resume never writes or changes a widget; only the committed decision does.
- Logs carry only allow-listed keys (`aiad/logging.py`): no proposal spec, question, answer or SQL text.
- Do not change the claim, hash or same-user checks of AIAD-176.
- Two PRs into `development` as in the Delivery plan, Conventional Commits, each under 400 changed lines; tell the Orchestrator if either grows.
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The preview card in the chat (AIAD-177) and the OpenAPI responses (AIAD-308).
- Registration of proposals on GET and the 50-session scan limit of AIAD-176; note a gap as a comment on the item.
- Showing the resumed answer in an open chat (push to the browser). The answer is in the session history when the user reopens it.

## Done when
- [ ] The `worker` service runs the `agent.resume` handler, with an `aiad_app` engine for its data work, and `deploy/compose.yaml` gives `worker` `AIAD_APP_DB_PASSWORD` (option (i)). The PR body names `deploy/compose.yaml` and `deploy/.env.example` as always-check paths.
- [ ] Given an approve, when the decision commits, then exactly one `agent.resume` job exists for the proposal; given a decision that rolls back, then no job exists (REQ-043).
- [ ] Given a queued job, when the handler runs, then the thread resumes the interrupt of this proposal with the decision, `propose_widget` returns `approved` or `rejected` (not `NOT_ALLOWED`), and the turn ends (REQ-043).
- [ ] Given two proposals pending in one turn, when P1 is approved and P2 rejected, then each interrupt gets its own decision, and the two resumes never run at the same time.
- [ ] Given the P2 job claimed while the P1 resume holds the thread lock, when P1 finishes within the wait bound, then P2 takes the lock and resumes its interrupt, and its `attempts` stays 1 (contention costs no attempt).
- [ ] Given a proposing user who no longer has the Management role, has no roles, or has no `app.user_account` row, when the job runs, then it completes with no model call and the committed decision stays.
- [ ] Given a payload `userId` that differs from the proposal's user, when the job runs, then it completes with no model call.
- [ ] Given a later chat message that dropped the interrupt, when the job runs, then it completes without a model call, and the widget and decision stay as committed.
- [ ] Given the cost cap is reached, when the job runs, then no model call happens and the job is requeued with backoff; when attempts are used up, it ends `failed` (REQ-060).
- [ ] Given a resumed turn that runs longer than `AI_ANSWER_TIMEOUT_SECONDS`, when the job runs, then the turn is cancelled, the job is retried with backoff, and the committed decision stays.
- [ ] Given a resumed turn, when it ends, then its model and tool calls have audit rows with the tenant and user of the job (REQ-055), because it ran inside `turn_config` with the factory callbacks.
- [ ] Given a proposing user whose `app.user_account` row lacks Management, when the job runs, then it reads no proposal row and makes no model call, and no context ever holds a role that the row does not hold.
- [ ] Given `agent.resume` jobs that occupy every general worker slot, when an incremental sync job is queued, then the high-only slot still runs it at once (REQ-012).
- [ ] Given a model error on the resume, when the job runs, then it is retried with backoff up to `max_attempts`, and no retry writes a second widget or a second decision audit row.
- [ ] Given a worker that stops in the middle of a resume, when the lease expires, then another claim runs the job (fenced by `attempts`).
- [ ] Given `GET /api/approvals`, when it runs, then no job is enqueued and no model call starts (REQ-068).
- [ ] Tests: pytest with a fake model and the real checkpointer on the test database; names contain REQ-043 (and REQ-060 for the cap). Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-043")`), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: PR 1 `cd backend && uv run pytest -q tests/agent/test_resume.py`; PR 2 `cd backend && uv run pytest -q tests/agent/test_resume.py tests/api/test_approvals.py tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist in the `code-host` skill all green (risk:high, ADR-014).
- [ ] Item AIAD-309 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
