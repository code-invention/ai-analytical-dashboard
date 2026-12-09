# AIAD-229: Show comparison period change and target gap on KPI widgets

**Story:** AIAD-46 · **Requirement IDs:** REQ-034, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-148, AIAD-147, AIAD-180
**Branch:** `feat/AIAD-229-kpi-compare-target` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
KPI widgets with `compare_to` and `target` show the change against the comparison period and the gap to the target with arrows and text, not color alone; the widget editor sets both; the compiler returns the comparison value.

## Context
- Files to change or add:
  - `frontend/src/widgets/KpiTile.tsx`, widget editor; `backend/src/aiad/metrics/compiler.py` (compare_to)
  - tests in both packages
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-034`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo (frames from `docs/design/ui-gap-analysis.md`): `docs/design/boards/08-dashboard-templates-a-e.png` (template A, stat cards: value, delta, sub line; row "Widgets (KPI, chart, table)"), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (badge, forms and validation for the widget editor), `docs/design/boards/06-interaction-states.png` (loading, empty, error states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). A status or a trend shows as text and a symbol, never by colour only. Minimum width 1280 px (ADR-015).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given compare_to "previous month" and a target, when shown, then change and gap appear with symbols and text (REQ-034).
- [ ] Tests: Vitest + pytest; names contain REQ-034. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-034")`, or `REQ-034` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- KpiTile && cd ../backend && uv run pytest -q tests/metrics/test_compiler.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-229 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
