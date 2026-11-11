# AIAD-179: Build the dashboard grid with drag, resize and keyboard move and resize controls

**Story:** AIAD-38 · **Requirement IDs:** REQ-026, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-178, AIAD-148
**Branch:** `feat/AIAD-179-dashboard-grid-keyboard` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
react-grid-layout renders the dashboard; editors drag and resize widgets; each widget has keyboard controls (move up/down/left/right, grow, shrink) with visible focus and announcements; the layout saves through `PUT /api/dashboards/{id}/layout`.

## Context
- Files to change or add:
  - `frontend/src/features/dashboards/DashboardGrid.tsx`, `dashboards/WidgetFrame.tsx`
  - tests next to the components; `frontend/e2e/grid.spec.ts`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-026`, `### REQ-076`).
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
- [ ] Given only a keyboard, when a user moves and resizes a widget, then the saved layout equals the mouse result (REQ-026).
- [ ] Given a shared (view-only) dashboard, when opened, then no move or resize control is shown.
- [ ] Tests: Vitest + Playwright keyboard test; names contain REQ-026, REQ-076. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-026")`, or `REQ-026` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/dashboards && npx playwright test e2e/grid.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-179 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
