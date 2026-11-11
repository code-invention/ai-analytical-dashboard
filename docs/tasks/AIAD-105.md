# AIAD-105: Scaffold the React frontend with the app shell and English UI

**Story:** AIAD-95 · **Requirement IDs:** REQ-083, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Adds the Dockerfile for the image that runs on Production; ADR-010 requires the Tech Lead to review Dockerfile changes by hand (PR #6 review).
**Depends on:** none
**Branch:** `chore/AIAD-105-frontend-scaffold-shell` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-012 (`project/decisions/adr-012-widget-spec-and-charting.md`)

## Goal
A Vite + React + TypeScript app with TanStack Router and Query, shadcn/ui (Tailwind), an accessible app shell (header, navigation, main landmark, visible focus), English strings, a min width of 1280 px, and Vitest + Playwright set up for Chromium and Firefox.

## Context
- Files to change or add:
  - `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/eslint.config.js`
  - `frontend/src/main.tsx`, `frontend/src/routes/__root.tsx` (shell), `frontend/src/routes/index.tsx`
  - `frontend/playwright.config.ts` (projects chromium, firefox; Edge uses Chromium)
  - `frontend/e2e/shell.spec.ts`, `frontend/src/**/*.test.tsx`
  - `frontend/Dockerfile` (build stage on Node 22, runtime nginx; nginx config comes in the walking-skeleton task)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-083`, `### REQ-076`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Node 22 LTS for the build only.
- No GPL-3.0/AGPL-3.0/SSPL dependencies.
- All UI text in English (REQ-083).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Dashboards, widgets, auth screens.

## Done when
- [ ] Given the app shell, when axe-core runs on it, then it reports no serious or critical violation.
- [ ] Given only a keyboard, when a user tabs through the shell, then every control gets a visible focus.
- [ ] Tests: Vitest component test for the shell; Playwright `shell.spec.ts` with `@axe-core/playwright` in both browser projects. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-083")`, or `REQ-083` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm ci && npm run lint && npm test && npx playwright test e2e/shell.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-105 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
