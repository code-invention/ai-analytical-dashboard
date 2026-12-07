# AIAD-349: Validate the TeamOS connector config: reject a value that is not a Notion ID, and make the connection test reject a page ID in place of a database ID

**Story:** AIAD-17 · **Requirement IDs:** REQ-005, REQ-010, REQ-091 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 313). Tech Lead 2026-12-07 via main session: pulled into sprint 2, before REQ-091 (the TeamOS database list AIAD-371 and the access test AIAD-368 build on it).
**Risk:** risk:medium — It changes the contract of the Admin connector API (a new 422) and adds one read call to the TeamOS connection test. A changed config queues a reconcile that deletes data, so a wrong ID that passes today can remove TeamOS records. No auth, no migration. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-349-teamos-config-validation` off `development`

## Goal
An Admin cannot save a TeamOS database ID that is not a Notion ID, and the connection test tells the Admin when a configured ID is a page and not a database.

## Context
- Finding (main session, Dev, 2026-12-07, AIAD-327 step 4): `projectsDatabaseId` was set on 2026-12-04 to the ID of the "Projects" page, not to the inline "List" database that holds the projects. The test answered `ok: true`. Dev showed core.project = 38, core.client = 0 and no unlinked records. From the code, a page ID makes no TeamOS project at all (`connector.py:179`), so the 38 rows are most likely Jira projects; the AIAD-327 comment of 2026-12-07 has the check. Also, `PUT /api/admin/connectors/teamos` accepted the literal placeholder `<the 32 characters>` with 200.
- Why the wrong values pass today:
  - `backend/src/aiad/admin/connectors.py:281-282`: `projectsDatabaseId` and `clientsDatabaseId` in `ConfigBody` check only `max_length=64`. `parse_config` (line 331) checks only the type (`backend/src/aiad/sync/connector_config.py:37`, `StrictStr`).
  - `backend/src/aiad/connectors/teamos/connector.py:62-63`: `test_connection` calls only `GET /v1/users/me`, so it checks the token, not the config. The test endpoint calls it at `admin/connectors.py:204`.
  - A value that is not an ID fails only later: `TeamOsConnector.__init__` (`connector.py:52-53`) calls `normalize_page_id`, which raises `ValueError`, so every sync and reconcile run of the source fails.
  - A page ID is a valid ID, so it passes everywhere. The connector then finds no page whose `parent.database_id` equals it (`connector.py:179`), and every page becomes a `document` only.
- Reuse `normalize_page_id` and its pattern (`backend/src/aiad/admin/excluded_pages.py:38-43`: 32 hex characters, dashes allowed, case-insensitive).
- Notion API (version `2022-06-28`, `NOTION_VERSION` in `connector.py`): `GET /v1/databases/{id}` answers 200 for a database. For a page ID it answers an error (400 or 404 with a message that names a page). The `SourceClient` already allows `GET /v1/databases` (`_PARENT_PATHS`, `connector.py:33-37`).
- A changed config queues a reconcile at once (`admin/connectors.py:334` and `354-362`). The reconcile deletes the stored TeamOS records that the new listing does not return (`backend/src/aiad/sync/reconcile.py`, `_purge`). So the validation must run before the config is saved.
- Tests: `backend/tests/admin/test_connector_config.py`, `backend/tests/connectors/teamos/test_teamos.py`.

## Constraints
- `PUT /api/admin/connectors/teamos` (the API name of the source; `admin/connectors.py:60-61` maps it to `notion`) answers 422 (Problem Details, as the other config errors) when `projectsDatabaseId` or `clientsDatabaseId` is not a Notion ID (32 hex, with or without dashes). It stores the normalized form or the input form consistently with what the connector compares; write the choice in the PR.
- The connection test checks each configured database ID with `GET /v1/databases/{id}`. A page ID or an unknown ID gives `ok: false` with a message that names the field (for example "projectsDatabaseId is a page, not a database"), not the ID value. A test without a configured ID keeps today's behaviour.
- The test uses the source budget and the existing `SourceClient`; no new dependency.
- No change to the reconcile, the backfill or the mapping.
- Synthetic IDs only in tests. No real Notion ID, no token in the PR or the logs.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- A mass-delete guard for the reconcile: AIAD-351 and AIAD-352 (Tech Lead decision 2026-12-07).
- Validation of the other sources.
- Anything else; note it as a comment on the item.

## Done when
- [ ] Given `projectsDatabaseId` = `<the 32 characters>` (or any value that is not 32 hex with optional dashes), when an Admin sends PUT, then the API answers 422 and stores nothing and queues no reconcile (REQ-010).
- [ ] Given a valid ID with dashes or in upper case, when an Admin sends PUT, then the API accepts it (REQ-010).
- [ ] Given a configured ID that Notion answers as a page (fake client), when an Admin runs the test, then the answer is `ok: false` with the field name in the message (REQ-005).
- [ ] Given configured IDs that Notion answers as databases, when an Admin runs the test, then the answer is `ok: true` (REQ-005).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_config.py tests/connectors/teamos`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-349 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
