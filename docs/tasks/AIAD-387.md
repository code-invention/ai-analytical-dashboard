# AIAD-387: Build the project mapping screen: link MOCO time-entry and Jira projects to AIAD projects

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2906)
**Risk:** risk:low — UI over existing confirm, reject and registry APIs. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-191
**Branch:** `feat/AIAD-387-project-mapping-screen` off `development` · **Approx. changed lines:** 350
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin links source projects (MOCO time-entry projects, OQ-46; Jira projects; TeamOS projects) to AIAD projects with the same patterns as the client mapping screen.

## Context
- Files to change or add (checked against `development` on 2026-12-09):
  - `frontend/src/routes/admin/mapping/projects.tsx` (new): the Admin-only route `/admin/mapping/projects`, as `frontend/src/routes/admin/mapping/clients.tsx` does.
  - `frontend/src/router.tsx`: add the route.
  - `frontend/src/components/shell/nav.ts`: the breadcrumb for `/admin/mapping/projects` in `crumbsFor` (the client screen has one).
  - `frontend/src/features/mapping/ProjectMapping.tsx` (new): suggestions, AIAD projects and unlinked source projects.
  - `frontend/src/features/mapping/api.ts`: project hooks over `/api/admin/registry/projects`, `/api/admin/registry/projects/unlinked-records` and `/api/admin/registry/projects/{recordId}/links`; the project suggestions (`useSuggestions` keeps only `entityType: 'client'` today).
  - `frontend/src/features/mapping/strings.ts`: the copy.
  - `frontend/src/features/mapping/ClientMapping.tsx`, `ClientDialogs.tsx`: only if a shared part moves out for reuse; the client screen must not change its behaviour.
  - `frontend/src/features/mapping/project-mapping.test.tsx` (new).
  - `frontend/src/features/data-sources/DataSources.tsx` and `frontend/src/features/data-sources/strings.ts`: a "Map projects" link next to "Map clients" in the page header.
  - `frontend/e2e/a11y.spec.ts`: the new route in the route list and its API mocks.
  - `frontend/e2e/screens/aiad-387.spec.ts` (new): screenshots and the keyboard walk; helpers `saveScreens` and `checkAxe` in `frontend/e2e/support/screens.ts`.
  - No backend or `docs/api/openapi.yaml` change: the registry API accepts `projects` already.
- Split from AIAD-191 (planning 2026-12-07). APIs: link suggestions and confirm/reject (AIAD-157), `/api/admin/registry/projects*` (AIAD-291). Reuse the layout and components of the client mapping screen.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- People mapping (its own task).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a project suggestion, when the Admin confirms it, then it leaves the list and shows as linked (REQ-017).
- [ ] Given an unlinked MOCO time-entry project, then the Admin can create an AIAD project from it or link it (REQ-017).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-017")`, or `REQ-017` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-387 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
