# AIAD-182: Add GET /api/clients and GET /api/clients/{id}/360

**Story:** AIAD-42 · **Requirement IDs:** REQ-030, REQ-017, REQ-053 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Combines personal and financial data per client. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-152, AIAD-157, AIAD-158
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Revenue and forecast, margin, and budget burn per project are deferred (REQ-030 partial deferral), so the dependency on AIAD-141 is removed. Hours per person for a client come from MOCO time entries through the confirmed link of their MOCO project row (ID and name, AIAD-266 and AIAD-157; OQ-46 decided, Tech Lead 2026-11-30).
**Branch:** `feat/AIAD-182-client-360-api` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`), ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
The Client 360 API returns hours per person (from MOCO time entries on linked projects), open deals, Jira delivery health, a TeamOS client page summary and source links, using confirmed links only; a source without a link returns `{"status":"no_linked_record"}`.

## Context
- Files to change or add:
  - `backend/src/aiad/api/clients.py`, `backend/src/aiad/dashboards/client360.py`, `curated.v_client_360_*` views migration
  - `backend/tests/api/test_client360.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-030`, `### REQ-017`, `### REQ-053`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a client with no HubSpot link, when loaded, then the deals section says "no linked record" (REQ-030).
- [ ] Given an unconfirmed suggestion, when loaded, then its records are not included (REQ-017).
- [ ] Tests: Integration tests; names contain REQ-030. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-030")`, or `REQ-030` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/api/test_client360.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-182 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
