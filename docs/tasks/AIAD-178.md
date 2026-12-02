# AIAD-178: Add dashboards and widgets CRUD with layout save, view-only sharing and copy

**Story:** AIAD-45 · **Requirement IDs:** REQ-033, REQ-026, REQ-024 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration (`0026_dashboards`) on tenant-scoped data with row-level security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-146, AIAD-125
**Branch:** `feat/AIAD-178-dashboards-crud-share` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
`GET/POST /api/dashboards`, `GET/PUT/DELETE /api/dashboards/{id}`, `PUT /api/dashboards/{id}/layout`, `POST /api/dashboards/{id}/shares` (Management users of the same tenant, view only), `POST /api/dashboards/{id}/copy`, `POST /api/dashboards/{id}/widgets`, `PUT/DELETE /api/widgets/{id}`; every save validates the spec.

## Context
- Files to change or add:
  - `backend/src/aiad/api/dashboards.py`, `backend/src/aiad/dashboards/service.py`
  - `backend/migrations/versions/0026_dashboards.py`
  - `backend/tests/api/test_dashboards.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-033`, `### REQ-026`, `### REQ-024`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Object ownership checks (OWASP A01); add endpoints to the isolation endpoint test.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given my dashboard shared with a Management user of my tenant, when that user edits it, then AIAD returns 403; when the user opens it, then it loads (REQ-033).
- [ ] Given a share target in another tenant, when shared, then AIAD returns 422.
- [ ] Given an invalid widget spec, when saved, then 422 and nothing saved (REQ-024).
- [ ] Tests: Integration tests; names contain REQ-033. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-033")`, or `REQ-033` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_dashboards.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-178 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
