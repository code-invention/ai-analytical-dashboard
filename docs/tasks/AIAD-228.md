# AIAD-228: Show at-risk flags with rule texts and the thresholds settings screen

**Story:** AIAD-44 · **Requirement IDs:** REQ-032, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-227, AIAD-184, AIAD-183
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. Margin targets are deferred with the margin rule (REQ-032); the settings screen edits the Jira rule thresholds only.
**Branch:** `feat/AIAD-228-at-risk-flags-settings` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
The Management Overview and Client 360 show an "At risk" badge with the triggered rules in text; a settings screen edits the thresholds (margin targets are deferred).

## Context
- Files to change or add:
  - `frontend/src/features/risk/*`, `frontend/src/routes/settings/risk.tsx`
  - tests next to the components
- **Client 360 fixed thresholds (Tech Lead decision 2026-12-04, relayed by the Orchestrator).** AIAD-318 shows an "at risk" word in the Client 360 delivery health stat card. It uses the fixed REQ-032 Jira thresholds in the frontend (more than 20% of issues overdue, or sprint completion below 70%; `frontend/src/features/client360/Client360View.tsx`). These fixed values are accepted until this story (AIAD-44) makes the thresholds configurable. This task replaces the fixed values with the thresholds API of AIAD-227 (server side), so that a changed threshold also changes the Client 360 word. See `docs/plan.md` §13, answer 7.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-032`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo (frames from `docs/design/ui-gap-analysis.md`): `docs/design/boards/08-dashboard-templates-a-e.png` (template A, for the badge on the Management Overview and Client 360), `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform settings, for the thresholds screen; row "Admin screens"), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (badge: status dot and word; forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). A status or a trend shows as text and a symbol, never by colour only. Minimum width 1280 px (ADR-015).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a flagged project, when shown, then the badge names the rules in text (REQ-032).
- [ ] Given a changed Jira rule threshold, when Client 360 opens, then the "at risk" word in the delivery health stat card uses the thresholds from `GET /api/settings/risk-thresholds` (or the flags of `GET /api/projects/at-risk`), not fixed values in the frontend (REQ-032).
- [ ] Tests: Vitest; names contain REQ-032. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-032")`, or `REQ-032` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/risk`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-228 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
