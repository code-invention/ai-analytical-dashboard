# AIAD-493: Refresh an OAuth access before it expires and more than one time in a run

**Story:** AIAD-362 · **Requirement IDs:** REQ-097, REQ-099, REQ-096, REQ-007 · **Labels:** backend · **Estimate:** M
**Risk:** risk:high — Token refresh in the read-only source client (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-491
**Branch:** `feat/AIAD-493-oauth-refresh-before-expiry` off `development` · **Approx. changed lines:** 300
**Planned:** 2026-12-17 (main session), Asana and sign-in connections, specification AIAD-511. No build task starts before the Tech Lead merges the specification PR.

## Goal
A worker run with an OAuth access does not fail because an access token ended. The source client refreshes before `expires_at`, and it can refresh more than one time in a run.

## Context
- ADR-009 Amendment 2026-12-17, item 8. This is new behaviour. Asana tokens live 1 hour and HubSpot tokens 30 minutes; a first import can run longer.
- Today: `SourceClient` in `backend/src/aiad/sync/http.py` takes `refresh_bearer` and uses it one time (`_refreshed`); a second 401 raises `SourceAccessEnded`. `backend/src/aiad/sync/factories.py` passes the refresh function. `token_values` in `sync/oauth_tokens.py` stores `expires_at` when the provider sends `expires_in`.
- Rule: before a request, the client asks the module for the token. The module refreshes under the lock when `expires_at` is less than 5 minutes away. A 401 leads to one refresh for the token that was refused. A 401 on a token that a refresh just returned ends the access.
- The clock is a parameter, so a test moves the time without a wait.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-097`, `### REQ-099`, `### REQ-096`, `### REQ-007`, and the section "Data sources page" before `### REQ-087`. Decisions: OQ-58 and OQ-59 in `docs/open-questions.md`.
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
- The connection test, the dialog lists and the agent lookup (AIAD-468).
- A change of the 429 rule or of the rate budget.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an access whose `expires_at` is less than 5 minutes away, when the client sends a request, then it refreshes first under the lock and sends the request with the new token (REQ-097, REQ-099).
- [ ] Given a run in which the provider refuses the token at two different moments, when each refresh works, then the client refreshes two times and the run goes on (REQ-007).
- [ ] Given a 401 on a token that a refresh just returned, then the run ends with `SourceAccessEnded` and the overview shows the ended-access text (REQ-096).
- [ ] Given an access without `expires_at` (Notion), then the client refreshes on a 401 only, as today (REQ-096).
- [ ] Given an API key access, then no refresh code runs and the behaviour does not change.
- [ ] Given two workers of one tenant and one source near the expiry, then one refresh call goes to the provider and both use its token.
- [ ] Given a refresh in a request, then it uses none of the 429 attempts.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-097")`), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines. Each test proves behaviour at the API, the connector contract or the database, not an internal detail.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_http.py tests/sync/test_factories.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-493 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
