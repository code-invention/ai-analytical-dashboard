# AIAD-291: Create and maintain AIAD registry clients and projects through the mapping-screen API

**Story:** AIAD-29 · **Requirement IDs:** REQ-017 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Adds a data migration (new SECURITY DEFINER functions with grants) and an Admin write path on `core` business tables that bypasses RLS inside the functions. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-157 (link suggestions, the Admin SECURITY DEFINER pattern and the `link.suggest` job)
**Origin:** Review finding 1 (High) on PR #158 (AIAD-157). The Tech Lead chose option (a) on 2026-12-02: define where registry records come from (`docs/architecture.md` 3.1 "AIAD registry") and build it in this task.
**Branch:** `feat/AIAD-291-aiad-registry-records` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
A tenant Admin creates, renames and deletes AIAD registry clients and projects (`core.client` / `core.project` rows with `source = 'aiad'`) through the mapping-screen API. The Admin can create a record by name, or from one unlinked source record; the second way also stores a confirmed `core.source_ref` link in the same transaction. The `link.suggest` job (AIAD-157) then suggests links for the other unlinked records against these registry records.

## Context
- Decision (read first): `docs/architecture.md` 3.1 paragraph "AIAD registry" and the 3.2 bullet "AIAD registry records". PRD 4.3: "No master system ... Each client and project gets an AIAD record ... an Admin confirms them on a mapping screen." So AIAD never seeds registry records automatically from one source.
- Requirement text and acceptance criteria: `docs/requirements.md` (`### REQ-017`). The MOCO criterion says that the client of a MOCO time-entry project comes from the AIAD registry link. So an AIAD project can name an AIAD client (`core.project.client_id`).
- Files to change or add:
  - `backend/migrations/versions/<NNNN>_aiad_registry_admin.py` (new). **Decide `<NNNN>` at build time:** use the next free revision after the newest revision on `origin/development` (AIAD-157 renumbers its own migration before it merges; check `git ls-tree origin/development backend/migrations/versions/`). `down_revision` is that newest revision.
  - `backend/src/aiad/admin/registry.py` (new router), registered in `backend/src/aiad/main.py` next to the `links` router.
  - `backend/tests/admin/test_registry.py` (new).
  - `docs/api/openapi.yaml` (new paths, tag `admin-mapping`) and the "Admin: mapping" row in `docs/architecture.md` §4.
- Patterns to copy (on `development` after AIAD-157 merges):
  - SECURITY DEFINER functions: `backend/migrations/versions/*_link_suggestion_admin.py` (`_HEAD`, `_TENANT`, `_REQUIRE_ADMIN`; `SET search_path = pg_catalog, pg_temp`; `REVOKE ALL ... FROM PUBLIC`; `GRANT EXECUTE ... TO aiad_app`; integer result codes mapped to problem details).
  - Router: `backend/src/aiad/admin/links.py` (`AdminContext`, `TenantSession`, `problem(...)` from `aiad.auth.session`).
  - Tests: `backend/tests/admin/test_links.py` and `backend/tests/admin/conftest.py`.
  - Queue: `aiad.sync.queue.enqueue` and `aiad.model.link_suggestions.KIND` (`link.suggest`), with `dedupe_key=f"{KIND}:{tenant_id}"` as in `backend/src/aiad/sync/hooks.py`.
- Tables (`backend/src/aiad/model/core.py`): `core.client` and `core.project` (`source`, `source_id`, `name`, unique on `(tenant_id, source, source_id)`; `project.client_id` FK to `core.client`), `core.company` (HubSpot clients), `core.source_ref` and `core.link_suggestion` (`entity_type` `client` or `project`, `entity_id`, `source`, `source_id`). Source names in the data: `jira`, `notion` (TeamOS), `hubspot`, `moco`.
- Interfaces to add (suggested names; keep them if nothing on `development` contradicts them):
  - `GET /api/admin/registry/{entityType}` (`clients` or `projects`): the registry records with their confirmed links (`source`, `sourceId`, `name`); a project also returns its `clientId`.
  - `GET /api/admin/registry/{entityType}/unlinked-records`: source records of that type with no `core.source_ref` row (clients: `core.client` of non-AIAD sources and `core.company`; projects: `core.project` of non-AIAD sources, including the MOCO time-entry projects from AIAD-266).
  - `POST /api/admin/registry/{entityType}`: body `{"name": "..."}` (create by name) or `{"source": "...", "sourceId": "..."}` (create from a source record); projects also accept an optional `clientId` of an AIAD registry client. Returns 201 with the new record.
  - `PATCH /api/admin/registry/{entityType}/{id}`: body `{"name": "..."}`; for a project also `clientId` (or `null`).
  - `DELETE /api/admin/registry/{entityType}/{id}`: 204.
  - Database functions, for example `core.admin_list_registry(text)`, `core.admin_list_unlinked_records(text)`, `core.admin_create_registry_record(text, text, text, text, uuid)`, `core.admin_update_registry_record(text, uuid, text, uuid)`, `core.admin_delete_registry_record(text, uuid)`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill and the `api-endpoint-checklist` skill.

