# AIAD-316: Sync TeamOS clients from the project rows: make the clients database optional

**Story:** AIAD-17 · **Requirement IDs:** REQ-005, REQ-030, REQ-057 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Personal and client data: it changes what the TeamOS sync stores in `raw` and `core` (client names) and the reconcile listing. The excluded-pages check (REQ-057) must stay on every path.
**Depends on:** none
**Branch:** `feat/AIAD-316-teamos-clients-from-projects` off `development`
**ADRs:** ADR-001 (stack), ADR-008 (real data outside production), ADR-012 (widget spec), ADR-015 (minimum width 1280 px)
**Origin:** Tech Lead request 2026-12-04: the pages look like wireframes; build them from the design boards and make Dev show real data, ahead of the remaining Sprint 2 feature tasks (`docs/plan.md` §13).

## Goal
A TeamOS sync runs with only the projects database configured. The client of each project comes from the "Client" property of the project row, whatever its Notion type, and the sync creates one `core.client` per distinct client name and links the project to it. Today the sync refuses to start without `clientsDatabaseId`, and the real TeamOS has no clients database, so `core.client` stays empty and Client 360 has no clients.

## Context
- Facts about the real TeamOS (Tech Lead, 2026-12-01; no record values): the root page is a knowledge hub. The project data is one inline "List" database (ID `2ae765f3a15a809ca6eafb7ed5a34c0f`) with rows: project (title), status, client as plain text or a tag. There is NO clients database. The other sub-pages are for the knowledge index only (AIAD-145). TeamOS has no sensitive pages (no excluded pages today).
- Code facts (checked 2026-12-04):
  - `backend/src/aiad/sync/factories.py` `notion_factory`: `if setup.for_sync and not (config.projectsDatabaseId and config.clientsDatabaseId): raise ValueError("notion config needs both database IDs")`.
  - `backend/src/aiad/connectors/teamos/connector.py`: lists pages of the two databases; rows of the clients database become `client` records (`mapping.map_client`).
  - `backend/src/aiad/connectors/teamos/mapping.py` `map_project`: `"client_ids": _relation_ids(page, "Client", excluded)` (relation only), `"status": _option(page, "Status")`.
  - `backend/src/aiad/connectors/teamos/core_mapping.py`: upserts clients first, then projects with `client_id = _first(client_ids, clients)`.
  - `backend/src/aiad/admin/connectors.py` `CONFIG_KEYS["notion"] = {"projectsDatabaseId", "clientsDatabaseId"}`; `backend/src/aiad/sync/connector_config.py` parses the config.
  - Reconcile (`backend/src/aiad/sync/reconcile.py`) deletes records that the connector no longer lists.
- Approach:
  1. `clientsDatabaseId` becomes optional for a sync; `projectsDatabaseId` stays required.
  2. `map_project` reads the "Client" property by type: `relation` (as today, IDs), `select` / `multi_select` (option names), `rich_text` / `title` (plain text). For text and options, it emits `client_names` (trimmed, empty dropped). Add an optional config key `clientProperty` (default `"Client"`) in `CONFIG_KEYS` and `ConfigBody`, so a renamed column needs no code change.
  3. The connector emits one `client` record per distinct normalized client name, with a stable source ID derived from the database ID and the normalized name (for example `name:<sha256 of lower-cased, whitespace-collapsed name>[:32]`), and the project carries that source ID in `client_ids`. The `core_mapping` path then works unchanged.
  4. Reconcile: the listing of client source IDs includes the derived IDs, so a client stays while at least one project row names it and is deleted when none does.
  5. `docs/runbook.md` "TeamOS (Notion) integration setup": the config is `{"enabled": true, "projectsDatabaseId": "<id>"}`; `clientsDatabaseId` only if a clients database exists.
- Files to change: `backend/src/aiad/sync/factories.py`, `backend/src/aiad/sync/connector_config.py`, `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/connectors/teamos/connector.py`, `mapping.py`, `core_mapping.py` (only if needed), tests in `backend/tests/connectors/teamos/` and `backend/tests/sync/`, `docs/runbook.md`, `docs/api/openapi.yaml` (the new config key).
- Repository layout: `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`), `deploy/` (Compose, VM scripts).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Gap analysis: `docs/design/ui-gap-analysis.md`. Plan: `docs/plan.md` §13.
- Requirement text and acceptance criteria: `docs/requirements.md` (`### REQ-005`, `### REQ-030`, `### REQ-057`).

## Constraints
- Synthetic data only in tests and fixtures (ADR-008, REQ-078): invented client and project names. Do not copy the real database ID into a test.
- The excluded-pages check stays: a project row on an excluded page is dropped with its client name; a client name that only excluded rows carry produces no client.
- Never-store list (REQ-077) unchanged. No new table and no migration.
- One PR into `development`, Conventional Commits, under 400 changed lines.

- `docs/runbook.md`: AIAD-315 (same batch) also edits it. Make the runbook change last: after AIAD-315 has merged, merge `origin/development` into this branch (a merge commit, no rebase), then commit the runbook change. Until then, do not touch `docs/runbook.md` (rule in `docs/plan.md` §13, batch 1).

## Out of scope
- Enabling the connector and starting the backfill on Dev (AIAD-327, Tech Lead).
- Link suggestions between the new clients and MOCO/HubSpot (existing `link.suggest` job).
- A clients database that does not exist.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a notion config with only `projectsDatabaseId`, when a backfill runs, then it no longer raises and it stores the project rows (REQ-005).
- [ ] Given project rows whose "Client" is a select, a multi-select, rich text or a relation, when the sync maps them, then `core.client` has one row per distinct client and each project has the right `client_id` (REQ-005, REQ-030).
- [ ] Given two rows with "Acme GmbH" and " acme  gmbh", when they map, then they produce one client (normalized key) with the first-seen display name.
- [ ] Given a client name that no project row carries any more, when reconcile runs, then that client is deleted; a client still named by a row stays.
- [ ] Given a project row on an excluded page, when the sync runs, then neither the project nor its client name is stored (REQ-057).
- [ ] Given `clientProperty: "Kunde"` in the config, when the sync maps rows, then it reads that property.
- [ ] Tests: pytest, names or marks with REQ-005, REQ-030, REQ-057. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/teamos tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-316 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
