# AIAD-195: Add the drill-down panel and client links to Client 360

**Story:** AIAD-40 · **Requirement IDs:** REQ-028 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-194, AIAD-192
**Branch:** `feat/AIAD-195-drilldown-panel` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
Selecting a KPI, bar or table value opens a side panel with the records; client names in widgets and records link to `/clients/{id}`.

## Context
- Files to change or add:
  - `frontend/src/features/dashboards/DrilldownPanel.tsx`, `DrilldownPanel.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-028`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo (frames from `docs/design/ui-gap-analysis.md`): `docs/design/boards/08-dashboard-templates-a-e.png` (template A, table card; rows "Dashboard detail and grid" and "Client 360"), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, card, badge), `docs/design/boards/06-interaction-states.png` (loading, empty, error states). The gap analysis names no frame for a side panel: build the panel from the dialog and card patterns of board 05 and say so in the PR body. Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). A status or a trend shows as text and a symbol, never by colour only. Minimum width 1280 px (ADR-015).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a bar, when selected (mouse or keyboard), then the panel shows its records (REQ-028).
- [ ] Given a client name, when selected, then Client 360 opens.
- [ ] Tests: Vitest; names contain REQ-028. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-028")`, or `REQ-028` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- DrilldownPanel`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-195 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
