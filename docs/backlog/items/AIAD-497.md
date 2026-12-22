---
key: AIAD-497
type: task
title: "Asana in the Admin API: connect with a token, workspace, project list
  and saved selection"
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/432
---
## Goal
An Admin connects Asana through the Admin API with a personal access token, reads the workspaces and the projects of the account, and saves the selection. The overview lists Asana.

Brief: [docs/tasks/AIAD-497.md](../../tasks/AIAD-497.md) · Requirements: REQ-098, REQ-002, REQ-089, REQ-090, REQ-091, REQ-095 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-497-asana-admin-api` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/admin/sync_overview.py`, `backend/src/aiad/admin/access_messages.py`, `docs/api/openapi.yaml`, `backend/tests/admin/` (new `test_asana_admin.py`, `test_connector_connect.py`, `test_connector_config.py`, `test_sync_overview.py`).

## Acceptance checks
- Given a valid token (fake Asana), when an Admin calls `connect`, then the test runs, AIAD stores the access encrypted and writes the audit row `connector.access_saved`; a failed test stores nothing (REQ-089, REQ-090, REQ-002).
- Given a `connect` body with `baseUrl` or `account`, then the answer is 422 with a field message (REQ-089).
- Given a stored access, then `workspaces` returns the ID and the name of each workspace, and `projects` returns only the projects of that workspace that are not archived (REQ-098, REQ-091).
- Given a `workspace` value that is not a string of digits, then the answer is 422 and no request leaves the process.
- Given `PUT /api/admin/connectors/asana`, then it saves `workspaceGid` and `projects` and writes the audit row `connector.selection_changed`; another key, an empty project list or an ID of the wrong form gives 422 (REQ-091).
- Given a change that removes a selected project, then it needs the confirmation of AIAD-383, as for Jira (REQ-091, REQ-095).
- Given a user without the Admin role, then each route returns 403; a route never uses the access of another tenant (REQ-002).
- Given the overview, then it lists `asana` with its status and its counts for projects and tasks (REQ-098).
- `docs/api/openapi.yaml` has the new routes and the Asana keys.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_asana_admin.py tests/admin/test_connector_connect.py tests/admin/test_connector_config.py tests/admin/test_sync_overview.py`

## Dependencies
- AIAD-495
- AIAD-496

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-495, 496, 497 and 498 (one commit for each task, PR 432), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): Review of PR 432 (findings 4 and 8): a PUT that changes the stored workspace must also send the projects (422 without them). The two Admin lists stop at 2,000 rows; the API description says so. A truncated flag is not built.
