---
key: AIAD-312
type: task
title: "Wire the approval resume job: enqueue, worker registration and deploy"
status: backlog
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
---
## Goal
The wiring for the `agent.resume` job: the approve and reject decision transaction enqueues the job, the `worker` registers and runs the AIAD-309 handler, and the deploy configuration gives the `worker` what it needs. Risk: risk:high. Estimate: M.

TL decisions so far (relayed by the main session, 2026-12-04):
- The queue worker resumes the graph, not the API.
- The `worker` is the consumer: it claims the job with `aiad_worker` and does all data work through `aiad_app` under RLS.
- `GET /api/approvals` changes no state.
- Briefs withdrawn by TL decision (a) on PR #206; no brief until the design above exists, so `promote` skips this item.

Detailed design by the solution-architect together with the ADR-003/006 amendments (PR #207, branch docs/adr-003-006-amendments). The brief follows that design. Open design points from the #206 reviews (a concurrent chat turn and a resume on the same thread, the retry state after a model error, the decision source, the handler contract) are in that scope. So is the worker start-up configuration: outside dev, `Settings` requires `AIAD_APP_DB_PASSWORD` and `SESSION_SECRET` (`backend/src/aiad/config.py:98-104`), and `deploy/compose.yaml` gives the `worker` service neither.

Requirements: REQ-012, REQ-035, REQ-043, REQ-055, REQ-067, REQ-068 · Sprint: 2

## Areas likely touched
- To be set by the brief.

## Acceptance checks
- To be written in the brief that follows the solution-architect design (PR #207).

## Dependencies
- AIAD-309
- AIAD-176

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (planner): Split from AIAD-309 after PR #206 review. Needs the ADR-003 amendment (worker also connects as aiad_app) merged by the Tech Lead first.
- 2026-12-04 (planner): TL decision (a) on PR #206 (relayed by the main session, 2026-12-04): brief withdrawn; the solution-architect designs the resume with the ADR-003/006 amendments (PR #207), then the brief follows.
