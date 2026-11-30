# AIAD-266: Restrict the MOCO sync to users, absences and time entries with a per-tenant area config

**Story:** AIAD-264 · **Requirement IDs:** REQ-086, REQ-003, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Changes which personal data AIAD reads and stores from MOCO (users, time entries) and adds production sync config. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-132, AIAD-133 (both done)
**Branch:** `feat/AIAD-266-moco-scope-restriction` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Why this task is first
Management decided on 2026-11-30 (input through the Tech Lead) that the MOCO sync reads only users, absences and time entries for now. The read-only MOCO API key is ready. The Tech Lead enters it only after this PR is merged. Until then, no real MOCO data reaches AIAD.

## Goal
The MOCO connector reads and stores only the MOCO areas that are on for the tenant. With no tenant config, only users, absences and time entries are on. A time entry keeps its project and task as ID and name only, and maps into `core` without a synced MOCO project or task. The code of the other areas stays, and its tests still pass with the areas switched on.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/moco/areas.py` (new): the area names, the defaults, `parse_areas()` and `load_areas()`
  - `backend/src/aiad/connectors/moco/connector.py`: `MocoConnector(..., areas=...)`; `_run`, `reconcile`, `_parse_cursor` resume; the `time_entry` allowlist
  - `backend/src/aiad/connectors/moco/mapping.py`: time entries create or update ID-and-name project and task rows; `map_deferred_time_entries` query
  - `backend/tests/connectors/moco/conftest.py` (a fixture with all areas on, for the existing tests), `test_people_time.py`, `test_projects_finance.py`
  - `backend/tests/connectors/moco/test_areas.py` (new)
- Current code (merged with AIAD-132 and AIAD-133):
  - `connector.py`: `DESCRIPTION` holds the allowlist per entity; `_ENTITIES` is the run order (`user`, `customer`, `project`, `employment`, `absence`, `time_entry`, `invoice`, `planned_billing`, `cost_rate`); `_derive()` builds `task` and `budget` from a project; the cursor is `<entity>:<page>:<window>`; `reconcile()` returns the IDs per entity.
  - `mapping.py`: `map_moco()` maps any mix of records; `_entry_row()` returns `None` (deferred) when the project or task is not in `core`; `map_deferred_time_entries()` maps deferred entries again once their project, task and person exist.
  - The time entry allowlist today is `id, date, hours, billable, project.id, task.id, user.id`.
- Config storage: `app.connector.config` (jsonb, migration `0008_sync_tables.py`; one row per tenant and source; `aiad_worker` has SELECT on its own tenant). No migration is needed. Shape for `source = 'moco'`:
  `{"areas": {"users": true, "absences": true, "time_entries": true, "employments": false, "clients": false, "projects": false, "invoices": false, "planned_billing": false, "cost_rates": false}}`
- Areas and their entities (only areas with connector code; REQ-086 criterion 1):

  | Area | Entities | Default |
  | --- | --- | --- |
  | `users` | `user` | on |
  | `absences` | `absence` | on |
  | `time_entries` | `time_entry` | on |
  | `employments` | `employment` | off |
  | `clients` | `customer` | off |
  | `projects` | `project`, derived `task` and `budget` | off |
  | `invoices` | `invoice` | off |
  | `planned_billing` | `planned_billing` | off |
  | `cost_rates` | `cost_rate` | off |

  Contacts, planning, deals and offers, and expenses and purchases have no sync code and are never synced or stored; only the live lookup (AIAD-167) reads contacts.
- Wiring: no worker code builds a `MocoConnector` on `development` today. AIAD-270 (worker wiring, depends on this task) builds the MOCO factory and calls `areas=await load_areas(session, tenant_id)`. Do not build a factory here. The constructor default is the safe default: `MocoConnector(client)` without `areas` reads only users, absences and time entries.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-086`, `### REQ-003`, `### REQ-077`, and "Deferred: MOCO scope (Management, 2026-11-30)").
- Design: `docs/architecture.md` §5.1 (MOCO area config, REQ-086 and REQ-003) and §9 (PII inventory); also §3 (data model and RLS) and §5 (connectors and queue). This brief follows §5.1; if they differ, §5.1 wins and you tell the Orchestrator.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
1. `areas.py`: `AREAS` maps each area to its entities (table above); `DEFAULT_ON = frozenset({"users", "absences", "time_entries"})`. `parse_areas(config)` takes the `app.connector.config` value and returns the set of entities that are on. A missing `areas` key, or a missing area, uses the default. An unknown area name or a value that is not a boolean raises `ValueError` (fail closed: the run fails and records the error class; it never falls back to "all on"). `load_areas(session, tenant_id)` reads `config` for `source = 'moco'` in the tenant session (RLS); no row means the default.
2. `connector.py`: `MocoConnector.__init__` takes `areas: frozenset[str] = <default entities>`. `_run` and `reconcile` iterate only the entities that are on, in the `_ENTITIES` order, and send no request for an off entity. `test_connection` keeps `/users` (an on area). `live_lookup` is not gated by `areas`. A resumed cursor on an off entity continues with the next entity that is on. `reconcile()` returns keys only for entities that are on, so the reconciliation does not read an off area as "all deleted". Switching an area off stops the fetch and deletes nothing: the reconciliation does not touch the records of an off area that AIAD stored earlier (OQ-47b).
3. Allowlist: add `project.name` and `task.name` to `time_entry`. Do not add any other project or task field (no client, budget, rates, billing status). The `user` allowlist does not change in this task (the role is AIAD-268).
4. `mapping.py`: for each time entry, upsert a `core.project` row (`source = 'moco'`, `source_id` = project ID, `name`) and, when the entry has a task, a `core.task` row (`project_id`, `source_id`, `name`) before the time entry. On conflict, update only `name`, so a full project record from the `projects` area (when it is on later) keeps its other columns. Use the ID as the name when the payload has no name. A time entry is deferred only when its person is not in `core`; update `map_deferred_time_entries()` to match.
5. Keep all other mapping code for the off areas. The existing tests for those areas run with a connector that has all areas on.

