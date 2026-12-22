---
key: AIAD-495
type: task
title: "Asana connector: contract, field allow-list and access test"
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/432
---
## Goal
The Asana connector exists on the connector contract: it describes its two entities with the field allow-list, it tests an access, and it stores no field outside the allow-list. The Admin API does not offer Asana yet.

Brief: [docs/tasks/AIAD-495.md](../../tasks/AIAD-495.md) · Requirements: REQ-098, REQ-001, REQ-002, REQ-067, REQ-077, REQ-090 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-495-asana-connector-contract` · Approx. lines: 390

## Areas likely touched
- `backend/src/aiad/connectors/asana/` (new), `backend/src/aiad/sync/http.py`, `backend/src/aiad/sync/factories.py`, `backend/src/aiad/sync/connector_config.py`, `backend/src/aiad/admin/access_messages.py`, `backend/tests/connectors/asana/` (new), `backend/tests/connectors/test_check_access.py`, `backend/tests/compliance/test_never_store.py`.

## Acceptance checks
- Given `describe()`, then it lists the entities `project` and `task` with exactly the stored fields of §5.3 (REQ-098, REQ-001).
- Given an Asana payload with a task name, notes, comments, custom fields, an assignee name and email, and a membership in a project that is not selected, when the mapping runs, then the record holds only the allow-list fields and only the selected projects (REQ-077).
- Given any call of the connector, then it is a GET to `app.asana.com` with `opt_fields`; a write method raises before a request leaves the process (REQ-002, REQ-067).
- Given the access test, then a 401 gives `access_rejected`, a 403 `permission_missing`, a 429 `rate_limited`, a network error `unreachable`, and a pass gives the text "Asana accepted the access. AIAD can read projects and tasks." (REQ-090).
- Given the access test, then it calls `GET /workspaces` and no user endpoint, and no stored value and no log line holds a workspace name or another part of an answer (REQ-077, REQ-070).
- Given `parse_config("asana", …)`, then it accepts `workspaceGid` and `projects` as strings of digits and rejects each other form.
- Given the Admin API and the overview after this task, then they do not list `asana`.
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana tests/connectors/test_check_access.py tests/compliance/test_never_store.py`

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-495, 496, 497 and 498 (one commit for each task, PR 432), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): Review of PR 432 (finding 6): the pass text says "Asana accepted the token." and not "the access". The word is the credential word of the source, which the failure texts also use ("Copy the whole token again from Asana."). AIAD-503 sets the word for a connection by sign-in.
