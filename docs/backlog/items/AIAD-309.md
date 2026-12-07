---
key: AIAD-309
type: task
title: Build the approval resume job handler
status: done
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
---
## Goal
The `agent.resume` job handler: after an approve or reject (AIAD-176), it resumes the paused agent turn for that proposal. Risk: risk:high. Estimate: M.

TL decisions so far (relayed by the main session, 2026-12-04):
- The queue worker resumes the graph, not the API.
- The `worker` is the consumer: it claims the job with `aiad_worker` and does all data work through `aiad_app` under RLS.
- `GET /api/approvals` changes no state.
- Briefs withdrawn by TL decision (a) on PR #206. The design is now merged: ADR-003 and ADR-006, Amendment 2026-12-04 (PR #207, 2026-12-04).

Brief: [docs/tasks/AIAD-309.md](../../tasks/AIAD-309.md). It follows the merged design. The design covers the open points of the #206 reviews: the thread lock (a chat turn and a resume on one thread), the safe retry state after a model error, the decision source (`app.widget_proposal.status`) and the handler contract (`KIND`, `resume_payload`, `dedupe_key`, `make_resume_handler`). The worker start-up configuration is in AIAD-312; the `SESSION_SECRET` part already shipped with AIAD-333 (PR #219).

Requirements: REQ-039, REQ-042, REQ-043, REQ-060, REQ-066, REQ-067, REQ-072, REQ-077 · Sprint: 2

