# AIAD-497: Asana in the Admin API: connect with a token, workspace, project list and saved selection

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-002, REQ-089, REQ-090, REQ-091, REQ-095 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Admin API that stores an access of a tenant and reads live lists from the source (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-495, AIAD-496
**Branch:** `feat/AIAD-497-asana-admin-api` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An Admin connects Asana through the Admin API with a personal access token, reads the workspaces and the projects of the account, and saves the selection. The overview lists Asana.

## Context
- Design: `docs/architecture.md` §5.3 "Access" and "Choose what to sync", and §5.0 (config keys).
- `backend/src/aiad/admin/connectors.py`: the form check of `connect` (Asana takes `secret` only), the config key list of `PUT /{source}` (`asana`: `enabled`, `workspaceGid`, `projects`), the confirm rule for a deselected project (AIAD-383, as for Jira), and two new routes: `GET /api/admin/connectors/asana/workspaces` (ID and name) and `GET /api/admin/connectors/asana/projects?workspace=<ID>` (ID and name of each project that is not archived).
- The lists are read live and are not stored. A workspace ID and a project ID are strings of digits; the API checks the form before it sends a request.
- Remove the guard of AIAD-495, so `API_SOURCES` and the overview list `asana`. `core.admin_source_counts()` counts `raw.record` by source and entity, so the counts need no change.
- The Data sources page has its own order list (`ORDER` in `frontend/src/features/data-sources/DataSources.tsx`). Check that the page shows no broken card for a source that it does not know, before the frontend tasks AIAD-499 and AIAD-500 merge. Write the result into the PR.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-002`, `### REQ-089`, `### REQ-090`, `### REQ-091`, `### REQ-095`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
- Design: `docs/architecture.md` §5.3 (Asana source) and §5.4 (sign-in connections); ADR-009 Amendment 2026-12-17. The ADR wins over this brief where they differ. Research and provider facts: `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The browser never receives a token (REQ-068). No token, code, verifier, client secret or key in a log, an audit row or a response (REQ-070).
- Read-only access to each source: GET requests only, apart from the POST paths that a source documents as read-only search (REQ-002, REQ-067).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log. A test never calls a real provider: use a fake transport.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Tech Lead.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`). Agents cannot read `.env` files: a person adds a name to `deploy/.env.example`.

## Out of scope
- The page and the dialog (AIAD-499, AIAD-500).
- OAuth (AIAD-503).
- A workspace or project name in the stored config: the config holds IDs only.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a valid token (fake Asana), when an Admin calls `connect`, then the test runs, AIAD stores the access encrypted and writes the audit row `connector.access_saved`; a failed test stores nothing (REQ-089, REQ-090, REQ-002).
- [ ] Given a `connect` body with `baseUrl` or `account`, then the answer is 422 with a field message (REQ-089).
- [ ] Given a stored access, then `workspaces` returns the ID and the name of each workspace, and `projects` returns only the projects of that workspace that are not archived (REQ-098, REQ-091).
- [ ] Given a `workspace` value that is not a string of digits, then the answer is 422 and no request leaves the process.
- [ ] Given `PUT /api/admin/connectors/asana`, then it saves `workspaceGid` and `projects` and writes the audit row `connector.selection_changed`; another key, an empty project list or an ID of the wrong form gives 422 (REQ-091).
- [ ] Given a change that removes a selected project, then it needs the confirmation of AIAD-383, as for Jira (REQ-091, REQ-095).
- [ ] Given a user without the Admin role, then each route returns 403; a route never uses the access of another tenant (REQ-002).
- [ ] Given the overview, then it lists `asana` with its status and its counts for projects and tasks (REQ-098).
- [ ] `docs/api/openapi.yaml` has the new routes and the Asana keys.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-098")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_asana_admin.py tests/admin/test_connector_connect.py tests/admin/test_connector_config.py tests/admin/test_sync_overview.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-497 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
