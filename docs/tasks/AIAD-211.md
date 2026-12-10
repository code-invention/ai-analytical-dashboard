# AIAD-211: Add the tenant onboarding checklist that blocks real connections until complete

**Story:** AIAD-97 · **Requirement IDs:** REQ-085, REQ-051, REQ-066, REQ-088 · **Labels:** backend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Gate for real personal data of a new tenant. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-131, AIAD-135, AIAD-169, AIAD-120, AIAD-201, AIAD-370, AIAD-375, AIAD-377
**Branch:** `feat/AIAD-211-tenant-onboarding-checklist` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`)

## Goal
`GET/PUT /api/admin/onboarding-checklist` (named contact, connected sources list, Entra groups mapped, excluded-pages list); while incomplete, saving credentials or enabling a connector for that tenant returns 409; completing it sets the tenant status `live`; onboarding needs configuration only.

## Context
- Files to change or add:
  - `backend/src/aiad/admin/onboarding.py`
  - `backend/migrations/versions/<NNNN>_onboarding_checklist.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/tests/admin/test_onboarding.py`
  - `docs/runbook/onboarding.md` (configuration steps)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-085`, `### REQ-051`, `### REQ-066`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.
- **Scope change (planner 2026-12-07, REQ-085 changed by the Tech Lead on 2026-12-07):** the checklist response also lists the data steps "Connect the sources", "Run the first import", "Review clients" and "Standard dashboards", each `done` or `open`, from `GET /api/admin/connectors` (AIAD-201), `GET /api/admin/registry/clients/review` (AIAD-375) and `GET /api/admin/prebuilt-dashboards` (AIAD-377). The data steps block nothing. The configuration items still block: while one is open, `POST /api/admin/connectors/{source}/connect` (AIAD-370) and `PUT .../credentials` answer 409.
- **Live tenant:** the migration that adds the checklist sets every tenant that has stored access (a `connector_credential` row) at migration time to `live`, with a completed checklist row, so the tenant that is already live keeps its connections. A bare `connector` row is not enough: it holds no access, and REQ-051 says a tenant holds no real data before onboarding. A backfilled tenant has `complete: false` until its Admin fills in the four items. No tenant name in the migration.
- Decision (Tech Lead 2026-12-07 via main session: Q6 a): AIAD-211 and AIAD-212 stay in sprint 3. Only the first tenant is live, the onboarding of the other tenants has no date (OQ-44), and sprint 2 has no token budget left for them. The Data sources page ships first without the checklist block; this task and AIAD-212 add it.

## Constraints
- Alembic revision: use the next free revision; `/sprint` gives the number in the delegation message. The head on `development` is 0045 on 2026-12-09. At rebase, set `down_revision` to the current head on `development`; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a missing checklist item, when an Admin saves credentials for that tenant, then 409 (REQ-085).
- [ ] Given a complete checklist, when the tenant onboards, then no code change or release is needed.
- [ ] Given the new tenant, when the isolation suite runs, then it includes the tenant and finds no foreign row (REQ-066).
- [ ] Given a tenant with connected sources and no finished import, then "Connect the sources" is `done` and "Run the first import" is `open`; the data steps never cause a 409 (REQ-085).
- [ ] Given a tenant with a credential row before the migration, then it is `live` after the migration, its checklist shows `complete: false` until its Admin fills the four items, and connect works (REQ-085).
- [ ] Tests: Integration tests; names contain REQ-085. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-085")`, or `REQ-085` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_onboarding.py tests/isolation`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-211 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
