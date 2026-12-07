---
key: AIAD-394
type: task
title: "Fix the PR #261 review findings: thread lock release, engine disposal
  and the tenant scope of a test"
status: ready
parent: AIAD-55
labels:
  - backend
  - risk:medium
estimate: M
rank: 4070
---
## Goal
The thread lock of a chat turn is always released, never released while the turn still runs, the worker disposes its engines on a failed start, and the approval resume test cleans up only its own tenant.

Brief: [docs/tasks/AIAD-394.md](../../tasks/AIAD-394.md) · Requirements: REQ-040, REQ-055 · Risk: risk:medium · Estimate: M · Sprint: not planned (rank 4070) · Branch: `fix/AIAD-394-pr-261-review-findings` · Approx. lines: 200 · Tokens: ≈0.8M

## Areas likely touched
- `backend/src/aiad/api/chat.py:246`
- `backend/src/aiad/api/chat.py:278`
- `backend/src/aiad/worker.py:84`
- `docs/architecture.md:79`
- `backend/tests/api/test_approval_resume.py:105`
- `docs/architecture.md`

## Acceptance checks
- Given a failing session commit before the response starts, then the lock is free afterwards (REQ-040).
- Given a disconnect during backpressure, then the lock is released only after the turn ends (REQ-040).
- Given a start-up failure before the `try`, then both engines are disposed.
- End-to-end check: `cd backend && uv run pytest -q tests/api/test_chat.py tests/api/test_approval_resume.py tests/test_worker.py`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): backlog -> ready
