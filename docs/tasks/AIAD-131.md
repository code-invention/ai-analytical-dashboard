# AIAD-131: Store source credentials encrypted and add the Admin credential and test-connection API

**Story:** AIAD-14 · **Requirement IDs:** REQ-002, REQ-070 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Secrets handling. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-130, AIAD-125
**Branch:** `feat/AIAD-131-connector-credentials-api` off `development`
**ADRs:** ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
`PUT /api/admin/connectors/{source}/credentials` stores credentials AES-256-GCM encrypted with `CREDENTIALS_ENCRYPTION_KEY` in `app.connector_credential` for the active tenant only; `POST /api/admin/connectors/{source}/test` runs `test_connection()`; `GET /api/admin/connectors` never returns a secret.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/connectors.py`, `backend/src/aiad/sync/credentials.py`
  - `backend/migrations/versions/0009_connector_credential.py`
  - `backend/tests/admin/test_credentials.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-002`, `### REQ-070`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Add the key format to the `CREDENTIALS_ENCRYPTION_KEY` comment in `deploy/.env.example` (PR #35 review; `deploy/` is `risk:high`).
- Key format (agreed with IT Operations in AIAD-112, 2026-11-16): `CREDENTIALS_ENCRYPTION_KEY` is 32 random bytes, standard base64 with padding (44 characters, for example from `openssl rand -base64 32`). The app decodes it at start-up and refuses to start when it is not exactly 32 bytes.
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Error messages never contain the secret.
- Admin role only (guards task).
- Add data endpoint checks to `tests/isolation/test_endpoints.py`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an Admin of tenant A saves credentials, when an Admin of tenant B lists connectors, then B sees none of A's (REQ-002).
- [ ] Given saved credentials, when any API returns the connector, then the secret value is absent (REQ-002, REQ-070).
- [ ] Given a failing test connection, when the result returns, then it shows a clear error without the secret.
- [ ] Tests: Integration tests; names contain REQ-002, REQ-070. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-002")`, or `REQ-002` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_credentials.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-131 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
