# AIAD-211: Add the tenant onboarding checklist that blocks real connections until complete

**Story:** AIAD-97 · **Requirement IDs:** REQ-085, REQ-051, REQ-066 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Gate for real personal data of a new tenant. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-131, AIAD-135, AIAD-169, AIAD-120
**Branch:** `feat/AIAD-211-tenant-onboarding-checklist` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`)

## Goal
`GET/PUT /api/admin/onboarding-checklist` (named contact, connected sources list, Entra groups mapped, excluded-pages list); while incomplete, saving credentials or enabling a connector for that tenant returns 409; completing it sets the tenant status `live`; onboarding needs configuration only.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/onboarding.py`
  - `backend/migrations/versions/0029_onboarding_checklist.py`
  - `backend/tests/admin/test_onboarding.py`
  - `docs/runbook/onboarding.md` (configuration steps)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-085`, `### REQ-051`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a missing checklist item, when an Admin saves credentials for that tenant, then 409 (REQ-085).
- [ ] Given a complete checklist, when the tenant onboards, then no code change or release is needed.
- [ ] Given the new tenant, when the isolation suite runs, then it includes the tenant and finds no foreign row (REQ-066).
- [ ] Tests: Integration tests; names contain REQ-085. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-085")`, or `REQ-085` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_onboarding.py tests/isolation`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-211 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
