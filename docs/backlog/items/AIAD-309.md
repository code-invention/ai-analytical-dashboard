---
key: AIAD-309
type: task
title: Resume the agent graph after an approval through the job queue
status: backlog
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: L
---
## Goal
After approve or reject (AIAD-176, PR #203, which only commits the decision), the decision transaction enqueues one `agent.resume` job on the Postgres job queue (`app.job`, ADR-007). A single consumer resumes the LangGraph checkpoint by interrupt ID with the stored decision, with the proposal dashboard bound so `propose_widget` is allowed. The job survives a process restart, has an attempt cap and backoff, checks the cost cap (`cap_guard.ensure_under_cap`) before the model call, and handles parallel proposals and an interrupt dropped by a later message. `GET /api/approvals` changes no state.

Brief: [docs/tasks/AIAD-309.md](../../tasks/AIAD-309.md) · Requirements: REQ-012, REQ-043, REQ-055, REQ-060, REQ-067, REQ-068 · Sprint: 2 · Branches: `feat/AIAD-309-resume-handler` (PR 1), `feat/AIAD-309-resume-wiring` (PR 2)

Delivery: estimate L, planned as two PRs (PR 1 handler and tests, no runtime change; PR 2 enqueue, registration and deploy wiring; see the brief). Lane `low`, so resumes never take sync capacity (REQ-012).

Consumer process (TL decision relayed by the main session, 2026-12-04): option (i), read as: the worker claims with its existing `aiad_worker` engine (all tenants) and does all data work through a new `aiad_app` engine under RLS. The `worker` claims the job from `app.job` and does the resume through an `aiad_app` engine (RLS); the `worker` service gets `AIAD_APP_DB_PASSWORD`.

## Areas likely touched
- `backend/src/aiad/dashboards/apply.py` (enqueue in the decision transaction), `backend/src/aiad/api/approvals.py`
- `backend/src/aiad/agent/resume.py` (new handler), `backend/src/aiad/worker.py` (registration, `aiad_app` engine)
- `backend/tests/agent/test_resume.py`, `backend/tests/api/test_approvals.py`
- `deploy/compose.yaml` (`worker`: `AIAD_APP_DB_PASSWORD`), `deploy/.env.example` (always-check paths)

## Acceptance checks
- Given an approve, when the decision commits, then exactly one `agent.resume` job exists for the proposal; given a rollback, then no job exists (REQ-043).
- Given a queued job, when the handler runs, then the interrupt of this proposal resumes with the decision and `propose_widget` returns `approved` or `rejected`, not `NOT_ALLOWED` (REQ-043).
- Given two parallel proposals in one turn, when both are decided, then each interrupt gets its own decision and the resumes never run at the same time.
- Given the P2 job claimed while the P1 resume holds the thread lock, when P1 finishes within the wait bound, then P2 resumes and its `attempts` stays 1 (contention costs no attempt).
- Given a proposing user who lost the Management role, has no roles or has no `app.user_account` row, when the job runs, then it completes with no model call.
- Given an interrupt dropped by a later message, when the job runs, then it completes without a model call.
- Given the cost cap is reached, when the job runs, then no model call happens and the job is requeued with backoff until attempts are used up (REQ-060).
- Given a model error, when the job runs, then it retries with backoff and never writes a second widget or decision audit row.
- Given a stopped worker, when the lease expires, then another claim runs the job.
- Given `GET /api/approvals`, when it runs, then no job is enqueued and no model call starts (REQ-068).
- Given a proposing user whose `app.user_account` row lacks Management, when the job runs, then it reads no proposal and makes no model call; no context holds a role the row does not hold.
- Given a resumed turn longer than `AI_ANSWER_TIMEOUT_SECONDS`, when the job runs, then the turn is cancelled and the job retries.
- Given a resumed turn, when it ends, then its model and tool calls have audit rows (REQ-055).
- Given resume jobs on every general slot, when an incremental sync job is queued, then the high-only slot runs it at once (REQ-012).

## Dependencies
- AIAD-176

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the resume moves out of PR #203 into a job. Failure cases from the five code reviews on PR #203.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: consumer option (i). The worker claims agent.resume from app.job and does the resume through an aiad_app engine (RLS); the worker service gets AIAD_APP_DB_PASSWORD. deploy/compose.yaml and deploy/.env.example are always-check paths; the implementation PR names them as FYI.
