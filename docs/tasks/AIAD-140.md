# AIAD-140: Create curated utilization, billable ratio and budget burn with agg_hours_daily

**Story:** AIAD-31 · **Requirement IDs:** REQ-019, REQ-066, REQ-071 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Migration of views over personal data. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-117, AIAD-129
**Branch:** `feat/AIAD-140-curated-utilization-burn` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`curated.agg_hours_daily` (RLS, refreshed by the worker after each sync through an outbox event) and the views `v_utilization`, `v_billable_ratio`, `v_budget_burn` per period and per person, team, client and project, owned by `aiad_curated_owner`, SELECT-only for `aiad_app` and `aiad_ai`.

## Context
- Files to change or add:
  - `backend/migrations/versions/0011_curated_hours.py`
  - `backend/src/aiad/metrics/refresh.py`
  - `backend/tests/metrics/test_curated_hours.py`
- Interfaces to use or respect:
  - Metric definitions: PRD §4.3 table and Appendix B; open details OQ-07 as "draft definition".
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-019`, `### REQ-066`, `### REQ-071`).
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
- [ ] Given synthetic data with known hours, when the views are queried, then utilization and billable ratio match hand-calculated values per person and team (REQ-019).
- [ ] Given `aiad_app` or `aiad_ai`, when it tries INSERT, UPDATE or DELETE in `curated`, then Postgres rejects it.
- [ ] Tests: Integration tests with fixed synthetic numbers; names contain REQ-019. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-019")`, or `REQ-019` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/metrics/test_curated_hours.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-140 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
