# AIAD-495: Asana connector: contract, field allow-list and access test

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-001, REQ-002, REQ-067, REQ-077, REQ-090 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — A new connector that reads a source of a tenant and decides which fields AIAD stores (personal data). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-511
**Branch:** `feat/AIAD-495-asana-connector-contract` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The Asana connector exists on the connector contract: it describes its two entities with the field allow-list, it tests an access, and it stores no field outside the allow-list. The Admin API does not offer Asana yet.

## Context
- Design: `docs/architecture.md` §5.3. The smallest connector to copy the shape from is `backend/src/aiad/connectors/hubspot/`.
- New folder `backend/src/aiad/connectors/asana/`: `connector.py` and `mapping.py` (the field allow-list of the table in §5.3).
- Access: `Authorization: Bearer <token>` (a personal access token now; OAuth tokens later use the same header). Host allow-list in `backend/src/aiad/sync/http.py`: `"asana": ("app.asana.com",)`. The paths start with `/api/1.0`. GET only; no POST allow-list.
- Each request names its fields with `opt_fields`, so Asana returns no field outside the allow-list.
- Access test: `GET /workspaces`, then the smallest read that proves that the access can read projects and tasks. The test calls no user endpoint: the sign-in asks for no user scope, so `GET /users/me` would return 403 (ADR-009 Amendment 2026-12-17, item 3). AIAD keeps and logs nothing of an answer, also no workspace name. A workspace without a project passes the test.
- `parse_config` in `backend/src/aiad/sync/connector_config.py`: `workspaceGid` (string of digits) and `projects` (list of strings of digits).
- `live_lookup` returns "not available". `backfill`, `incremental` and `reconcile` come with AIAD-496 and AIAD-498.
- `API_SOURCES` in `backend/src/aiad/admin/connectors.py` and the overview in `backend/src/aiad/admin/sync_overview.py` come from `SOURCE_HOSTS`. Until AIAD-497, a guard keeps `asana` out of the Admin API and the overview, so no Admin connects a source that cannot import yet. AIAD-497 removes the guard.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-098`, `### REQ-001`, `### REQ-002`, `### REQ-067`, `### REQ-077`, `### REQ-090`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The backfill and the incremental sync (AIAD-496).
- The Admin API (AIAD-497).
- A user entity, the scope `users:read`, tasks in `core`, a live lookup (decision D1).
- OAuth (AIAD-503).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `describe()`, then it lists the entities `project` and `task` with exactly the stored fields of §5.3 (REQ-098, REQ-001).
- [ ] Given an Asana payload with a task name, notes, comments, custom fields, an assignee name and email, and a membership in a project that is not selected, when the mapping runs, then the record holds only the allow-list fields and only the selected projects (REQ-077).
- [ ] Given any call of the connector, then it is a GET to `app.asana.com` with `opt_fields`; a write method raises before a request leaves the process (REQ-002, REQ-067).
- [ ] Given the access test, then a 401 gives `access_rejected`, a 403 `permission_missing`, a 429 `rate_limited`, a network error `unreachable`, and a pass gives the text "Asana accepted the access. AIAD can read projects and tasks." (REQ-090).
- [ ] Given the access test, then it calls `GET /workspaces` and no user endpoint, and no stored value and no log line holds a workspace name or another part of an answer (REQ-077, REQ-070).
- [ ] Given `parse_config("asana", …)`, then it accepts `workspaceGid` and `projects` as strings of digits and rejects each other form.
- [ ] Given the Admin API and the overview after this task, then they do not list `asana`.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-098")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana tests/connectors/test_check_access.py tests/compliance/test_never_store.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-495 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
