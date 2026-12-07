---
key: AIAD-312
type: task
title: "Wire the approval resume job: enqueue, worker registration and deploy"
status: done
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/261
---
## Goal
The wiring for the `agent.resume` job: the approve and reject decision transaction enqueues the job, the `worker` registers and runs the AIAD-309 handler, and the deploy configuration gives the `worker` what it needs. Risk: risk:high. Estimate: M.

TL decisions so far (relayed by the main session, 2026-12-04):
- The queue worker resumes the graph, not the API.
- The `worker` is the consumer: it claims the job with `aiad_worker` and does all data work through `aiad_app` under RLS.
- `GET /api/approvals` changes no state.
- Briefs withdrawn by TL decision (a) on PR #206. The design is now merged: ADR-003 and ADR-006, Amendment 2026-12-04 (PR #207, 2026-12-04).

Brief: [docs/tasks/AIAD-312.md](../../tasks/AIAD-312.md). It follows the merged design. The `Settings` per-process rule for `SESSION_SECRET` already shipped with AIAD-333 (PR #219): `create_app` checks it, `Settings` does not. This task adds the worker test only. `deploy/compose.yaml` still gives the `worker` no `AIAD_APP_DB_PASSWORD` and none of the four AI turn limits (`AI_ANSWER_TIMEOUT_SECONDS`, `AI_SQL_TIMEOUT_MS`, `AI_SQL_ROW_CAP`, `AI_MAX_TOOL_CALLS`); this task adds them.

Requirements: REQ-012, REQ-035, REQ-043, REQ-055, REQ-060, REQ-067, REQ-068, REQ-072, REQ-081 · Sprint: 2

## Areas likely touched
- `backend/src/aiad/dashboards/apply.py` (enqueue in the decision savepoint), `backend/src/aiad/api/approvals.py` (docstring)
- `backend/src/aiad/worker.py` (`main()` builds the `aiad_app` engine), `backend/src/aiad/api/chat.py` (thread lock, Problem 409, `timeout_seconds` for `run_events`)
- `deploy/compose.yaml` (always-check path: `AIAD_APP_DB_PASSWORD` and the four AI turn limits for `worker`), `docs/architecture.md` §1.2, §2, §3.3, §6, `docs/api/openapi.yaml` (409 and the configurable timeout on the chat message call), `docs/runbook.md` (worker start-up settings)
- `backend/tests/api/test_approval_resume.py` (new), `backend/tests/api/test_chat.py`, `backend/tests/api/test_approvals.py`, `backend/tests/test_config.py`, `backend/tests/test_compose_worker_env.py` (new); `scripts/check-compose.mjs` and `.github/workflows/ci.yml` do not change

## Acceptance checks
- Given an approve or a reject, when it commits, then one `agent.resume` job exists (lane `low`, dedupe key per proposal). A decision refused after the claim (missing target widget) rolls back the savepoint and leaves no job (REQ-043, REQ-012).
- Given a paused turn, when the user approves and the job runs through `claim()` and `process()`, then the thread ends with an AI reply and the job is `done` (REQ-043).
- Given a tenant at its cap, when a resume job runs, then the provider gets no request (REQ-081, REQ-060).
- Given a running resume on a thread, when the user posts a chat message there, then the API returns Problem 409. The lock is released on every stream path. The chat turn uses `AI_ANSWER_TIMEOUT_SECONDS`, not the hard-coded 30 s (REQ-035, REQ-072).
- Given `AIAD_ENV=staging` and no `SESSION_SECRET`, then the worker settings load and `create_app` refuses to start (REQ-068).
- A test of `deploy/compose.yaml` in `backend/tests/` asserts that the `worker` has `AIAD_APP_DB_PASSWORD` and no `SESSION_SECRET`, that the `worker` and the `api` get the same four AI turn limits, and that no application service has `AIAD_OWNER_DB_PASSWORD` (REQ-067, REQ-072).
- Only the `agent.resume` handler receives the `aiad_app` engine (AIAD-309 registry test).
- End-to-end check: `cd backend && uv run pytest -q tests/api/test_approval_resume.py tests/api/test_approvals.py tests/api/test_chat.py tests/test_config.py tests/sync/test_build_registry.py tests/test_compose_worker_env.py tests/isolation && cd ../deploy && uvx --from pytest==8.4.2 pytest -q tests`

## Decisions (Tech Lead decision 2026-12-04, relayed by the Orchestrator)
- REQ-081 fair share for resumed turns: record the fair-share gap in `docs/architecture.md` §6 and add the cost cap check for resumed turns (REQ-081, first criterion). No fair-share limiter task.

## Split point
- If the PR grows past 400 lines: the chat path (thread lock in `post_message`, Problem 409, `timeout_seconds` for `run_events`, and their `test_chat.py` cases) becomes its own PR and merges before the enqueue PR.

## Dependencies
- AIAD-309
- AIAD-334
- AIAD-176

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (planner): Split from AIAD-309 after PR #206 review. Needs the ADR-003 amendment (worker also connects as aiad_app) merged by the Tech Lead first.
- 2026-12-04 (planner): TL decision (a) on PR #206 (relayed by the main session, 2026-12-04): brief withdrawn; the solution-architect designs the resume with the ADR-003/006 amendments (PR #207), then the brief follows.
- 2026-12-04 (planner): Brief written: docs/tasks/AIAD-312.md, from ADR-003 and ADR-006, Amendment 2026-12-04 (PR #207). Areas, acceptance checks and open question Q1 (REQ-081 fair share for resumed turns) set. The SESSION_SECRET per-process rule shipped with AIAD-333 (PR #219); this task adds the worker test only.
- 2026-12-04 (planner): Review of PR #226 (ddf7eeb): the worker also gets AI_ANSWER_TIMEOUT_SECONDS, AI_SQL_TIMEOUT_MS, AI_SQL_ROW_CAP and AI_MAX_TOOL_CALLS (same controls as the api); post_message passes settings.ai_answer_timeout_seconds to run_events; the savepoint rollback test uses the missing target widget; the compose test moves to backend/tests/; split point named.
- 2026-12-04 (planner): Second review of PR #226 (e2c5f88): docs/api/openapi.yaml (409, configurable timeout) and docs/runbook.md (worker start-up settings) added to the brief; depends also on AIAD-334 (thread lock).
- 2026-12-04 (planner): Tech Lead decision 2026-12-04 (relayed by the Orchestrator) recorded: record the REQ-081 fair-share gap in docs/architecture.md and add the cost cap check; no fair-share limiter task.
- 2026-12-07: backlog -> ready (dependencies done)
- 2026-12-07: ready -> in_progress
- 2026-12-07: REQ-081 gap, decided by the Tech Lead on 2026-12-04: no fair-share limiter exists, and resumed turns run in the worker outside the api process. A resume counts toward the monthly cap (checked before each model call) but not toward the fair share. Recorded in docs/architecture.md section 6.
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (orchestrator): Tech Lead 2026-12-07 via main session: no split. PR #261 merges as is (about 615 changed lines) when the review approves. Review of 5795d93 (APPROVE) left non-blocking findings for a follow-up item: (1) chat.py:246, the thread lock is not released if the commit of the request session fails before the response starts; (2) chat.py:278, on a disconnect during backpressure the BackgroundTask can release the lock while pump() still runs the turn; (3) worker.py:84, engines not disposed if start-up fails before the try; (4) architecture.md:79 still says a 30 s deadline instead of AI_ANSWER_TIMEOUT_SECONDS; (5) test_approval_resume.py:105, the job delete hits every tenant. IT Ops after the Dev deploy: confirm AIAD_APP_DB_PASSWORD, AI_ANSWER_TIMEOUT_SECONDS, AI_SQL_TIMEOUT_MS, AI_SQL_ROW_CAP and AI_MAX_TOOL_CALLS in the Dev .env and that the worker stays running.
- 2026-12-07 (orchestrator): in_review -> done
