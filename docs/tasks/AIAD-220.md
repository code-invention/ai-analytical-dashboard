# AIAD-220: Run the manual keyboard and 200% zoom check on every page before Gate 4

**Story:** AIAD-88 · **Requirement IDs:** REQ-076, REQ-083 · **Labels:** qa · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-187, AIAD-199, AIAD-206
**Branch:** `test/AIAD-220-manual-keyboard-zoom-check` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`)

## Goal
A tester uses every function with the keyboard only (chat, approvals, grid layout, uploads, admin) and checks every page at 200% text size on Chrome, Edge and Firefox; findings become bugs.

## Context
- Files to change or add:
  - `docs/qa/accessibility-check.md` (checklist and results)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-076`, `### REQ-083`).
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
- [ ] Every page passes or has a filed bug with severity (REQ-076).
- [ ] The checklist records the WCAG 1.4.10 Reflow exception (ADR-015), so the Gate 4 pack lists it.
- [ ] Tests: Manual check recorded in the checklist; axe suite stays green. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-076")`, or `REQ-076` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/a11y.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-220 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
