---
key: AIAD-403
type: task
title: Store a separate error class for a 401 or 403 from a source in the sync
  run row and show it as access_rejected
status: done
parent: AIAD-365
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 316.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/291
---
## Goal
When a sync run fails because the source answers 401 or 403, the run row stores the class `SourceAccessRejected`, and the Data sources overview shows the `access_rejected` message for it. Other HTTP errors show the general `sync_failed` message. Follow-up of the AIAD-201 review (PR #283): today the run row stores only `HTTPStatusError`, so a 401 or 403 cannot be told apart from other HTTP errors, and it shows the general `sync_failed` message. The task adds the `SourceAccessRejected` class and maps it to `access_rejected`.

Brief: [docs/tasks/AIAD-403.md](../../tasks/AIAD-403.md) · Requirements: REQ-088, REQ-090, REQ-058, REQ-077 · Risk: risk:medium · Estimate: S · Sprint: 2 (rank 316.5, after AIAD-201) · Branch: `fix/AIAD-403-sync-run-access-rejected` · Approx. lines: 120 · Tokens: ≈0.5M

## Areas likely touched
- `backend/src/aiad/sync/runs.py` (`record_run`)
- `backend/src/aiad/admin/access_messages.py` (`RUN_FAILURE_CLASSES`, from AIAD-201)
- `backend/tests/sync/`, `backend/tests/admin/test_sync_overview.py`

## Acceptance checks
- Given a sync job whose source answers 401 or 403, when the run fails, then the run row stores `SourceAccessRejected` and the overview shows `failureClass: access_rejected` (REQ-088, REQ-090).
- Given a source that answers 404 or 500, then the run row stores `HTTPStatusError` and the overview shows `sync_failed` (REQ-058).
- Given any failed run, then the run row and the log hold no status text, URL or secret (REQ-077).
- End-to-end check: `cd backend && uv run pytest -q tests/sync tests/admin/test_sync_overview.py`

## Dependencies
- AIAD-201

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-08: ready -> in_progress
- 2026-12-08: in_progress -> in_review
- 2026-12-08 (orchestrator): in_review -> done
