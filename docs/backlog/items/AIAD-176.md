---
key: AIAD-176
type: task
title: Add the approvals API that applies an AI widget only after a matching
  user approval
status: done
parent: AIAD-55
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2260
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/203
---
## Goal
`GET /api/approvals`, `POST /api/approvals/{id}/approve|reject`; approve records `app.widget_proposal` (spec hash, status, approver), and the API (role `aiad_app`, not `aiad_ai`) writes the widget only if the approval matches the same user and spec hash; reject changes nothing; both write an audit event. Resuming the paused graph moved to AIAD-309 (planning PR #206).

Brief: [docs/tasks/AIAD-176.md](../../tasks/AIAD-176.md) · Requirements: REQ-043, REQ-055, REQ-067 · Sprint: 2 · Branch: `feat/AIAD-176-approvals-apply-widget`

## Areas likely touched
- `backend/src/aiad/api/approvals.py`, `backend/src/aiad/dashboards/apply.py`
- `backend/migrations/versions/0022_widget_proposal.py`
- `backend/tests/api/test_approvals.py`

## Acceptance checks
- Given an approval by user A, when user B calls approve, then AIAD returns 403 and writes nothing (REQ-043).
- Given a spec changed after the preview, when approved, then the hash mismatch rejects it.
- Given approve or reject, when it happens, then an audit row exists (REQ-055).

## Dependencies
- AIAD-175
- AIAD-178
- AIAD-160

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03: ready -> in_progress
- 2026-12-04: in_progress -> in_review
- 2026-12-04 (backend-engineer): TL decision (a) split, relayed by the main session, 2026-12-04: graph resume, background task, GET retry and cost-cap check removed from AIAD-176; moved to AIAD-309 (resume through the job queue, planning PR #206). Orchestrator accepted the PR size (+886/-9, ~490 non-test lines) as one task.
- 2026-12-04 (orchestrator): in_review -> done
