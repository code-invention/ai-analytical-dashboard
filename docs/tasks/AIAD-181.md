# AIAD-181: Add global date range and client filters to every dashboard

**Story:** AIAD-39 · **Requirement IDs:** REQ-027 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-179, AIAD-147
**Branch:** `feat/AIAD-181-global-date-client-filters` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
A filter bar sets date range and client for all widgets of a dashboard through one batched `POST /api/query`; a widget that cannot apply a filter shows the note "Filter does not apply".

## Context
- Files to change or add:
  - `frontend/src/features/dashboards/FilterBar.tsx`, `dashboards/useDashboardQuery.ts`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-027`).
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
- [ ] Given a date range, when set, then every widget with a date dimension applies it (REQ-027).
- [ ] Given `filter_not_applicable` from the API, when shown, then the widget displays the note in text.
- [ ] Tests: Vitest; names contain REQ-027. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-027")`, or `REQ-027` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- FilterBar`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-181 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
