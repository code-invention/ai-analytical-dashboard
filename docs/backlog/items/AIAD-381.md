---
key: AIAD-381
type: task
title: "Add the Manage API: pause, resume and remove access, with audit"
status: done
parent: AIAD-360
labels:
  - backend
  - risk:high
  - sprint-3
estimate: M
rank: 2901
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/328
---
## Goal
An Admin pauses, resumes or removes the access of a source through the API. Removed access keeps every stored record (OQ-53 a), and no more runs follow.

Brief: [docs/tasks/AIAD-381.md](../../tasks/AIAD-381.md) · Requirements: REQ-095, REQ-002, REQ-009, REQ-077 · Risk: risk:high · Estimate: M · Sprint: 3 (rank 2901) · Branch: `feat/AIAD-381-manage-connector-api` · Approx. lines: 300 · Tokens: ≈1.3M

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`
- `backend/src/aiad/sync/connector_config.py`
- `backend/src/aiad/sync/scheduler.py`
- `docs/runbook.md`
- `docs/api/openapi.yaml`

## Acceptance checks
- Given a paused source, then the scheduler queues no job for it, and a job queued before the pause ends without a source request (REQ-095).
- Given "remove access", then the credential row is gone, every stored record stays, `paused` is set, and the next scheduler tick queues nothing (REQ-095, OQ-53 a).
- Given `PUT /{source}` with `paused`, then 422 (REQ-095).
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_manage.py tests/sync/test_scheduler.py`

## Dependencies
- AIAD-367
- AIAD-370
- AIAD-201

## Log
- 2026-12-07 (planner): created
- 2026-12-09: backlog -> in_progress
- 2026-12-09: Orchestrator decision 2026-12-09 (Tech Lead confirmation before the merge): migration 0046 adds the DELETE grant and admin_delete policy on app.connector_credential for aiad_app, because 0011 granted no DELETE and the check 'credential row is gone' cannot pass without it. The deprecated PUT /{source}/credentials is NOT removed in this PR (size split); a follow-up item removes it and moves the test set-up to a helper.
- 2026-12-09: in_progress -> in_review
- 2026-12-09: Fix round 1 (PR #328): a paused source now also blocks POST /sync and POST /reconcile/confirm (409), the reconcile of PUT /{source} (no job) and the TeamOS index.update job (ends without a source request, not retried, not failed). The deprecated PUT /{source}/credentials is removed by AIAD-434, not here; until AIAD-434 merges it can store a credential without clearing paused.
- 2026-12-09 (orchestrator): Tech Lead confirmed migration 0046 (GRANT DELETE on app.connector_credential to aiad_app, policy admin_delete for an Admin of the same tenant) on 2026-12-09. It replaces the brief's 'No migration' line.
- 2026-12-09 (orchestrator): PR #328 review finding 3 (low, not fixed): a TeamOS connect and a remove at the same time can leave the source paused after the connect. Safe direction; the Admin resumes it. Candidate fix: clear 'paused' with a separate UPDATE after save_credentials. Planner to file it.
- 2026-12-09 (orchestrator): in_review -> done
