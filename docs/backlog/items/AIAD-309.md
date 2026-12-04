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
The `agent.resume` job handler: after an approve or reject (AIAD-176), it resumes the paused agent turn for that proposal. Risk: risk:high. Estimate: M.

TL decisions so far (relayed by the main session, 2026-12-04):
- The queue worker resumes the graph, not the API.
- The `worker` is the consumer: it claims the job with `aiad_worker` and does all data work through `aiad_app` under RLS.
- `GET /api/approvals` changes no state.
- Briefs withdrawn by TL decision (a) on PR #206; no brief until the design above exists, so `promote` skips this item.

Detailed design by the solution-architect together with the ADR-003/006 amendments (PR #207, branch docs/adr-003-006-amendments). The brief follows that design. Open design points from the #206 reviews (a concurrent chat turn and a resume on the same thread, the retry state after a model error, the decision source, the handler contract) are in that scope. So is the worker start-up configuration: outside dev, `Settings` requires `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` (`backend/src/aiad/config.py:98-104`), and `deploy/compose.yaml` gives the `worker` service neither.

Requirements: REQ-043, REQ-055, REQ-060, REQ-067 · Sprint: 2

## Areas likely touched
- To be set by the brief.

## Acceptance checks
- To be written in the brief that follows the solution-architect design (PR #207).

## Dependencies
- AIAD-176

## Log
- 2026-12-04 (planner): created on Tech Lead decision 2026-12-04 (relayed by the main session): the resume moves out of PR #203 into a job. Failure cases from the five code reviews on PR #203.
- 2026-12-04 (planner): TL decision relayed by the main session, 2026-12-04: consumer option (i). The worker claims agent.resume from app.job and does the resume through an aiad_app engine (RLS); the worker service gets AIAD_APP_DB_PASSWORD. deploy/compose.yaml and deploy/.env.example are always-check paths; the implementation PR names them as FYI.
- 2026-12-04 (planner): Split after PR #206 review (2026-12-04): AIAD-309 keeps the handler, lock, timeout and tests (M, no runtime change); AIAD-312 takes the enqueue, worker registration, deploy wiring and end-to-end test (M).
- 2026-12-04 (planner): TL decision (a) on PR #206 (relayed by the main session, 2026-12-04): brief withdrawn; the solution-architect designs the resume with the ADR-003/006 amendments (PR #207), then the brief follows.
