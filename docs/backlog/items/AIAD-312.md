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
The approve and reject decision transaction enqueues one `agent.resume` job (lane `low`, dedupe per proposal), and the `worker` runs the AIAD-309 handler for it through a new `aiad_app` engine under RLS (option (i), TL decision relayed by the main session, 2026-12-04). The `worker` service gets `AIAD_APP_DB_PASSWORD` and the `AI_*` agent settings. `post_message` in `api/chat.py` takes the same per-thread lock (single try; Problem 409 when busy), so a chat turn and a resume never overlap on one thread. `docs/architecture.md` §3.3 and §12 follow. The ADR-003 amendment (line 15: `aiad_app` = API, `aiad_worker` = sync and jobs) is a separate PR in `project/decisions/`, a Tech Lead merge path, and must merge before this PR.

Brief: [docs/tasks/AIAD-312.md](../../tasks/AIAD-312.md) · Requirements: REQ-012, REQ-035, REQ-043, REQ-055, REQ-067, REQ-068 · Sprint: 2 · Branch: `feat/AIAD-312-resume-wiring`

## Areas likely touched
- `backend/src/aiad/dashboards/apply.py` (enqueue), `backend/src/aiad/api/approvals.py`
- `backend/src/aiad/worker.py` (registration, `aiad_app` engine)
- `backend/src/aiad/api/chat.py` (`post_message` takes the per-thread lock), `backend/tests/api/test_chat.py`
- `backend/tests/api/test_approvals.py`, `backend/tests/agent/test_resume_wiring.py`
- `deploy/compose.yaml`, `deploy/.env.example` (always-check paths)
- `docs/architecture.md` (§3.3 `aiad_app` row, §12 `AI_*` rows)

## Acceptance checks
- The ADR-003 amendment PR is merged by the Tech Lead before this PR merges.
- Given an approve or a reject, when the decision commits, then exactly one `agent.resume` job exists in lane `low`; given a rollback, then no job exists (REQ-043).
- Given a queued job, when the worker runs it, then the handler resumes the interrupt and the job ends `done` (REQ-043).
- Given the cost cap is reached, when the worker runs the job, then it is requeued with backoff until attempts are used up.
- Given a model error after the resume, when the worker runs the job, then a retry continues the turn and the job ends `done`; after `max_attempts` failures it ends `failed`; no retry writes a second widget or decision audit row.
- Given a chat message sent during a resume on the same thread, when `post_message` runs, then it returns 409 and writes nothing; after the resume a resend succeeds; no message is lost and no two graph runs overlap on the thread.
- Given a streamed chat turn that ends normally, with an error or with a disconnect, when it ends, then the thread lock is free.
- Given a stopped worker, when the lease expires, then another claim runs the job.
- Given resume jobs on every general slot, when an incremental sync job is queued, then the high-only slot runs it at once (REQ-012).
- Given `GET /api/approvals`, when it runs, then no job is enqueued and no model call starts (REQ-068).
- `deploy/compose.yaml` gives `worker` `AIAD_APP_DB_PASSWORD` and the `AI_*` settings; `docs/architecture.md` §3.3 (`aiad_app` row, "Used by": `worker`) and §12 (`AI_*` rows: `worker`) match.

## Dependencies
- AIAD-309
- AIAD-176

## Log
- 2026-12-04 (planner): created
- 2026-12-04 (planner): Split from AIAD-309 after PR #206 review. Needs the ADR-003 amendment (worker also connects as aiad_app) merged by the Tech Lead first.