TL decision 2026-12-05, option (a) (relayed by the Orchestrator, 2026-12-07): one widget proposal per agent turn (ADR-006, Amendment 2026-12-07, PR #248). `propose_widget` refuses a second proposal in the same turn. The engineer continues from the WIP commit 1a1d583 and cuts the diff. The `process()`-based timeout test and the audit test of both attempts move to AIAD-341.

## Areas likely touched
- `backend/src/aiad/agent/resume.py` (new); the thread lock and the `before_model` hook moved to AIAD-334
- `backend/src/aiad/worker.py` (`build_registry(..., app_engine=None)`; `main()` does not change)
- `backend/src/aiad/agent/tools/propose_widget.py` (refuse a second proposal in the same turn)
- `backend/tests/agent/test_resume.py`, `backend/tests/sync/test_build_registry.py`, `backend/tests/agent/tools/test_propose_widget.py`

## Acceptance checks
- Given a decided proposal and a thread paused on its interrupt, when the handler runs, then it resumes that interrupt by its ID with the decision from `app.widget_proposal.status` (REQ-043).
- Given two `propose_widget` calls in one turn, when the turn runs, then only the first call pauses; every other call gets the one-proposal-per-turn refusal, with no interrupt and no proposal row. This holds also in a resumed turn (REQ-042, REQ-043).
- Given a stale proposal (the thread went on, or the `guard` node of a later turn removed its call), when the handler runs, then it ends with no model call (REQ-043).
- Given a model error after the resume, when the job runs again, then the handler continues from the checkpoint only in the safe retry state of ADR-006; in every other case it returns with no model call (REQ-043).
- Given the thread lock held longer than the bound, when the handler runs, then it raises `ThreadBusyError` (one attempt); a shorter hold costs no attempt.
- Given a tenant at its cost cap, when the handler runs, then no model call happens and the job ends `done` with `agent_resume_capped` (REQ-060).
- Given a model slower than the answer timeout, when the handler runs, then it raises `ResumeTimeoutError` (REQ-072). The run through `process()` to `max_attempts` and the audit rows of both attempts: AIAD-341.
- Given a payload user without the Management role, another user or another tenant, when the handler runs, then no model call happens and nothing is written. The handler never writes a widget, a decision or a decision audit row (REQ-066, REQ-067).
- Given a live lookup result in the paused run, when the turn resumes, then the model sees the removed-result placeholder; no lookup result is persisted (REQ-039, REQ-077).
- Given `build_registry` with an `aiad_app` engine, then only the `agent.resume` handler receives it (ADR-003, Amendment 2026-12-04).
- End-to-end check: `cd backend && uv run pytest -q tests/agent/test_resume.py tests/agent/tools/test_propose_widget.py tests/agent/test_graph.py tests/sync/test_build_registry.py tests/api/test_approvals.py tests/api/test_chat_wiring.py tests/isolation tests/db/test_roles.py`

## Decisions (Tech Lead decision 2026-12-04, relayed by the Orchestrator)
- Lock wait bound: `AI_ANSWER_TIMEOUT_SECONDS + 15` s (45 s by default), computed in code, with no new setting. Note: the chat path uses the hard-coded 30 s today, not `AI_ANSWER_TIMEOUT_SECONDS` (`post_message` calls `run_events` without `timeout_seconds`), and it holds the lock after the deadline through `_with_proposals` and the SSE drain. AIAD-312 passes `settings.ai_answer_timeout_seconds` to `run_events`, so the bound matches the real hold time; the 15 s margin covers the tail.
- User without the Management role: the job ends `done` with `agent_resume_skipped`, with no retry.

## Dependencies
- AIAD-334
- AIAD-176

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the resume moves out of PR #203 into a job. Failure cases from the five code reviews on PR #203.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: consumer option (i). The worker claims agent.resume from app.job and does the resume through an aiad_app engine (RLS); the worker service gets AIAD_APP_DB_PASSWORD. deploy/compose.yaml and deploy/.env.example are always-check paths; the implementation PR names them as FYI.
- 2026-12-04 (planner): Split after PR #206 review (2026-12-04): AIAD-309 keeps the handler, lock, timeout and tests (M, no runtime change); AIAD-312 takes the enqueue, worker registration, deploy wiring and end-to-end test (M).
- 2026-12-04 (planner): TL decision (a) on PR #206 (relayed by the main session, 2026-12-04): brief withdrawn; the solution-architect designs the resume with the ADR-003/006 amendments (PR #207), then the brief follows.
- 2026-12-04 (planner): Brief written: docs/tasks/AIAD-309.md, from ADR-003 and ADR-006, Amendment 2026-12-04 (PR #207). Areas, acceptance checks and open questions Q1 (lock wait bound) and Q2 (user without the Management role) set. The registry test stays in this task (ADR-003 amendment, technical control): build_registry gets an optional app_engine, and main() does not pass it, so there is no runtime change.
- 2026-12-04 (planner): Review of PR #226 (ddf7eeb): Q1 records that the chat path uses the hard-coded 30 s today (AIAD-312 fixes it); the brief states that the resumed model sees live lookup results of the paused run as the removed-result placeholder (REQ-039, REQ-077).
- 2026-12-04 (planner): Second review of PR #226 (e2c5f88): split, because the task was size L. The thread lock and the before_model hook move to AIAD-334, a new predecessor task; AIAD-309 keeps the handler, the registry entry and the handler tests. The two-turns fallback for parallel proposals is dropped (the guard node makes the first proposal stale); if LangGraph cannot hold two interrupts from one AI message, the engineer escalates.
- 2026-12-04 (planner): Tech Lead decisions 2026-12-04 (relayed by the Orchestrator) recorded: lock wait = AI_ANSWER_TIMEOUT_SECONDS + 15 s, computed in code, no new setting; a user without the Management role ends the job done, with no retry.
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (backend-engineer): ready -> in_progress
- 2026-12-07 (planner): TL decision 2026-12-05, option (a) (relayed by the Orchestrator, 2026-12-07): one widget proposal per turn (ADR-006, Amendment 2026-12-07, PR #248). Brief updated: the two-interrupts check is replaced by the propose_widget refusal (tool and tests); the process()-based timeout test and the audit test of both attempts move to the follow-up AIAD-341; the engineer continues from 1a1d583, drops the parallel-proposal test and keeps the diff under 400 changed lines. REQ-055 moves to AIAD-341; REQ-042 added.
- 2026-12-07: PR 1 of 2 (Tech Lead option c, 2026-12-07): the propose_widget refusal, one widget proposal per turn (ADR-006 Amendment 2026-12-07). PR 2 carries the resume handler.
- 2026-12-07: in_progress -> in_review
- 2026-12-07 (orchestrator): PR 1 of 2 (#254, refusal of a second widget proposal in one turn) closes with APPROVE on d560704; the item stays in_review until PR 2 (#255) merges.
- 2026-12-07: in_review -> done
