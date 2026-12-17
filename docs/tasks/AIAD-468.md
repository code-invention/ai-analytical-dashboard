# AIAD-468: Refresh the OAuth access in the connection test, the dialog lists and the live lookup, for every provider

**Story:** AIAD-361 · **Requirement IDs:** REQ-096, REQ-097, REQ-099, REQ-070, REQ-090 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Token refresh on the API and agent paths (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-384, AIAD-493
**Branch:** `feat/AIAD-468-oauth-refresh-all-callers` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
An OAuth access also works in the API connection test, in the lists of the connect dialog and in the agent live lookup, for each provider. These callers get the token through the OAuth module, refresh it under the lock, and return `access_ended` when the refresh ends. Follow-up of AIAD-384 (PR 387, finding 12), widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 8).

## Context
- Without this task, the connection test fails one hour after an Asana sign-in.
- Callers: the connection test and `_connector_setup` in `backend/src/aiad/admin/connectors.py`, the lists `GET …/teamos/databases` and `GET …/jira/projects` (and later the Asana and Jira site lists), and `backend/src/aiad/agent/tools/live_lookup.py`.
- Read path of each caller (ADR-009 Amendment 2026-12-07, item 4): an Admin reads the row of `app.connector_credential`; the live lookup of a Management chat user reads through `app.agent_source_credential(<source>)` (migration 0033).
- Texts in `backend/src/aiad/admin/access_messages.py`: "The Notion access ended. Connect TeamOS again." (unchanged), "The Asana access ended. Connect Asana again.", "The Jira access ended. Connect Jira again.", "The HubSpot access ended. Connect HubSpot again."
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-096`, `### REQ-097`, `### REQ-099`, `### REQ-070`, `### REQ-090`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The worker path (AIAD-493).
- Revocation (AIAD-469).
- The Asana workspace and project lists (AIAD-503) and the Jira site list (AIAD-507): these lists do not exist yet, and each of the two tasks has its own refresh check.
- The HubSpot lookup scopes (decision D6): the HubSpot lookup with an OAuth access answers "not available" (AIAD-505).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a stored OAuth access that the provider refuses with a 401, when an Admin runs the connection test, then AIAD refreshes once, sends the call again once and the test passes, for each provider (REQ-096, REQ-097, REQ-099).
- [ ] Given a refresh that ends with `invalid_grant`, when an Admin runs the connection test, then it returns the failure class `access_ended` with the text of that source (REQ-090).
- [ ] Given a list in the connect dialog (TeamOS databases, Jira projects), when the stored access is refused with a 401 and can be refreshed, then the list loads after one refresh (REQ-096, REQ-097).
- [ ] Given a Management chat user whose live lookup gets a 401, when the stored access can be refreshed, then the lookup refreshes once under the lock and answers; when the refresh fails, then the lookup answers "not available" (REQ-096).
- [ ] Given a stored `expires_at` less than 5 minutes ahead, when one of these callers asks for the token, then AIAD refreshes first, and no token value is in a log, an audit row or a response (REQ-070).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-096")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_access_test.py tests/admin/test_teamos_databases.py tests/agent/tools/test_live_lookup.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-468 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
