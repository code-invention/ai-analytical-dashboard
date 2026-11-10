# AIAD-148: Build the WidgetRenderer for KPI, line, bar and table with accessible charts

**Story:** AIAD-36 · **Requirement IDs:** REQ-024, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-146, AIAD-105
**Branch:** `feat/AIAD-148-widget-renderer` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
One React `WidgetRenderer` takes a spec and query result and renders a KPI tile, an ECharts line or bar chart (`aria` option, decal patterns, accessible name) or a basic table, each with a "show as table" alternative; the same component serves dashboards and the chat.

## Context
- Files to change or add:
  - `frontend/src/widgets/WidgetRenderer.tsx`, `widgets/KpiTile.tsx`, `widgets/EChart.tsx`, `widgets/BasicTable.tsx`
  - `frontend/src/widgets/*.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-024`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- ECharts (Apache-2.0) only; lazy-load it.
- Information never by color alone (REQ-076).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the same spec and data, when rendered in a dashboard cell and in a chat message container, then the output is the same (REQ-024).
- [ ] Given a chart, when axe-core runs, then no serious or critical violation (REQ-076).
- [ ] Tests: Vitest + Testing Library snapshot of both containers; axe check; names contain REQ-024, REQ-076. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-024")`, or `REQ-024` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/widgets`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-148 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
