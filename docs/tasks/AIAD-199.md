# AIAD-199: Build the upload and mapping confirmation screens and the dataset widget source

**Story:** AIAD-58 · **Requirement IDs:** REQ-046, REQ-047, REQ-049 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — The upload path takes files that may hold personal data, and the screen decides which never-store columns are kept.
**Depends on:** AIAD-197, AIAD-180, AIAD-198 (GET /api/datasets)
**Branch:** `feat/AIAD-199-upload-mapping-ui` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
Management users upload a file, review and edit the proposed column names and types, drop columns, see never-store warnings, confirm, and pick the dataset as a widget source.

## Context
- Files to change or add:
  - `frontend/src/routes/uploads.tsx`, `frontend/src/features/uploads/*`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-046`, `### REQ-047`, `### REQ-049`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo (frames from `docs/design/ui-gap-analysis.md`): `docs/design/boards/10-admin-documents-c-d.png` (template D, Document management: upload and file list; the gap analysis names no upload frame, so this is the nearest template), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (forms and validation, table, badge, alert), `docs/design/boards/06-interaction-states.png` (loading, empty, error states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076). A status or a trend shows as text and a symbol, never by colour only. Minimum width 1280 px (ADR-015).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a too-large file, when chosen, then a clear message shows (REQ-046).
- [ ] Given a proposal, when I edit and confirm, then the mapping saves (REQ-047).
- [ ] Given a mapped dataset, when adding a widget, then it is selectable (REQ-049).
- [ ] Tests: Vitest; names contain REQ-046, REQ-047. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-046")`, or `REQ-046` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/uploads`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-199 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
