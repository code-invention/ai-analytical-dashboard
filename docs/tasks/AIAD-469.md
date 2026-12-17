# AIAD-469: Revoke the OAuth access at the provider on remove and replace, for every provider

**Story:** AIAD-361 · **Requirement IDs:** REQ-096, REQ-097, REQ-099, REQ-002, REQ-070, REQ-095 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Token revocation at the provider (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-384, AIAD-468, AIAD-491
**Branch:** `feat/AIAD-469-oauth-revoke-per-provider` off `development` · **Approx. changed lines:** 350
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
"Remove access" and a replacement with another account end the OAuth access at the provider, for each provider that has a revoke call. For a provider without one, the warning tells the Admin where to remove the AIAD connection. Follow-up of AIAD-384 (PR 387, finding 12), widened on 2026-12-17 to each provider (ADR-009 Amendment 2026-12-17, item 10, and item 8 of the Amendment 2026-12-07).

## Context
- Revoke calls of the provider table: Notion `POST /v1/oauth/revoke`, Asana `POST /-/oauth_revoke`. Atlassian and HubSpot are marked (C): this task confirms with a test app if they have a revoke call, and writes the result into its PR for the ADR table.
- Rules of item 8 (2026-12-07): timeout 10 s; a failed revoke does not stop the deletion; the log holds the failure class only; after a 401 the API refreshes once under the lock and revokes again; with `invalid_grant` it does not revoke again and deletes the row.
- Build-time check of item 8: does the revoke call accept the refresh token? The PR records the result for each provider.
- Paths: the remove and replace paths in `backend/src/aiad/admin/connectors.py` and the callback in `backend/src/aiad/admin/oauth.py` (a replacement with another account).
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-096`, `### REQ-097`, `### REQ-099`, `### REQ-002`, `### REQ-070`, `### REQ-095`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- A change of what "Remove access" does to the stored data: the data stays (OQ-53 a).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a stored OAuth access of a provider with a revoke call, when an Admin removes the access, then AIAD calls the revoke endpoint, deletes the row and pauses the source (REQ-096, REQ-097, REQ-099, REQ-002).
- [ ] Given a revoke that fails (network error or 5xx), when an Admin removes the access, then the row is still deleted, the log holds the failure class only, and the Admin sees the warning to remove the AIAD connection in the settings of the provider (REQ-095).
- [ ] Given a revoke that returns 401, when the refresh works, then AIAD refreshes once under the lock and revokes again with the new token; given a refresh that returns `invalid_grant`, then AIAD does not revoke again and deletes the row (REQ-096).
- [ ] Given an Admin who replaces an OAuth access with an access of another account or with an API key, then AIAD ends the old OAuth access at the provider, and a revoke failure does not stop the replacement (REQ-095).
- [ ] Given a provider without a revoke call, when an Admin removes the access, then AIAD deletes the row, and the warning names the place in the provider settings where the Admin removes the connection (REQ-097).
- [ ] Given the build-time checks, then the PR body has the result for each provider (a Tech Lead merge path holds the table: the Tech Lead adds the result to ADR-009).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-096")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_manage.py tests/admin/test_notion_oauth.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-469 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
