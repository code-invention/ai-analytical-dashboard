# AIAD-370: Add the connect API: test the unsaved access and save it only after a pass

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-090, REQ-002, REQ-068, REQ-070 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 318)
**Risk:** risk:high — It handles source credentials (auth-relevant secrets, ADR-009) and decides when they are stored. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-367, AIAD-368
**Branch:** `feat/AIAD-370-connector-connect-api` off `development` · **Approx. changed lines:** 320
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
`POST /api/admin/connectors/{source}/connect` checks the form of the access, tests the unsaved access in memory and stores it (encrypted) only after the test passes. A call on a connected source replaces the access only after a pass.

## Context
- Today `PUT /api/admin/connectors/{source}/credentials` saves without a test, and `POST /{source}/test` tests only stored access (`backend/src/aiad/admin/connectors.py`). REQ-089: "AIAD keeps the access for the tenant only after the test passes."
- Body: the fields of `CredentialsBody` (`baseUrl`, `account`, `secret`). Form rules per source (the table in the "Data sources page" section of the requirements): MOCO `baseUrl` = `<name>.mocoapp.com`; Jira `baseUrl` = `<name>.atlassian.net` and `account` = an email; TeamOS and HubSpot no `baseUrl`. Use `validate_base_url` (`backend/src/aiad/sync/http.py`). A form error returns 422 with `errors: [{field, message}]` in plain language, and nothing runs.
- Refactor `_connector_setup` so that it can take credentials from the request in memory. Run `check_access()` (from the test-messages task) with the 20 s limit. On a failure, return `200 {ok: false, failureClass, entity, message, readable}` and store nothing. On a pass, call `save_credentials`, merge `baseUrl` into the connector config as `put_credentials` does today, clear the `paused` flag if it is set, write the audit row (`connector.access_saved` or `connector.access_replaced`, helper `backend/src/aiad/admin/audit.py`), and return `{ok: true, ...}`.
- `PUT /{source}/credentials` stays for the runbook until the Manage panel ships; mark it `deprecated: true` in `docs/api/openapi.yaml`. Add the new path and reuse the `AccessTestResult` schema.
- Design: docs/architecture.md §5.2 "Data sources page" ("Connect and test"); ADR-009 (`project/decisions/`) for the credential storage.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-089`, `### REQ-090`, `### REQ-002`, `### REQ-068`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The secret never goes into a response, a log line, an audit row or an exception text.
- The existing CSRF and session rules apply (REQ-068); keep the existing tests green.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- OAuth (REQ-096).
- The removal of `PUT /credentials`: the Manage API task.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a failing test, when the Admin calls connect, then no `app.connector_credential` row, no config change and no audit row exist (REQ-089).
- [ ] Given a passing test, then the credential row exists (encrypted), the config has the `baseUrl`, and one `connector.access_saved` row exists (REQ-089, REQ-002).
- [ ] Given stored access and a failing new access, then the old access stays and works; given a passing new access, then it replaces the old one and the audit row says `connector.access_replaced` (REQ-089).
- [ ] Given a MOCO address `example.com` or an empty secret, then 422 names the field and nothing runs (REQ-089).
- [ ] Given a non-Admin, then 403; given another tenant, then its rows do not change (REQ-002).
- [ ] Given the captured response, logs and audit rows, then the synthetic secret does not occur (REQ-070).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-089")`, or `REQ-089` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_connect.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-370 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
