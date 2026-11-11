# AIAD-223: Write the user guide for Management users and Admins

**Story:** AIAD-77 · **Requirement IDs:** REQ-065 · **Labels:** docs · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-199, AIAD-177, AIAD-206
**Branch:** `docs/AIAD-223-user-guide` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`)

## Goal
`docs/user-guide.md` explains dashboards, filters, drill-down, Client 360, chat and sources, AI widget approval, uploads, metric approval, and the Admin screens.

## Context
- Files to change or add:
  - `docs/user-guide.md`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-065`).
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
- [ ] Given the guide, when a Management user follows it on Staging, then each described function exists (REQ-065).
- [ ] Tests: Docs review. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-065")`, or `REQ-065` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `test -f docs/user-guide.md`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-223 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
