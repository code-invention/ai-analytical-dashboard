# AIAD-271: Align the connector config keys with the OpenAPI filters field of PUT /connectors/{source}

**Story:** AIAD-20 · **Requirement IDs:** REQ-010, REQ-001 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (before AIAD-155)
**Risk:** risk:medium — Fixes the shape of the per-tenant connector config that the sync and the Admin API share; a wrong shape makes a sync read the wrong Jira projects or TeamOS databases. No credential, personal data or migration.
**Depends on:** AIAD-270 (adds `sync/factories.py` and `docs/architecture.md` §5.0; PR #129)
**Blocks:** AIAD-155 (the connector config API writes the shape this task fixes; add AIAD-271 to its dependencies)
**Decider:** the **solution architect** decides the config shape (step 1) before an engineer starts step 2. The planner gives a default below; it is a proposal, not the decision.
**Branch:** `refactor/AIAD-271-connector-config-shape` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
AIAD-270 reads the connector config from `app.connector.config` (jsonb) as top-level keys, documented in `docs/architecture.md` §5.0:
- MOCO: `baseUrl`, `areas` (§5.1);
- Jira: `baseUrl`, `projects` (list of project keys), `sprintField` (default `customfield_10020`);
- TeamOS (internal source `notion`): `projectsDatabaseId`, `clientsDatabaseId`.

`docs/api/openapi.yaml`, `PUT /api/admin/connectors/{source}` ("Enable a connector and set its filters (REQ-010)"), has the body `{ enabled: boolean, filters: object (additionalProperties: true) }`. So the API contract puts the selection under `filters`, and the sync reads it at the top level. No API or CLI writes `projects`, `sprintField` or the TeamOS database IDs yet (AIAD-155 adds the API). Tech Lead decision 2026-12-01: keep the top-level keys in AIAD-270 and align later, in this task. §5.0 lists this as an open point for the solution architect.

## Goal
One documented shape for the connector config, used by the OpenAPI schema, the sync factories and (later) the AIAD-155 API, with one typed parser per source that the factories use now and AIAD-155 reuses.

## Step 1: decision (solution architect)
Decide the shape and record it in `docs/architecture.md` §5.0 (replace the "Open point" paragraph with the decision, date and decider). Write an ADR only if the solution architect judges the choice significant (`write-adr` skill).
- **Option (a), planner default:** keep the top-level keys. Replace `filters` in the OpenAPI request body with typed, per-source properties (`projects`, `sprintField` for Jira; `projectsDatabaseId`, `clientsDatabaseId` for TeamOS). No stored data changes, and it matches the Tech Lead decision of 2026-12-01.
- **Option (b):** keep `filters` in the API and move the selection under `config.filters` in storage. Needs a change in the factories and a data step for any stored config.
- Either option must keep these rules:
  - `areas` stays top-level and is not writable through the API (OQ-47a, Tech Lead 2026-11-30: only the `aiad_owner` CLI of AIAD-267 changes it; AIAD-155 returns 422 for `areas`).
  - `baseUrl` stays top-level and is written by `PUT /api/admin/connectors/{source}/credentials` only.
  - An update keeps the keys it does not name (AIAD-155 scope note).
  - TAL is never a valid Jira project key (REQ-004, REQ-010; constant `EXCLUDED_PROJECT` in `backend/src/aiad/connectors/jira/mapping.py`).

## Step 2: alignment (engineer, after step 1)
- Files to change or add:
  - `backend/src/aiad/sync/connector_config.py` (new): one typed config per source (pydantic v2 models, already a dependency) with a `parse_config(source, raw: Mapping[str, Any])` that raises `ValueError` on a bad shape. MOCO delegates `areas` to `parse_areas` in `backend/src/aiad/connectors/moco/areas.py` (do not duplicate it).
  - `backend/src/aiad/sync/factories.py`: `jira_factory` and `notion_factory` read their keys through `parse_config` instead of the inline `isinstance` checks. Behaviour stays the same: a bad config raises before any request; TeamOS needs both database IDs for a sync (`for_sync=True`) and none for a test-connection.
  - `docs/api/openapi.yaml`: the request body of `PUT /api/admin/connectors/{source}` matches the decided shape (per-source schemas; `areas` and `baseUrl` not in it). Keep `enabled`.
  - `docs/architecture.md` §5.0: the decided shape (step 1 text).
  - Tests: `backend/tests/sync/test_connector_config.py` (new), `backend/tests/sync/test_factories.py`.
- If option (b) wins: add the factory change and a one-off data step for stored config (an Alembic data migration makes the task `risk:high`; tell the Orchestrator before you start).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-010`, `### REQ-001`). Design: `docs/architecture.md` §5.0, §5.1.

## Constraints
- No API endpoint in this task: the write path is AIAD-155.
- Synthetic data only in tests (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 150 changed lines (S).
- Stack per ADR-001; no new dependency.

## Out of scope
- `PUT /api/admin/connectors/{source}` and `GET /api/admin/connectors/jira/projects` (AIAD-155). The backlog item's second acceptance check ("An Admin can write the Jira project selection and the TeamOS database IDs through the API or a CLI") moves to AIAD-155, which depends on this task.
- A CLI for the Jira or TeamOS keys (not requested; OQ-47a covers `areas` only).
- The Admin connectors screen (AIAD-202).

## Done when
- [ ] `docs/architecture.md` §5.0 records the decided shape, the decider (solution architect) and the date; the "Open point" text is gone.
- [ ] The OpenAPI body of `PUT /api/admin/connectors/{source}` and `parse_config` describe the same keys for Jira and TeamOS; neither accepts `areas` or `baseUrl` as an API field (REQ-010).
- [ ] Given a Jira config with `projects: "ABC"` (not a list) or a non-string `sprintField`, when `parse_config` runs, then it raises `ValueError` and the factory sends no request (REQ-001).
- [ ] Given `projects: ["ABC", "TAL"]`, when the Jira config is parsed, then TAL is rejected or dropped, as the connector does today (REQ-010).
- [ ] Given a TeamOS config without `clientsDatabaseId`, when a sync factory opens it, then it raises; when a test-connection opens it, then it does not.
- [ ] Every existing test in `tests/sync/test_factories.py` still passes.
- [ ] Tests: names or marks carry REQ-010 (`@pytest.mark.req("REQ-010")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_connector_config.py tests/sync/test_factories.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-271 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
