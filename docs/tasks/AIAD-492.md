# AIAD-492: Shared OAuth module: start and callback routes for every provider, with PKCE

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-099, REQ-096, REQ-068, REQ-070 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — OAuth start and callback: state check, PKCE and redirects (auth). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-491
**Branch:** `feat/AIAD-492-oauth-routes-per-source` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
`GET /api/admin/connectors/{source}/oauth/start` and `…/oauth/callback` serve each provider of the table. The TeamOS paths and their behaviour do not change. The request uses PKCE for a provider that documents it. The overview says `oauthAvailable` for each source.

## Context
- ADR-009 Amendment 2026-12-17, items 4 and 5, and items 6 and 7 of the Amendment 2026-12-07 (the `state` store, the callback and the data flow).
- Today: `backend/src/aiad/admin/notion_oauth.py` has the fixed prefix `/api/admin/connectors/teamos/oauth`; `backend/src/aiad/main.py` mounts it; `backend/src/aiad/admin/connectors.py` sets `oauthAvailable` for `notion` only. New file `backend/src/aiad/admin/oauth.py` replaces `notion_oauth.py`.
- `{source}` is the name in the API path (`teamos`, `asana`, `jira`, `hubspot`). The provider table gives the stored source name. An unknown `{source}`, a provider that is not enabled (the flag of AIAD-491), or a source without its three settings, returns a 404 problem before the API reads or writes a `state`.
- Redirects: success to `/admin/data-sources?connect=<name in the API path>&step=2`; failure to `…&step=1&oauth=stopped` (the provider returns `access_denied`) or `…&step=1&oauth=failed`. No part of a redirect comes from the request.
- PKCE: migration (next free number) adds the nullable column `code_verifier bytea` to `app.oauth_state`. `start` seals the verifier with the credentials key (AAD `tenant_id:oauth_state:<source>`). The callback reads it in the `DELETE … RETURNING` that consumes the `state`.
- `frontend/nginx.conf` has one exact location for the TeamOS callback that logs the path without the query string. The callback of each source needs the same rule (`backend/tests/compliance/test_nginx_callback_log.py`). Name this in the PR body as a Tech Lead check.
- After the callback, the API saves the tokens with `kind = 'oauth'`, clears `paused` and writes the audit row with the name in the API path, as today.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-099`, `### REQ-096`, `### REQ-068`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The dialog (AIAD-494).
- The Jira site list (AIAD-507).
- A change of the `state` rules.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the Notion tests of AIAD-384, when the suite runs, then they pass with no change in their expectations (REQ-096).
- [ ] Given an enabled provider with its three settings, when an Admin opens `start`, then the answer is a 302 to the authorize URL of the provider table with the client ID, the redirect URI of the setting, the scopes, the extra parameters and a `state`; for a provider with PKCE it also has `code_challenge` and `code_challenge_method=S256` (REQ-097, REQ-099).
- [ ] Given an unknown `{source}`, a provider that is not enabled or a source without its three settings, when a user opens `start` or `callback`, then the answer is 404 and no `state` row is written or deleted, and the overview has `oauthAvailable` false for that source (REQ-097).
- [ ] Given a `state` of one source, when it comes to the callback of another source, then AIAD saves nothing and redirects to step 1 with `oauth=failed` (REQ-068).
- [ ] Given a provider with PKCE, when the callback exchanges the code, then it sends the verifier of its own sign-in. Given a `state` row without a verifier for such a provider, then AIAD saves nothing and redirects with `oauth=failed`. No log and no response holds the verifier (REQ-068, REQ-070).
- [ ] Given the overview, when a provider is enabled and has its three settings, then `oauthAvailable` of its source is true; otherwise it is false (REQ-097).
- [ ] Given the callback of each source, then the response has `Cache-Control: no-store` and `Referrer-Policy: no-referrer`, and the `web` access log holds the callback path without the query string (REQ-070).
- [ ] `docs/api/openapi.yaml` has the `{source}` routes.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py tests/admin/test_oauth_routes.py tests/compliance/test_nginx_callback_log.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-492 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
