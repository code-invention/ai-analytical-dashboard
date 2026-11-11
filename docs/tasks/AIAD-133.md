# AIAD-133: Sync MOCO clients, projects, tasks, budgets, invoices, planned billing and internal cost rates

**Story:** AIAD-15 · **Requirement IDs:** REQ-003, REQ-053 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Personal and financial data (cost rates). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-132
**Branch:** `feat/AIAD-133-moco-projects-finance` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
The MOCO connector adds clients, projects, tasks, budgets, invoices, planned billing and internal cost rates, mapped into `core`, with backfill and incremental.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/moco/connector.py`, `moco/mapping.py`
  - `backend/tests/connectors/moco/test_projects_finance.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-003`, `### REQ-053`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Internal cost rates go only to `core.internal_cost_rate` (Management-only policy, REQ-053).
- No contact details (fetched live, REQ-039).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given synthetic MOCO data, when the sync runs, then every listed entity is in `core` with the tenant's ID.
- [ ] Given an Admin-only context, when it reads `core.internal_cost_rate`, then 0 rows return (REQ-053).
- [ ] Tests: Integration tests; names contain REQ-003. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-003")`, or `REQ-003` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/moco/test_projects_finance.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-133 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
