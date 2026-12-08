# AIAD-374: Add the "Choose what to sync" and "First import" steps to the connect dialog

**Story:** AIAD-356 · **Requirement IDs:** REQ-091, REQ-092, REQ-010, REQ-086, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 323)
**Risk:** risk:medium — The selection that the Admin saves queues a reconcile that can delete data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-373, AIAD-371, AIAD-372
**Branch:** `feat/AIAD-374-connect-dialog-sync-import` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
After a passed test, the Admin chooses what to sync from lists (step 3) and starts or schedules the first import (step 4). A source with access but no first import offers "Continue setup".

## Context
- APIs: `GET /api/admin/connectors/teamos/databases`, `POST /api/admin/connectors/teamos/resolve-link`, `GET /api/admin/connectors/jira/projects` (TAL listed, `selectable: false`), `PUT /api/admin/connectors/{source}` (save), `GET /api/admin/connectors/first-import-window`, `POST /api/admin/connectors/{source}/sync` `{kind: "backfill", startNow?}`. Contracts in `docs/api/openapi.yaml`.
- Step 3: TeamOS list by title with parent title, a search field when more than 10 databases, an empty state with the Notion sharing help and "Refresh", and a "Paste a Notion link" field that shows the resolved title for confirmation; Jira project list with TAL disabled and its reason, "Next" needs one project; MOCO and HubSpot say that there is nothing to choose and what AIAD imports (no MOCO area control, REQ-086).
- A reusable "removal warning" component: when a saved selection changes so that the reconcile removes data, it says which data AIAD removes and saves only after a confirmation (REQ-091, last criterion). The Manage panel reuses it.
- Step 4 (OQ-51 a): inside business hours it says "The first import starts today at 18:00 (Europe/Berlin), after business hours." with "Start now" and "Finish"; outside it says that the import starts now, without "Start now". "Start now" first says that the import uses part of the request limit of the source and that other tools that use the source can become slower, and starts only after a confirmation. An import that is already scheduled or running shows that state and queues nothing.
- Card: a source with access whose first import is `none` shows "Continue setup", which opens the dialog at the first open step (step 3 when TeamOS or Jira has no selection, else step 4). After close the card shows the planned time or "First import running".
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-091`, `### REQ-092`, `### REQ-010`, `### REQ-086`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No technical ID shows to the Admin, except inside the pasted link field.
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- "Manage" and "Change what to sync" from the card (Manage panel task).
- The import result line (Review clients task).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given 12 TeamOS databases, then the search filters by title; given none, then the help and "Refresh" show (REQ-091).
- [ ] Given a pasted page link, then the API message shows and nothing is saved (REQ-091).
- [ ] Given the Jira list, then TAL cannot be selected and "Next" needs one project (REQ-091, REQ-010).
- [ ] Given MOCO, then step 3 says that AIAD imports users, absences and time entries and shows no area control (REQ-091, REQ-086).
- [ ] Given a mocked window inside business hours, then step 4 says 18:00 and offers "Start now" and "Finish"; "Start now" needs a confirmation (REQ-092).
- [ ] Given access and no first import, then the card offers "Continue setup" and the dialog opens at the first open step (REQ-089).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-091")`, or `REQ-091` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-374 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
