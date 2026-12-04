---
key: AIAD-309
type: task
title: Build the approval resume job handler (lock, timeout, tests; no runtime change)
status: backlog
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
---
## Goal
A tested `agent.resume` job handler in `backend/src/aiad/agent/resume.py`: it verifies the user's roles from `app.user_account` before it reads the proposal, checks the cost cap, takes a per-thread lock (contention costs no attempt), and resumes the paused LangGraph turn by interrupt ID with the stored decision inside `turn_config` under the answer timeout. It follows the worker contract "raise to retry, return to complete". No runtime change: AIAD-312 registers and enqueues the job.

Brief: [docs/tasks/AIAD-309.md](../../tasks/AIAD-309.md) · Requirements: REQ-043, REQ-055, REQ-060, REQ-067 · Sprint: 2 · Branch: `feat/AIAD-309-resume-handler`

Consumer process (TL decision relayed by the main session, 2026-12-04): option (i), read as: the worker claims with its existing `aiad_worker` engine (all tenants) and does all data work through a new `aiad_app` engine under RLS. This task takes that engine as a parameter; AIAD-312 builds it.

## Areas likely touched
- `backend/src/aiad/agent/resume.py` (new), `backend/src/aiad/agent/thread_lock.py` (new, shared with `post_message` in AIAD-312)
- `backend/tests/agent/test_resume.py`, `backend/tests/agent/test_thread_lock.py` (new)

## Acceptance checks
- Given a decided proposal, when the handler runs, then it resumes the interrupt of this proposal and `propose_widget` returns `approved` or `rejected`, not `NOT_ALLOWED` (REQ-043).
- Given two parallel proposals in one turn, when both are handled, then each interrupt gets its own decision and the resumes never run at the same time.
- Given the P2 job while the P1 resume holds the thread lock, when P1 finishes within the wait bound, then P2 resumes and the handler does not raise (contention costs no attempt).
- Given a user whose `app.user_account` row is missing, has no roles or lacks Management, when the handler runs, then it reads no proposal and makes no model call; no context holds a role the row does not hold.
- Given a payload `userId` that differs from the proposal's user, when the handler runs, then it returns with no model call.
- Given an interrupt dropped by a later message, when the handler runs, then it returns with no model call.
- Given a first run that resumed the interrupt and then failed on the model call, when the handler runs again, then it continues with `ainvoke(None, config)` after a new cap check and the turn finishes; no second widget or decision row (REQ-043, REQ-067). It continues only if no `HumanMessage` follows the proposal's `ToolMessage`, no interrupt is pending and `state.next` is not empty.
- Given a retry of P1 while a later turn is paused at P3, when the handler runs, then it returns without `ainvoke`.
- Given the handler holds the thread lock, when another connection tries it once, then it gets `ThreadBusyError`.
- The decision comes from `app.widget_proposal.status`, never from the payload; the payload has no decision and no interrupt ID.
- Given the cost cap is reached, when the handler runs, then it raises before any model call (REQ-060).
- Given a resumed turn longer than `AI_ANSWER_TIMEOUT_SECONDS`, when the handler runs, then the turn is cancelled and the handler raises.
- Given a resumed turn, when it ends, then its model and tool calls have audit rows (REQ-055).
- Given any handler run, when it ends, then no widget, decision or decision audit row changed (REQ-067).

## Dependencies
- AIAD-176

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the resume moves out of PR #203 into a job. Failure cases from the five code reviews on PR #203.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: consumer option (i). The worker claims agent.resume from app.job and does the resume through an aiad_app engine (RLS); the worker service gets AIAD_APP_DB_PASSWORD. deploy/compose.yaml and deploy/.env.example are always-check paths; the implementation PR names them as FYI.
- 2026-12-04 (planner): Split after PR #206 review (2026-12-04): AIAD-309 keeps the handler, lock, timeout and tests (M, no runtime change); AIAD-312 takes the enqueue, worker registration, deploy wiring and end-to-end test (M).
