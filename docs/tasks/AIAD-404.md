# AIAD-404: Add an API that links an unlinked source record to an existing AIAD client or project

**Story:** AIAD-29 · **Requirement IDs:** REQ-017 · **Labels:** backend · **Estimate:** M · **Sprint:** none yet (rank 2905.7; the Tech Lead assigns the sprint)
**Risk:** risk:high — adds an Alembic migration with a new SECURITY DEFINER function that writes `core.source_ref` (data migration). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-157 and AIAD-291 are done)
**Branch:** `feat/AIAD-404-registry-link-record` off `development` · **Approx. changed lines:** 260 · **Tokens:** ≈1.3M
**Planned:** 2026-12-08 (planner), from the open point of the AIAD-191 split (`docs/tasks/AIAD-402.md`, "Open points").

## Goal
An Admin links one unlinked source record to an AIAD registry client or project that exists already, through one API call. The link is a confirmed link, the same as a confirmed suggestion.

## Context
- Why: REQ-017 says that the Admin links several records of one source to one AIAD client (many-to-many). Today a link comes only from a confirmed AI suggestion (`POST /api/admin/link-suggestions/{id}/confirm`, AIAD-157) or from "create a registry record from a source record" (AIAD-291). A rejected suggestion never comes back. So when the AI suggests nothing or the wrong record, the Admin cannot link the record to the right client.
- Existing code to follow:
  - `backend/src/aiad/admin/registry.py` (router prefix `/api/admin/registry`, `EntityType = Literal["clients", "projects"]`, `_problem_for` codes -1 to -4, `enqueue(... LINK_SUGGEST ...)`).
  - Migration `backend/migrations/versions/0030_aiad_registry_admin.py`: the helpers `_HEAD` (plpgsql SECURITY DEFINER with a fixed `search_path`), `_TENANT`, `_REQUIRE_ADMIN`, `_IS_REGISTRY`, and the functions `core.admin_create_registry_record` (how it finds the source record and its "already linked" check), `core.admin_list_unlinked_records` (which records count as unlinked source records: `core.client` and `core.company` for clients, `core.project` for projects, source not `aiad`), and the grants. `aiad_app` has no grant on the core tables, so the route calls the function.
  - `core.admin_decide_link_suggestion` (migration `0027` or later; search `backend/migrations/versions/`) writes a confirmed link as one row in `core.source_ref`.
  - Tables: `core.source_ref (tenant_id, source, source_id, entity_type, entity_id)`, `core.link_suggestion (..., status IN ('pending', 'accepted', 'rejected'))` (migration `0004`).
- New pieces:
  1. A new Alembic revision (the next free revision on `development` at build time; one head only, check `alembic heads`) with `core.admin_link_registry_record(p_type text, p_id uuid, p_source text, p_source_id text) RETURNS integer`. It returns 0 on success, -1 when `p_id` is not a registry record of this type in the tenant, -2 when the source record is linked already, -6 when the source record does not exist in the tenant (or has source `aiad`). Do not reuse -3 to -5: `_problem_for` already maps them. On success it inserts the `core.source_ref` row; it sets a pending suggestion for the same source record and the same registry record to `accepted`, and the other pending suggestions of that source record and type to `rejected`. Take `pg_advisory_xact_lock` on the tenant, type, source and source ID before the "already linked" check: the unique key of `core.source_ref` includes `entity_id`, so without the lock two Admins can link one source record to two registry records at the same time. Grant EXECUTE to `aiad_app` only. The downgrade drops the function.
  2. Route `POST /api/admin/registry/{entityType}/{recordId}/links` with body `{source, sourceId}` (Pydantic, `extra="forbid"`, the same length limits as `CreateBody`). The API name of the source maps to the internal name with `API_TO_INTERNAL` (`backend/src/aiad/admin/connectors.py`). Answers: 201 with the registry record in the list shape (`{id, name, links}`, plus `clientId` for a project); 404 "Not found" (-1); 409 "Already linked" (-2); 404 "Source record not found" (-6, add it to `_problem_for`); 403 for a non-Admin (`AdminContext`). After a success, queue the link suggestion run like `create` does.
  3. The path and the schemas in `docs/api/openapi.yaml` under `/api/admin/registry/{entityType}/{recordId}/links`.
- Requirement text: `docs/requirements.md`, `### REQ-017`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/`, `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Row-level security per tenant: the function reads the tenant only from `app.tenant_id` and never trusts a tenant in the body. A tenant-isolation test proves that an Admin of tenant A cannot link a record of tenant B, and cannot link to a registry record of tenant B (`backend/tests/isolation/`).
- Only registry records (source `aiad`) take links, as in AIAD-291.
- No new table and no new column.
- Synthetic data only in tests (ADR-008). The repository is public: no real tenant name, client name, host name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The frontend action (AIAD-405).
- Unlink a source record from a registry record.
- Move a linked source record from one registry record to another.
- Audit rows for registry changes (no audit exists for the AIAD-291 actions either).

## Done when
- [ ] Given an AIAD client and an unlinked HubSpot company of the same tenant, when the Admin posts the link, then the API answers 201, the company leaves `GET /api/admin/registry/clients/unlinked-records`, and the client lists the link in `GET /api/admin/registry/clients` (REQ-017).
- [ ] Given a client with one linked record, when the Admin links a second record of the same source, then both links are stored (REQ-017, many-to-many).
- [ ] Given a pending suggestion for the same source record, then after the link it is `accepted` when it names the same client and `rejected` when it names another client, and `GET /api/admin/link-suggestions` no longer lists it (REQ-017).
- [ ] Given a source record that is linked already, then 409; given an unknown record ID, then 404; given an unknown source record, then 404; given a non-Admin, then 403 (REQ-017).
- [ ] Given the same flow for a project and an unlinked Jira project, then the same results (REQ-017).
- [ ] Given two concurrent link calls for one source record to two different clients, then exactly one succeeds and the other answers 409 (REQ-017).
- [ ] Given two tenants, then an Admin of one tenant cannot link a record or a registry record of the other (tenant isolation test).
- [ ] Given `alembic downgrade -1` and `alembic upgrade head`, then both pass and `alembic heads` shows one head.
- [ ] Tests carry their requirement ID (`@pytest.mark.req("REQ-017")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_registry.py tests/admin/test_links.py tests/isolation`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-404 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
