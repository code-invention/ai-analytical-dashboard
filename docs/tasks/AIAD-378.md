# AIAD-378: Show the standard dashboards state with "Try again" on the Data sources page

**Story:** AIAD-359 · **Requirement IDs:** REQ-094, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2 (rank 330)
**Risk:** risk:low — One notice and one button that calls an existing API. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-377, AIAD-202
**Branch:** `feat/AIAD-378-standard-dashboards-state` off `development` · **Approx. changed lines:** 120
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
The Data sources page says whether the standard dashboards exist, and offers "Try again" when AIAD could not create them.

## Context
- API: `GET /api/admin/prebuilt-dashboards` and `POST /api/admin/prebuilt-dashboards/retry` (`docs/api/openapi.yaml`). Page: `frontend/src/routes/admin/data-sources.tsx`.
- Texts: `none` or `pending` → "AIAD creates the standard dashboards after the first import."; `created` → "The standard dashboards are ready: Management Overview, Capacity and Delivery." (no link: an Admin without the Management role cannot open them); `failed` → an error alert "AIAD could not create the standard dashboards." with "Try again".
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-094`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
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
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given each state, then the matching text shows; given `failed`, then "Try again" calls retry and the text changes to the pending text (REQ-094).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-094")`, or `REQ-094` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-378 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
