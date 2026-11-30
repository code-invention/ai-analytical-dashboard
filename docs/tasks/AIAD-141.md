# AIAD-141: Create curated revenue, revenue forecast, project margin and unbilled hours

**Story:** AIAD-31 · **Requirement IDs:** REQ-019, REQ-053 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Financial and cost-rate data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-140, AIAD-133, AIAD-265 (placeholder: widen the MOCO scope)
**Status:** Parked 2026-11-30: blocked by MOCO scope (Management 2026-11-30). Invoices, planned billing and internal cost rates are not synced, and revenue, revenue forecast, project margin and unbilled hours are deferred (REQ-019). The task stays parked until Management widens the MOCO scope (AIAD-265). Draft PR #117 keeps the branch.
**Branch:** `feat/AIAD-141-curated-revenue-margin` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`curated.agg_invoice_monthly` and the views `v_revenue`, `v_revenue_forecast`, `v_project_margin` (Management only; uses internal cost rates) and `v_unbilled_hours`.

## Context
- Files to change or add:
  - `backend/migrations/versions/0012_curated_revenue.py`
  - `backend/tests/metrics/test_curated_revenue.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-019`, `### REQ-053`).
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
- [ ] Given a user without Management, when it queries `v_project_margin`, then it gets no margin and no cost rates (REQ-019, REQ-053).
- [ ] Given synthetic invoices and planned billing, when the views are queried, then revenue and forecast match the expected values.
- [ ] Tests: Integration tests; names contain REQ-019, REQ-053. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-019")`, or `REQ-019` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_curated_revenue.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-141 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
