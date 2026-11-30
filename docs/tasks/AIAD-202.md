# AIAD-202: Build the Admin connectors screen: credentials, test, Jira projects, filters and sync overview

**Story:** AIAD-70 · **Requirement IDs:** REQ-002, REQ-010, REQ-058, REQ-007 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3
**Risk:** risk:medium — Credential entry UI.
**Depends on:** AIAD-201, AIAD-155, AIAD-131
**Scope note (MOCO scope, Management 2026-11-30):** The screen does not show or edit the MOCO area config (REQ-086, OQ-47a decided, Tech Lead 2026-11-30).
**Branch:** `feat/AIAD-202-admin-connectors-sync-screen` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
Admins enter credentials (write-only fields), test the connection, select Jira projects (TAL disabled), set filters, start a backfill, and see the sync overview with run history.

## Context
- Files to change or add:
  - `frontend/src/routes/admin/connectors.tsx`, `frontend/src/features/admin/connectors/*`
  - tests next to the components
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-002`, `### REQ-010`, `### REQ-058`, `### REQ-007`).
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
- [ ] Given saved credentials, when the screen reloads, then the secret field is empty with "saved" text (REQ-002).
- [ ] Given the Jira list, when shown, then TAL cannot be selected (REQ-010).
- [ ] Given a failing connector, when shown, then the error text is visible (REQ-058).
- [ ] Tests: Vitest; names contain REQ-002, REQ-010, REQ-058. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-002")`, or `REQ-002` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/admin/connectors`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-202 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
