# AIAD-388: Build the people mapping screen: unmatched people and the manual override

**Story:** AIAD-30 · **Requirement IDs:** REQ-018, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2907)
**Risk:** risk:high — the screen shows person names and emails (PII) and calls the manual identity override (AIAD-139), which moves records between people. The reviewer raised the risk in PR #343. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-191
**Branch:** `feat/AIAD-388-people-mapping-screen` off `development` · **Approx. changed lines:** 330
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
An Admin sees the unmatched people and sets their identities by hand.

## Context
- Files to change or add (checked against `development` on 2026-12-09):
  - `frontend/src/routes/admin/mapping/people.tsx` (new): the Admin-only route `/admin/mapping/people`, as `frontend/src/routes/admin/mapping/clients.tsx` does.
  - `frontend/src/router.tsx`: add the route.
  - `frontend/src/components/shell/nav.ts`: the breadcrumb for `/admin/mapping/people` in `crumbsFor`.
  - `frontend/src/features/mapping/PeopleMapping.tsx` (new): the unmatched people and the identity override.
  - `frontend/src/features/mapping/people-api.ts` (new): hooks over `GET /api/admin/people/unmatched` and `PUT /api/admin/people/{personId}/identities`. A separate file keeps AIAD-387 (`api.ts`) out of the way.
  - `frontend/src/features/mapping/strings.ts`: the copy.
  - `frontend/src/features/mapping/people-mapping.test.tsx` (new).
  - `frontend/src/features/data-sources/DataSources.tsx` and `frontend/src/features/data-sources/strings.ts`: a "Map people" link next to "Map clients" in the page header.
  - `frontend/e2e/a11y.spec.ts`: the new route in the route list and its API mocks.
  - `frontend/e2e/screens/aiad-388.spec.ts` (new): screenshots and the keyboard walk; helpers `saveScreens` and `checkAxe` in `frontend/e2e/support/screens.ts`.
  - No backend or `docs/api/openapi.yaml` change: the API in `backend/src/aiad/admin/people.py` and its contract exist.
- Split from AIAD-191 (planning 2026-12-07). API: `backend/src/aiad/admin/people.py` (AIAD-139). Reuse the layout of the client mapping screen.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-018`, `### REQ-076`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Person names show to an Admin only where REQ-018 allows it.
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an unmatched person, when the Admin sets identities, then the person leaves the unmatched list (REQ-018).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-018")`, or `REQ-018` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-388 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
