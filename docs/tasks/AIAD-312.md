# AIAD-312: Wire the approval resume job: enqueue, worker registration and deploy

**Story:** AIAD-55 · **Requirement IDs:** REQ-012, REQ-035, REQ-043, REQ-055, REQ-060, REQ-067, REQ-068, REQ-072, REQ-081 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — It gives the `worker` service the `aiad_app` database password (production config, `deploy/compose.yaml`) and turns on a process that acts as a signed-in user without a login session (auth context, personal data). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014). `deploy/compose.yaml` is an always-check path: name it in the PR as FYI.
**Depends on:** AIAD-309, AIAD-334, AIAD-176 (done, PR #203)
**Branch:** `feat/AIAD-312-resume-wiring` off `development`
**ADRs:** ADR-006, Amendment 2026-12-04 (`project/decisions/adr-006-ai-agent-framework.md`); ADR-003, Amendment 2026-12-04 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`); ADR-007 (job queue)

## Goal
After an approve or a reject, the decision transaction enqueues one `agent.resume` job. The `worker` builds an `aiad_app` engine at start-up and registers the AIAD-309 handler. A chat turn takes the same thread lock and answers Problem 409 while a resume runs. The deploy gives the `worker` the `aiad_app` password and no session secret. When this task ships, the paused agent turn continues after every decision.

## Context
Read the two amendments of 2026-12-04 first (ADR-006 and ADR-003, section "Amendment 2026-12-04", parts "Decision", "Limits" and "Consequences"). Read `docs/tasks/AIAD-309.md` for the handler and the payload contract, and `docs/tasks/AIAD-334.md` for the thread lock. The points below repeat what the code needs.

### Files to change
- `backend/src/aiad/dashboards/apply.py`: `approve()` and `reject()` enqueue the job inside their savepoint, after `_claim` and the audit row.
- `backend/src/aiad/api/approvals.py`: the module docstring (the API no longer says that nothing resumes the graph).
- `backend/src/aiad/worker.py`: `main()` creates the `aiad_app` engine and passes it to `build_registry(..., app_engine=...)`; it disposes the engine at shutdown.
- `backend/src/aiad/api/chat.py`: `post_message` takes the thread lock with a single try, and passes `timeout_seconds=settings.ai_answer_timeout_seconds` to `run_events`.
- `deploy/compose.yaml`: the `worker` service gets `AIAD_APP_DB_PASSWORD: ${AIAD_APP_DB_PASSWORD}` and the four AI turn limits that the `api` already gets: `AI_ANSWER_TIMEOUT_SECONDS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` and `AI_MAX_TOOL_CALLS` (same `${...}` references as in the `api` service). Without them, a resumed turn runs on the code defaults and ignores an override set for the `api`; ADR-006, Amendment 2026-12-04 requires "the same controls". The `worker` gets no `SESSION_SECRET` and no `AIAD_OWNER_DB_PASSWORD`.
- `docs/architecture.md`: §1.2, §2, §3.3 and §6 (see "Architecture follow-ups").
- `docs/api/openapi.yaml`: `POST /api/chat/sessions/{id}/messages` gets the response 409 (a resume or an earlier answer runs on this chat). Its description no longer says that the answer stops at a fixed 30 s: it stops at `AI_ANSWER_TIMEOUT_SECONDS` (default 30 s).
- `docs/runbook.md`, section "Worker start-up settings (AIAD-276)": the worker now also needs `AIAD_APP_DB_PASSWORD` (it refuses to start outside dev without it) and gets the four AI turn limits; it still gets no `SESSION_SECRET`.
- Tests: `backend/tests/api/test_approval_resume.py` (new), `backend/tests/api/test_chat.py`, `backend/tests/api/test_approvals.py`, `backend/tests/test_config.py`, `backend/tests/test_compose_worker_env.py` (new compose test).

### Existing code to use (read these)
- AIAD-309 (must be merged first): `backend/src/aiad/agent/resume.py` (`KIND`, `LANE`, `dedupe_key`, `resume_payload`, `make_resume_handler`), `build_registry(engine, settings, app_engine=None)` in `backend/src/aiad/worker.py`.
- AIAD-334 (must be merged first): `backend/src/aiad/agent/thread_lock.py` (`thread_lock`, `ThreadBusyError`).
- `enqueue(session, tenant_id, kind, lane, *, payload, dedupe_key)` in `backend/src/aiad/sync/queue.py`. The session must carry the job's tenant context; `aiad_app` may insert into `app.job` with a tenant match (migration `0010_job_queue.py`). Existing callers: `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/admin/people.py`.
- `Settings.database_url()` in `backend/src/aiad/config.py`: it raises outside dev when `AIAD_APP_DB_PASSWORD` is empty, so the worker fails fast at start-up without it. AIAD-333 (PR #219) already moved the `SESSION_SECRET` check from `Settings` to `create_app` (`backend/src/aiad/main.py:53`), so the worker and the CLI load their settings without it. This is the per-process rule of ADR-003, Amendment 2026-12-04. Do not change it; only add the worker test below.
- The API engine: `request.app.state.engine` (`aiad_app`, `backend/src/aiad/main.py`). The thread ID: `thread_id(...)` in `backend/src/aiad/agent/checkpointer.py` (`_thread` in `chat.py`).
- `process()` and `queue.claim()` in `backend/src/aiad/sync/worker.py` and `queue.py`, for the end-to-end test.
- Test patterns: the fake turn factory and the `db` fixture in `backend/tests/api/test_approvals.py`; `worker_engine` in `backend/tests/sync/conftest.py`; `backend/tests/sync/test_worker.py` already reads `deploy/compose.yaml`. The compose test goes in `backend/tests/`, because `pyyaml` is in the backend environment (`backend/uv.lock`). CI runs `deploy/tests/` with a bare `uvx --from pytest==8.4.2`, which has no YAML parser.

### Enqueue
In `approve()` and `reject()`, inside `async with session.begin_nested():`, after the audit row:
`await enqueue(session, who.tenant_id, resume.KIND, resume.LANE, payload=resume.resume_payload(row.id, who.user_id), dedupe_key=resume.dedupe_key(row.id))`.
A refusal after the claim rolls back the savepoint, so no job exists. Only one refusal comes after the claim: a missing target widget (`_replace` raises `NotFoundError`). The hash-mismatch and foreign-dashboard checks run before `begin_nested()`, so they never reach the enqueue. The dedupe key keeps one open job per proposal.

### Chat lock
- `post_message` takes `thread_lock(request.app.state.engine, thread, wait_seconds=0)` after the cap check and before it returns the `StreamingResponse`. On `ThreadBusyError` it returns Problem 409: "An earlier answer in this chat is still running. Send your message again in a moment." It does not update `chat_session` in that case.
- The stream holds the lock until the turn ends. Release it on every path: the stream ends, the stream fails, the client disconnects, and the response never starts. Use an `AsyncExitStack` that the generator closes in `finally`, and close it again (idempotent) in a `BackgroundTask` of the response, because an unstarted generator never runs its `finally`.
- `post_message` passes `timeout_seconds=settings.ai_answer_timeout_seconds` to `run_events` (today it uses the hard-coded 30 s of `agent/stream.py`). Then the chat turn and the resume use the same answer timeout, and the AIAD-309 lock wait bound (`AI_ANSWER_TIMEOUT_SECONDS + 15` s, Tech Lead decision 2026-12-04, relayed by the Orchestrator) matches the real hold time. The lock is also held after the deadline through `_with_proposals` and the SSE drain; the 15 s margin covers that tail.
- Each running chat turn now holds one more pooled `aiad_app` connection for its duration. Note the effect on `DATABASE_POOL_SIZE` (default 5) in the PR.
- `GET /api/approvals`, `GET /api/chat/sessions/{id}` and `DELETE /api/chat/sessions/{id}` do not take the lock.

### Architecture follow-ups (`docs/architecture.md`)
- §1.2 (container diagram): the `worker` also runs the agent resume.
- §2: the "Agent (inside `api`)" row and the `worker` row: the agent also runs in the `worker` for the resume job.
- §3.3: `worker` in the "Used by" column of the `aiad_app` row.
- §6: the fair-share note: the limiter runs in the `api` process, and resumed turns run in the `worker`. The apply row stays true: the API writes the widget. Record the REQ-081 gap here (see below).

### REQ-081 for resumed turns
ADR-006, Amendment 2026-12-04, Limits: "either the resume counts toward the fair share, or AIAD-312 records the gap and its effect for the Tech Lead". No fair-share limiter exists in the code today (`grep -ri fair backend/src` finds only the job queue). Decided (Tech Lead decision 2026-12-04, relayed by the Orchestrator): record the gap and add the cost cap check; no fair-share limiter task. Do this:
- Add the REQ-081 check for resumed turns: Given a tenant at its cap and a decided proposal, when the job runs through the real wiring (approve → job → `process()`), then the provider gets no request and the job ends `done`.
- Record the fair-share gap and its effect in §6 and as a comment on the item.

## Constraints
- No migration, no new grant, policy, role membership or role (ADR-003, Amendment 2026-12-04, Limits).
- The `worker` uses `aiad_app` only for the `agent.resume` job. Sync, outbox, retention and every other job stay on `aiad_worker`. The AIAD-309 registry test must still pass.
- Only the `api` holds `SESSION_SECRET`. No application service (`api`, `worker`, `web`) gets `AIAD_OWNER_DB_PASSWORD`.
- Add no new environment variable. `AIAD_APP_DB_PASSWORD` and the four AI turn limits already exist for the `api` (architecture §12); check that `deploy/.env.example` lists them.
- Do not change `scripts/check-compose.mjs` (a Tech Lead merge path: the PR would then need the Tech Lead's merge) or `.github/workflows/ci.yml`, so the PR stays agent-mergeable. The compose test runs in the existing backend test step.
- This PR must not merge before the ADR-003 amendment (merged 2026-12-04, PR #207), AIAD-334 and AIAD-309.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator. The split point is the chat path: the thread lock in `post_message` with Problem 409, the `timeout_seconds` change and their `test_chat.py` cases become their own PR. That PR must merge before the enqueue PR, so a chat turn and a resume never run on one thread at the same time.
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The handler and its tests: AIAD-309. The thread lock and the `before_model` hook: AIAD-334.
- A fair-share limiter across processes (REQ-081): not planned (Tech Lead decision 2026-12-04, relayed by the Orchestrator).
- Streaming a resumed answer into an open chat, and a "busy" state in the chat UI (ADR-006, Limits).
- The AIAD-310 evaluation container.
- Anything else not named in the Goal; note it as a comment on the item.

## Done when
- [ ] Given an approve through `POST /api/approvals/{id}/approve`, when it commits, then `app.job` has one row with `kind = 'agent.resume'`, `lane = 'low'`, `dedupe_key = 'agent.resume:<id>'` and the payload `{proposal_id, user_id}`; the same for a reject (REQ-043, REQ-012).
- [ ] Given an approve that is refused after the claim (the target widget no longer exists, so `_replace` raises `NotFoundError`), then the savepoint rolls back and no job row exists. Given a hash mismatch (refused before the claim), then no job row exists either. Given a second decision on the same proposal (409), then there is still one job row (REQ-043).
- [ ] End-to-end: given a chat turn paused on `propose_widget` (fake model, Postgres checkpointer as `aiad_app`), when the user approves and the job runs through `queue.claim()` and `process()` with the handler from `make_resume_handler`, then the thread ends with an AI reply, the job is `done`, and the widget write and the decision audit row come from the API only (REQ-043, REQ-067).
- [ ] Given a tenant at its cap and a decided proposal, when the job runs through the same path, then the provider gets no request and the job ends `done` (REQ-081, REQ-060).
- [ ] Given a resume that holds the thread lock, when the user posts a chat message on that thread, then the API returns Problem 409 and does not start a turn. Given no resume, then the chat turn runs as before, with the answer timeout from `AI_ANSWER_TIMEOUT_SECONDS`. The lock is released after a normal stream, a failed stream, a client disconnect and a response that never starts (REQ-035).
- [ ] Given `AIAD_ENV=staging`, `AIAD_WORKER_DB_PASSWORD`, `AIAD_APP_DB_PASSWORD`, a valid `CREDENTIALS_ENCRYPTION_KEY` and no `SESSION_SECRET`, when the worker settings load and `database_url()` and `worker_database_url()` run, then no error is raised. Given the same environment, when `create_app` runs, then it refuses to start with "SESSION_SECRET" (REQ-068).
- [ ] A test of `deploy/compose.yaml` in `backend/tests/` (parsed with `yaml.safe_load`) asserts: the `worker` service has `AIAD_APP_DB_PASSWORD`; the `worker` and the `api` have the same values for `AI_ANSWER_TIMEOUT_SECONDS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP` and `AI_MAX_TOOL_CALLS`; the `worker` has no `SESSION_SECRET`; no application service has `AIAD_OWNER_DB_PASSWORD` (REQ-067, REQ-068, REQ-072).
- [ ] The registry test of AIAD-309 passes: only the `agent.resume` handler receives the `aiad_app` engine (REQ-067).
- [ ] `docs/architecture.md` §1.2, §2, §3.3 and §6 are updated; §6 states the REQ-081 fair-share gap for resumed turns.
- [ ] `docs/api/openapi.yaml` lists the 409 of `POST /api/chat/sessions/{id}/messages` and the configurable answer timeout; the existing OpenAPI checks pass.
- [ ] `docs/runbook.md` ("Worker start-up settings") lists `AIAD_APP_DB_PASSWORD` and the four AI turn limits for the worker.
- [ ] The existing tests of `tests/api/test_approvals.py`, `tests/api/test_chat.py`, `tests/isolation` and `tests/db/test_roles.py` pass.
- [ ] Tests: integration tests; every new test carries its requirement ID in the name and `@pytest.mark.req("REQ-0xx")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_approval_resume.py tests/api/test_approvals.py tests/api/test_chat.py tests/test_config.py tests/sync/test_build_registry.py tests/test_compose_worker_env.py tests/isolation && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`
- [ ] After the merge and the next Dev deploy, the Orchestrator checks the Dev deploy summary: the `worker` block shows `running` with a stable restart count. Record the result as a comment on the item.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (risk:high, ADR-014).
- [ ] Item AIAD-312 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
