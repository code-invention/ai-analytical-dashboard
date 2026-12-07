---
key: AIAD-349
type: task
title: "Validate the TeamOS connector config: reject a value that is not a
  Notion ID, and make the connection test reject a page ID in place of a
  database ID"
status: done
parent: AIAD-17
labels:
  - backend
  - risk:medium
  - sprint-2
estimate: S
rank: 313
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/267
---
## Goal
An Admin cannot save a TeamOS database ID that is not a Notion ID, and the connection test reports a configured ID that is a page, not a database. Found on Dev on 2026-12-07 (AIAD-327 step 4): `projectsDatabaseId` held the ID of the "Projects" page, the test said `ok: true`, and the backfill can write no TeamOS project from a page ID (`connector.py:179`); PUT also accepted the literal placeholder `<the 32 characters>` with 200. Risk: risk:medium (Admin API contract; a changed config queues a reconcile that deletes data). Estimate: S.

Brief: [docs/tasks/AIAD-349.md](../../tasks/AIAD-349.md).

Requirements: REQ-005, REQ-010 · Sprint: 2 (rank 313)

## Areas likely touched
- `backend/src/aiad/admin/connectors.py` (`ConfigBody`, `_new_config`, the test endpoint), `backend/src/aiad/connectors/teamos/connector.py` (`test_connection`), `backend/tests/admin/test_connector_config.py`, `backend/tests/connectors/teamos/test_teamos.py`

## Acceptance checks
- Given a database ID that is not 32 hex characters (dashes allowed), when an Admin sends PUT, then the API answers 422, stores nothing and queues no reconcile.
- Given a configured ID that Notion answers as a page, when an Admin runs the test, then the answer is `ok: false` and names the field.
- End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_config.py tests/connectors/teamos`

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created from the AIAD-327 TeamOS finding (main session, 2026-12-07, relayed by the Orchestrator). risk:medium, not low: a changed config queues a reconcile that deletes data. No sprint label; rank 4050.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: the risk stays risk:medium.
- 2026-12-07 (planner): Tech Lead 2026-12-07 via main session: pulled into sprint 2 (rank 313), before REQ-091.
- 2026-12-07 (planner): backlog -> ready
- 2026-12-07 (backend-engineer): ready -> in_progress
- 2026-12-07 (backend-engineer): in_progress -> in_review
- 2026-12-07 (orchestrator): in_review -> done