## Decisions (Tech Lead 2026-11-30)
- **OQ-45, decided (Tech Lead 2026-11-30):** AIAD keeps the MOCO user ID, email and active flag as link keys. They are already in the `user` allowlist; this task does not change them. The role field is AIAD-268.
- **OQ-46, decided (Tech Lead 2026-11-30):** the project ID and name from time entries are MOCO project records with ID and name only (the stub rows above). AIAD stores no MOCO client. The mapping screen (AIAD-157, AIAD-191) may use the project ID and name from time entries.
- **OQ-47 (a), decided (Tech Lead 2026-11-30):** no Admin screen and no API change the area config in v1. The delivery team changes it through a reviewed `risk:high` change after a Management decision; the CLI for that is AIAD-267. **(b), decided (Tech Lead 2026-11-30):** switching an area off stops the fetch and deletes nothing. The reconciliation does not touch the records of an off area that AIAD stored earlier. The project needs all MOCO data later, so there is no purge task.

## Constraints
- No new migration; use `app.connector.config`.
- Fail closed on a bad config. Never log the config of another tenant or any record content.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows (the first split point: move the mapping stub rows to a second PR).
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- The CLI to show and set the config (AIAD-267).
- The MOCO user role (AIAD-268).
- Deleting stored records of an off area. Not planned: off stops the fetch and deletes nothing (OQ-47b, Tech Lead 2026-11-30).
- The Admin connector config API (AIAD-155) and any Admin screen.
- Curated views and metric definitions of the deferred metrics (they stay; AIAD-147 keeps them out of the query allowlist).

## Done when
- [ ] Given a tenant without config, when the MOCO backfill, incremental sync and reconciliation run, then the call recorder shows requests only to the exact paths `/api/v1/users`, `/api/v1/schedules` and `/api/v1/activities` (exact path match, so no request to `/api/v1/users/employments` passes as `/users`), and `raw.record` and `core` hold no employment, client, budget, invoice, planned billing or cost rate record, and the MOCO project and task rows hold only ID and name (REQ-086, REQ-003).
- [ ] Given a config with `projects` and `invoices` on, when the backfill runs, then those endpoints are read again and their records map as before (REQ-086 "code stays").
- [ ] Given a time entry with project and task ID and name, when it is synced with `projects` off, then `core.time_entry` points to a `core.project` and `core.task` row that holds only the ID and name, and `raw.record` holds no other project or task field (REQ-003).
- [ ] Given a config with an unknown area or a non-boolean value, when the run starts, then it fails with a recorded error and sends no request.
- [ ] Given config changes for tenant A, when the next MOCO run of tenant B starts, then tenant B uses its own config (REQ-086).
- [ ] Given a backfill cursor on `customer` and `clients` off, when the run resumes, then it continues with the next entity that is on.
- [ ] Given stored invoice records and `invoices` switched off, when the next sync and `reconcile()` run, then no invoice request is sent and the stored invoice records stay unchanged (OQ-47b).
- [ ] Tests: unit tests for `parse_areas`; integration tests with the call recorder and the database; names contain REQ-086 or REQ-003 (`@pytest.mark.req("REQ-086")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-266 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
