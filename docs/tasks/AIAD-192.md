# AIAD-192: Add sort, filter, group and paging to table widgets with TanStack Table

**Story:** AIAD-37 · **Requirement IDs:** REQ-025, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-148, AIAD-181
**Branch:** `feat/AIAD-192-table-widget-features` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
Table widgets sort, filter, group and page client-side for small results and through the query API for large ones, and keep the global filters; an "Export CSV" button calls the export endpoint with the current state.

## Context
- Files to change or add:
  - `frontend/src/widgets/DataTable.tsx`, `DataTable.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-025`, `### REQ-076`).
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
- [ ] Given a table, when I sort, filter, group or page, then it updates and keeps the global filters (REQ-025).
- [ ] Given only a keyboard, when I use the table controls, then all work (REQ-076).
- [ ] Tests: Vitest; names contain REQ-025. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-025")`, or `REQ-025` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- DataTable`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-192 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
