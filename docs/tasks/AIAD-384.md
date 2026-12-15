# AIAD-384: Connect TeamOS with Notion OAuth: start, callback with state check and encrypted token storage

**Story:** AIAD-361 · **Requirement IDs:** REQ-096, REQ-002, REQ-067, REQ-068, REQ-070 · **Labels:** backend · **Estimate:** M · **Sprint:** 3 (rank 2903)
**Risk:** risk:high — OAuth flow, token storage and refresh (auth, secrets). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-379, AIAD-380, AIAD-370
**Branch:** `feat/AIAD-384-notion-oauth-api` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin connects TeamOS by signing in to Notion. AIAD checks the `state`, exchanges the code on the server, stores the tokens encrypted for the tenant, and runs the access test.

## Context
- **Not ready until the ADR-009 amendment is approved and merged** (dependency). Follow the amendment for the storage, the refresh, the `state` store and the env var names; it wins over this brief where they differ.
- Endpoints (docs/architecture.md §5.2 "Data sources page", "Notion OAuth"): `GET /api/admin/connectors/teamos/oauth/start` (302 to Notion, read content only, single-use `state` bound to session and tenant, 10 minutes) and `GET /api/admin/connectors/teamos/oauth/callback` (rejects a missing, wrong, used, expired or foreign `state` and saves nothing; on an `error=access_denied` return it redirects to step 1 with "You stopped the Notion connection. AIAD saved nothing."; on success it stores the tokens, runs `check_access()`, writes `connector.access_saved`, and redirects to the dialog at step 2).
- A token that ends or that the workspace revokes, and that AIAD cannot refresh, gives the failure class `access_rejected` with the text that the Notion access ended and that the Admin must connect TeamOS again.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-096`, `### REQ-002`, `### REQ-067`, `### REQ-068`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The browser never receives a token (REQ-068).
- No token in a log, an audit row or a response (REQ-070).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The dialog button (its own task).
- Jira and HubSpot OAuth (REQ-097, deferred).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a callback with a wrong or reused `state`, then nothing is saved and the browser is redirected to step 1 with `oauth=failed` (ADR-009 item 6 wins; decision 2026-12-09, see the comment on AIAD-384) (REQ-096).
- [ ] Given a valid callback (fake Notion token endpoint), then the tokens are stored encrypted and the test runs (REQ-096).
- [ ] Given `error=access_denied`, then the redirect carries the stopped state and nothing is saved (REQ-096).
- [ ] Given a failed refresh, then the overview shows `sync_failed` with the ended-access message (REQ-096).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-096")`, or `REQ-096` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_notion_oauth.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-384 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.

## Follow-up items (review of PR 387)
- AIAD-468 (backend, risk:high): refresh in the connection test and the live lookup, `access_ended` from the connection test, refresh before `expires_at`.
- AIAD-469 (backend, risk:high): revocation at Notion on remove and replace, and the build-time check of ADR-009 item 8.
- AIAD-470 (external, risk:low): the three `NOTION_OAUTH_*` names in `deploy/.env.example`.
- The daily call of `app.purge_oauth_state()` comes with AIAD-208.
