# AIAD-491: Shared OAuth module: provider table, token client and token storage by source

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-099, REQ-096, REQ-066, REQ-070, REQ-077 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — OAuth token client, token storage and a data migration of a SECURITY DEFINER function (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-511
**Branch:** `feat/AIAD-491-shared-oauth-module` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
The OAuth token code has no Notion name in it. One provider table describes Notion, Asana, Jira and HubSpot. One token client talks to the token endpoint of each provider in its format. The refresh and the storage take the source as a parameter. Notion works as before.

## Context
- **Not ready until the Tech Lead merges the specification PR (AIAD-511).** ADR-009 Amendment 2026-12-17, items 1, 2, 6 and 7.
- Today: `backend/src/aiad/sync/oauth_tokens.py` has the Notion host, the settings names, `NotionOAuthClient`, and `_LOCK`, `_READ` and `_STORE` with `'notion'`. `backend/src/aiad/sync/factories.py` builds a `NotionOAuthClient` for each refresh. `backend/src/aiad/config.py` has three `notion_oauth_*` settings. Migration 0052 makes `app.store_refreshed_token` accept `'notion'` only.
- New file `backend/src/aiad/sync/oauth_providers.py`: one frozen entry for each provider with the values of the table "Provider facts" of the amendment (stored source name, name in the API path, authorize URL, token URL, where the client ID and secret go, body encoding, scopes, extra authorize parameters, PKCE flag, revoke call). A value marked (C) goes in as the table has it; AIAD-503, AIAD-505 and AIAD-507 confirm it. The interim values: HubSpot token URL `https://api.hubapi.com/oauth/v3/token`; PKCE on for Asana, off for Jira and HubSpot; no revoke call for Jira and HubSpot. Each entry has the flag `enabled`: true for Notion, false for Asana, Jira and HubSpot until their tasks (AIAD-503, AIAD-505, AIAD-507). The token client does not read the flag.
- Token client formats: Notion uses HTTP Basic and a JSON body. Asana and HubSpot send the client ID and secret in a form-encoded body. Jira sends them in a JSON body.
- Settings: `asana_oauth_client_id`, `asana_oauth_client_secret` (secret), `asana_oauth_redirect_uri`, and the same for `jira_` and `hubspot_`. `oauth_configured(settings, source)` is true only when the three values of that provider are set. `deploy/compose.yaml` passes the nine names to `api` and `worker`, empty by default (name this in the PR body as a Tech Lead check).
- Migration (next free number): replace `app.store_refreshed_token` with the allow-list `notion`, `asana`, `jira`, `hubspot`. Keep each other rule of the function (owner, `search_path`, REVOKE and GRANT, tenant and role checks, SQLSTATE values).
- The parser drops the identity of the approving user (Notion `owner`, Asana `data`) and each name, avatar or email of a response.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-099`, `### REQ-096`, `### REQ-066`, `### REQ-070`, `### REQ-077`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The routes (AIAD-492).
- The refresh before expiry and the second refresh in a run (AIAD-493).
- A provider sign-in that an Admin can use: the dialog does not change here.
- `deploy/.env.example` (a person; AIAD-502, AIAD-504, AIAD-506).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the Notion tests of AIAD-384 (`backend/tests/admin/test_notion_oauth.py` and the refresh tests), when the suite runs, then they pass with no change in their expectations (REQ-096).
- [ ] Given a code exchange and a refresh for each provider against a fake token endpoint, then each request has the format of the provider table: where the client ID and secret go, and JSON or form encoding (REQ-097, REQ-099).
- [ ] Given a refresh response without a new refresh token, then the stored refresh token stays. Given a response with a new one, then AIAD stores it (REQ-097, REQ-099).
- [ ] Given `app.store_refreshed_token` with a source off the allow-list, then it raises SQLSTATE 22023. Given `asana`, `jira` or `hubspot` and the session of tenant A, then no row of tenant B changes (REQ-066).
- [ ] Given two parallel refreshes of one tenant and one source, then one call goes to the provider, and a refresh of another source of the same tenant does not wait for it (REQ-097).
- [ ] Given a token response with the identity of the approving user, then no stored value and no log line holds it (REQ-077, REQ-070).
- [ ] Given a provider whose three settings are not all set, then `oauth_configured` is false for that source only (REQ-097).
- [ ] Given a provider that is not enabled, when its three settings are set, then `oauth_configured` is false (REQ-097).
- [ ] Given the code of the OAuth module outside `oauth_providers.py`, then it has no provider name, no provider host and no provider-specific branch.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py tests/sync tests/db`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-491 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
