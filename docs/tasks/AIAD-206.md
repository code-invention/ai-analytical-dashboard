# AIAD-206: Build the Admin audit log, AI usage and AI caps screens

**Story:** AIAD-68 · **Requirement IDs:** REQ-056, REQ-059, REQ-060 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Shows audit content.
**Depends on:** AIAD-204, AIAD-205, AIAD-169
**Branch:** `feat/AIAD-206-admin-audit-usage-caps-screens` off `development`
**ADRs:** ADR-004 (`project/decisions/adr-004-authentication-and-authorization.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
Admins filter the audit log by user, date and tool, open an entry (content per role), see tokens and cost per day and month with the share of the cap and the 80% warning, and save token and cost caps.

## Context
- Files to change or add:
  - `frontend/src/routes/admin/audit.tsx`, `admin/ai-usage.tsx`, `frontend/src/features/admin/ai/*`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-056`, `### REQ-059`, `### REQ-060`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo (frames from `docs/design/ui-gap-analysis.md`): `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform: filter chips, compact table with status badges, pagination; row "Admin screens"), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (badge, alert, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). A status or a trend shows as text and a symbol, never by colour only. Minimum width 1280 px (ADR-015).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given filters, when applied, then the list updates (REQ-056).
- [ ] Given usage at 85%, when shown, then a text warning appears (REQ-059, REQ-060).
- [ ] Given new caps, when saved, then the screen shows them (REQ-060).
- [ ] Tests: Vitest; names contain REQ-056, REQ-059, REQ-060. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-056")`, or `REQ-056` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/admin/ai`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-206 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
