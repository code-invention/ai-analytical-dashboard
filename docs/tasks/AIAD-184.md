# AIAD-184: Ship the prebuilt Management Overview dashboard

**Story:** AIAD-41 · **Requirement IDs:** REQ-029, REQ-071 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Shows per-person data (Management-only content). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-179, AIAD-181, AIAD-152
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Revenue, revenue forecast, project margin, utilization, budget burn and unbilled hours are deferred (REQ-029 partial deferral), so the dependency on AIAD-141 is removed. The dashboard shows the KPIs in scope. The risk stays high: it shows per-person data.
**Branch:** `feat/AIAD-184-management-overview-dashboard` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
A seeded, read-only prebuilt dashboard (spec JSON in a migration or seed command) shows hours and billable ratio per person and per team, pipeline and delivery health, loaded in one batched query.

## Context
- Files to change or add:
  - `backend/src/aiad/dashboards/prebuilt/management_overview.json`, seed command
  - `frontend/src/routes/dashboards/overview.tsx`
  - `frontend/e2e/overview.spec.ts`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-029`, `### REQ-071`).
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
- [ ] Given synthetic 24-month data, when opened, then the KPIs in scope render (hours, billable ratio per person and team, pipeline, delivery health), and no widget shows a deferred metric (REQ-029).
- [ ] Given the local stack, when Playwright measures navigation start to all widgets rendered, then it records the time (target < 2 s; the formal test is the performance task, REQ-071).
- [ ] Tests: Playwright with the local stack and synthetic data; names contain REQ-029. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-029")`, or `REQ-029` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/overview.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-184 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
