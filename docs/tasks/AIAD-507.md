# AIAD-507: Jira OAuth: site discovery, cloud ID and API calls through api.atlassian.com

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-004, REQ-010, REQ-039, REQ-068, REQ-070 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — OAuth sign-in of a new provider and a new host for the Jira calls (auth, SSRF guard). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-492, AIAD-493, AIAD-468, AIAD-469, AIAD-506
**Branch:** `feat/AIAD-507-jira-oauth-site-and-gateway` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
With a Jira OAuth access, AIAD finds the Jira site of the access, stores its ID and address, and the Jira connector reads the same data through `api.atlassian.com`. The API token path does not change.

## Context
- `docs/architecture.md` §5.4 "Jira with OAuth"; ADR-009 Amendment 2026-12-17, items 3 and 11.
- After the callback, the API reads `GET https://api.atlassian.com/oauth/token/accessible-resources`. One site: store `cloudId` and `baseUrl` in `app.connector.config`. More than one: `GET /api/admin/connectors/jira/sites` returns the ID and the address of each site; `PUT /api/admin/connectors/jira` with `cloudId` stores the selected site. The server accepts only a `cloudId` of that list and takes the address from the list, never from the request. AIAD stores no site name and no avatar.
- The connector calls `https://api.atlassian.com/ex/jira/{cloudId}/…` with an OAuth access: `SOURCE_HOSTS["jira"]` in `backend/src/aiad/sync/http.py` gets `api.atlassian.com`, and the connector gets a path prefix (the base URL check keeps the host only). The whole `cloudId` must match `^[0-9a-f-]{36}$` (`re.fullmatch`) before it goes into a path. Boards and sprints use the same prefix (`/rest/agile/1.0/…`).
- `backend/src/aiad/sync/factories.py` selects the base by the access kind: the site address for an API token, the gateway and the prefix for OAuth.
- The agent tool `live_lookup_jira` (`backend/src/aiad/agent/tools/live_lookup.py`) opens the connector through `make_agent_open_connector`. With an OAuth access it must get the same gateway and prefix as the sync (REQ-039).
- Check with the registered app (AIAD-506): the authorize parameters (`audience`, `prompt`), `expires_in`, if one app can hold classic and granular scopes, if Atlassian documents PKCE, and if a revoke call exists (then: does it accept the refresh token, and does the revoke of the first refresh token leave the access of a second sign-in with the same account in use). Write the results into the PR body for the provider table of ADR-009.
- The site address stays in `baseUrl`, because Client 360 builds its Jira links from it. TAL stays excluded in code (REQ-004).
- An Atlassian refresh token ends after 90 days without use: the run then fails with `access_ended` and the text "The Jira access ended. Connect Jira again."
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-004`, `### REQ-010`, `### REQ-039`, `### REQ-068`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The site choice in the dialog (AIAD-508).
- A change of the data that the Jira connector reads.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the provider entry `jira` and a passed check with the registered app, then this task sets its flag `enabled` to true, and with the three settings the overview then has `oauthAvailable` true for it. Before the check passes it is false also with the settings (REQ-097).
- [ ] Given the Jira tests of the API token path (`backend/tests/connectors/jira/`), when the suite runs, then they pass with no change in their expectations (REQ-004).
- [ ] Given an approved sign-in that covers one site (fake Atlassian), then the config holds the `cloudId` and the address of that site, and no site name (REQ-097).
- [ ] Given an approved sign-in that covers two sites, then `sites` returns both, and `PUT` with the `cloudId` of one of them stores it with the address from the list (REQ-097).
- [ ] Given a `cloudId` that is not in the list or that has the wrong form, then the answer is 422 and nothing is stored (REQ-068).
- [ ] Given a Jira source with an OAuth access, when the sync runs, then each request goes to `api.atlassian.com` under `/ex/jira/<cloudId>/`, and the stored issues, status changes, sprints and projects are equal to those of the API token path for the same fake data (REQ-004, REQ-010).
- [ ] Given `GET /api/admin/connectors/jira/sites` or the Jira project list of the dialog, when the stored access is expired or Atlassian answers 401, then AIAD refreshes once under the lock, the list loads, and no token value is in the response (REQ-097, REQ-070).
- [ ] Given a refresh that Atlassian refuses, then the card says "The Jira access ended. Connect Jira again." (REQ-097).
- [ ] Given a Jira source with an OAuth access, when the agent calls `live_lookup_jira`, then the request goes to `api.atlassian.com` under `/ex/jira/<cloudId>/`, and the lookup answers as with an API token (REQ-039).
- [ ] Given the check with the registered app, then the PR body says if Atlassian has a revoke call. With a revoke call, the provider table gets it, and the PR body says if the call accepts the refresh token and if the revoke of the first refresh token leaves the access of a second sign-in with the same account in use. When it does not, the provider table says that AIAD does not revoke on a replacement for Jira (REQ-097, REQ-095).
- [ ] Given the check with the registered app on Dev, then the PR body has the confirmed values, and no token, code or client secret is in the PR or a log (REQ-070).
- [ ] `docs/api/openapi.yaml` has the `sites` route and the `cloudId` key.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/jira tests/admin tests/sync/test_http.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-507 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
