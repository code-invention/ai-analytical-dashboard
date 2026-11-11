# AIAD-183: Build the Client 360 page

**Story:** AIAD-42 · **Requirement IDs:** REQ-030, REQ-071, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-182, AIAD-148
**Branch:** `feat/AIAD-183-client-360-page` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
The page `/clients/{id}` shows all Client 360 sections with the `WidgetRenderer`, "no linked record" notes and links to the source records.

## Context
- Files to change or add:
  - `frontend/src/routes/clients/$id.tsx`, `frontend/src/features/client360/*`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-030`, `### REQ-071`, `### REQ-076`).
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
- [ ] Given a client, when opened, then every section renders or says "no linked record" (REQ-030).
- [ ] Given the page, when axe-core runs, then no serious or critical violation.
- [ ] Tests: Vitest; names contain REQ-030. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-030")`, or `REQ-030` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/client360`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-183 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
