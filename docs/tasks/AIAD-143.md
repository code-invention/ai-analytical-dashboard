# AIAD-143: Build the metrics screen with definition, version, status and approve action

**Story:** AIAD-32 · **Requirement IDs:** REQ-020 · **Labels:** frontend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-142, AIAD-126
**Branch:** `feat/AIAD-143-metrics-screen` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
Management users read each metric (text, version, status, approver, date) and approve a draft; Admins create a new draft version.

## Context
- Files to change or add:
  - `frontend/src/routes/metrics.tsx`, `frontend/src/features/metrics/*`
  - `frontend/src/features/metrics/metrics.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-020`).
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
- [ ] Given a draft metric, when a Management user selects "Approve", then the status shows "approved" with name and date.
- [ ] Given the screen, when axe-core runs, then no serious or critical violation (REQ-076).
- [ ] Tests: Vitest with mocked API; names contain REQ-020. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-020")`, or `REQ-020` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/metrics`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-143 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
