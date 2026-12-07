# AIAD-368: Test each entity type of a source and explain the result in plain language (failure classes, one message list, 20 s limit)

**Story:** AIAD-355 · **Requirement IDs:** REQ-090, REQ-002, REQ-067, REQ-070 · **Labels:** backend · **Estimate:** M · **Sprint:** 2 (rank 315)
**Risk:** risk:medium — It changes the connector contract and the Admin test endpoint. Read requests only; no auth, no migration, no stored data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-349
**Branch:** `feat/AIAD-368-access-test-messages` off `development` · **Approx. changed lines:** 380
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
The access test checks that the source accepts the access and that the access can read each entity type that AIAD syncs, and it returns one result with a failure class and a plain-language message from one reviewed list.

## Context
- Today `test_connection() -> bool` in each connector (`backend/src/aiad/connectors/{moco,teamos,jira,hubspot}/connector.py`, protocol in `backend/src/aiad/sync/contract.py`) makes one request. `POST /api/admin/connectors/{source}/test` (`backend/src/aiad/admin/connectors.py`) returns `{ok, message}` with the exception class name in the text.
- Add `backend/src/aiad/sync/access_check.py`: `FailureClass = Literal["access_rejected", "permission_missing", "address_not_found", "rate_limited", "unreachable", "timeout", "not_a_database"]` and a frozen dataclass `AccessCheck(ok: bool, failure_class: FailureClass | None, entity: str | None, readable: tuple[str, ...])`.
- Replace `test_connection()` in the protocol and in the four connectors with `check_access() -> AccessCheck`. For each entity type of the source (MOCO: the entity types of the areas that are on, REQ-086; TeamOS: the search and the configured projects database when set; Jira: projects and issues; HubSpot: companies, deals, owners), send one read request with the same path that the backfill uses and the smallest page size. Update every caller and test fake (grep `test_connection`).
- Mapping: HTTP 401 → `access_rejected`; 403 on one entity → `permission_missing` with that entity; DNS failure or 404 on the base address → `address_not_found`; connection refused or TLS error → `unreachable`; `RateLimitedError` → `rate_limited`; the 20 s limit → `timeout`; a TeamOS ID that is a page → `not_a_database` (AIAD-349 adds that check; keep it).
- Add `backend/src/aiad/admin/access_messages.py`: one message per failure class, with `{source}` and `{entity}` display names, English, ASD-STE100. Examples from REQ-090: "MOCO did not accept the key. Copy the whole key again from MOCO." and "The key works, but it cannot read time entries. Use an account API key with read access." The pass sentence names what AIAD can read: "MOCO accepted the key. AIAD can read users, absences and time entries."
- `POST /{source}/test` returns `{ok, failureClass, entity, message, readable}`. The total test time is limited to 20 s (`TEST_TIMEOUT_SECONDS = 20`, a code constant; REQ-090 says "proposed"). Update `docs/api/openapi.yaml` (one schema `AccessTestResult`, reused by the connect API).
- Log one `connector_test` event with `source` and `failure_class` only (REQ-070). Design: docs/architecture.md §5.2 "Data sources page" ("Connect and test").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-090`, `### REQ-002`, `### REQ-067`, `### REQ-070`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Read requests only (REQ-002, REQ-067).
- A message never holds a secret, a source ID, a stack trace or only an HTTP status code.
- Split point: If the PR grows past 400 lines, the Jira and HubSpot `check_access()` become a second PR; MOCO and TeamOS stay in the first.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The connect API that tests unsaved access: a separate task.
- UI texts: the dialog task shows the message as is.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a fake transport per failure class (httpx `MockTransport`), when the test runs, then the result has that class and the message of that class from `access_messages.py` (REQ-090).
- [ ] Given a MOCO key that reads users but gets 403 on time entries, then `failureClass = permission_missing`, `entity = time entries`, and the message names time entries (REQ-090).
- [ ] Given a fake that answers after the limit (patch the constant to 0.1 s in the test), then the class is `timeout` and the message says that the source did not answer in time and that the Admin can try again in a few minutes (REQ-090).
- [ ] Given any result, when the test checks the message and the captured log, then the synthetic secret, the synthetic source IDs and a bare status code do not occur (REQ-090, REQ-070).
- [ ] The PR body lists the full message table for review (REQ-090 notes).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-090")`, or `REQ-090` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin tests/connectors`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-368 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
