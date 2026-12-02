# AIAD-191: Build the client/project mapping screen and the people mapping screen

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-018 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-157, AIAD-139, AIAD-291 (registry endpoints: the mapping screen must include the "create AIAD record" actions: create by name, create from an unlinked source record, rename, delete)
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. MOCO appears on the mapping screen only as project rows with ID and name from time entries; there are no MOCO clients (REQ-017 partial deferral, OQ-46 decided, Tech Lead 2026-11-30: the mapping screen may use the project ID and name from time entries).
**Branch:** `feat/AIAD-191-mapping-screens` off `development`
**ADRs:** ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
Admins see suggestions with reason and confidence, confirm or reject them, link several records of one source to a client, and see unmatched people with a manual override form.

## Context
- Files to change or add:
  - `frontend/src/routes/admin/mapping.tsx`, `frontend/src/routes/admin/people.tsx`, `frontend/src/features/mapping/*`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-017`, `### REQ-018`).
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
- [ ] Given a suggestion, when the Admin confirms it, then it leaves the list and shows as linked (REQ-017).
- [ ] Given an unmatched person, when the Admin sets identities, then the person leaves the unmatched list (REQ-018).
- [ ] Keyboard only: all actions work with visible focus (REQ-076).
- [ ] Tests: Vitest with mocked API; names contain REQ-017, REQ-018. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-017")`, or `REQ-017` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-191 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