## Constraints
- Every Admin read and write goes through a SECURITY DEFINER function that takes the tenant from `app.tenant_id` and requires the `admin` role (same `_REQUIRE_ADMIN` block). Do not add an Admin policy or a direct grant for `aiad_app` on `core.client`, `core.project`, `core.source_ref` or `core.link_suggestion` (REQ-053, architecture 3.2).
- Update and delete functions change only rows with `source = 'aiad'` of the current tenant. A call for a source record (for example a Jira client) returns "not found" (404).
- New rows: `source = 'aiad'`, `source_id` generated by AIAD (for example the new row id as text). Name: trimmed, 1 to 200 characters, else 422. A second registry record of the same type with the same name (case ignored) in the tenant gives 409.
- Create from a source record: the source record must exist in the tenant, must not be an AIAD record, and must have no `core.source_ref` row of that entity type; else 404 (missing) or 409 (already linked). The registry row and the `core.source_ref` row are written in one transaction. Delete pending `core.link_suggestion` rows for that source record in the same transaction, because the record is now linked.
- `clientId` on a project must be an AIAD registry client of the same tenant, else 422.
- Delete: in one transaction, delete the record's `core.source_ref` and `core.link_suggestion` rows (by `entity_type` and `entity_id`); for a client, set `client_id = NULL` on AIAD projects that name it; then delete the row.
- After a create, enqueue one `link.suggest` job for the tenant (dedupe key as above), so suggestions for the new record appear without a new sync.
- Names go to the model only inside data blocks (REQ-069); this task calls no model.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows (for example: functions + create/list first, rename/delete second).
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The mapping screen UI, including the "create AIAD record" actions: AIAD-191 (frontend) builds it on top of these endpoints.
- Automatic seeding of registry records from any source, and any background job that creates them (decision: no master system).
- Merging two registry records, and changing the link-suggestion scoring (AIAD-157).
- Removing a single confirmed link (unlink) without deleting the registry record; note it as a comment on the item if the UI needs it.
- People mapping (REQ-018).

## Done when
- [ ] Given an Admin, when they create an AIAD client by name, then a `core.client` row with `source = 'aiad'` exists and the list endpoint returns it (REQ-017).
- [ ] Given an unlinked Jira project, when the Admin creates an AIAD project from it, then the registry project has the Jira project's name and a confirmed `core.source_ref` link to it, both written in one transaction (REQ-017).
- [ ] Given a MOCO time-entry project and an AIAD client, when the Admin creates an AIAD project from the MOCO project with that `clientId`, then the registry project links the MOCO project and names the AIAD client (REQ-017).
- [ ] Given a source record that is already linked, when the Admin creates a registry record from it, then the API returns 409 and writes nothing.
- [ ] Given a registry record, when the Admin renames it, then the new name shows in the list and in `GET /api/admin/link-suggestions`.
- [ ] Given a registry record with links and pending suggestions, when the Admin deletes it, then its `core.source_ref` and `core.link_suggestion` rows are gone and the linked source records show as unlinked again.
- [ ] Given a Jira client id, when the Admin calls rename or delete with it, then the API returns 404 and the Jira row does not change.
- [ ] Given a user without the `admin` role (Management only), when they call any registry endpoint, then the API returns 403; given an Admin of tenant A, when they call with an id of tenant B, then the API returns 404 (REQ-053, REQ-066).
- [ ] Given a new registry record and an unlinked source record with a similar name, when the `link.suggest` job runs after the create, then a pending suggestion for the pair exists.
- [ ] Tests: integration tests against PostgreSQL with RLS, every test marked `@pytest.mark.req("REQ-017")`, so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run alembic upgrade head && uv run pytest -q tests/admin/test_registry.py tests/admin/test_links.py`
- [ ] `docs/api/openapi.yaml` and the §4 "Admin: mapping" row list the new endpoints.
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merges (risk:high).
- [ ] Item AIAD-291 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
