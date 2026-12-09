# AIAD-382: Build the Manage panel of a data source: runs, last error and the actions

**Story:** AIAD-360 · **Requirement IDs:** REQ-095, REQ-058, REQ-091, REQ-009, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2902)
**Risk:** risk:high (raised from risk:medium in the PR #331 review; the label is risk:high) — UI for credential replacement and removal. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-381, AIAD-374, AIAD-201, AIAD-352
**Branch:** `feat/AIAD-382-manage-panel` off `development` · **Approx. changed lines:** 390
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
"Manage" on a "Connected" or "Sync failed" card shows the status, the last successful sync, the recent runs, the last error and the actions "Test again", "Replace access", "Change what to sync", "Pause sync" or "Resume sync", and "Remove access".

## Context
- Files to change or add (checked against `development` on 2026-12-09):
  - `frontend/src/features/data-sources/ManagePanel.tsx` (new): the panel with the status, the last successful sync, the recent runs, the last error, the actions and "Confirm the cleanup".
  - `frontend/src/features/data-sources/manage.ts` (new): the calls to the sync runs, test, connect, pause, resume, remove access and reconcile APIs. `connect.ts` and `sync.ts` show the pattern.
  - `frontend/src/features/data-sources/manage-strings.ts` (new): the copy of the panel, as `connect-strings.ts` and `sync-strings.ts` do.
  - `frontend/src/features/data-sources/manage-panel.test.tsx` (new).
  - `frontend/src/features/data-sources/DataSources.tsx`: open the panel from the `onManage` handler of `SourceCard`.
  - `frontend/src/features/data-sources/SourceCard.tsx` and `strings.ts`: only if the card states need a change ("Sync paused" exists already; `Connector.paused` is in `api.ts`).
  - `frontend/src/features/data-sources/ConnectDialog.tsx`: reuse it for "Replace access"; change it only if the replace mode needs it.
  - `frontend/src/features/data-sources/JiraChoice.tsx` and `sync-import.test.tsx`: remove a saved Jira project that the list no longer returns, behind `RemovalWarning` (`StepParts.tsx`, reuse without a change).
  - `frontend/src/features/data-sources/data-sources.test.tsx`: the card and panel flow.
  - `frontend/e2e/a11y.spec.ts`: the open panel in the axe-core suite.
  - `frontend/e2e/screens/aiad-382.spec.ts` (new): screenshots and the keyboard walk; helpers `saveScreens` and `checkAxe` in `frontend/e2e/support/screens.ts`.
  - No route and no nav change: the panel opens on `/admin/data-sources`. No backend or `docs/api/openapi.yaml` change: AIAD-381 adds the pause, resume and remove-access API and its contract.
- APIs: `GET /api/admin/sync-runs?source=&limit=`, `POST /{source}/test`, `POST /{source}/connect` (replace), `PUT /{source}` with the removal warning component of the steps 3 and 4 task, `POST /{source}/pause`, `POST /{source}/resume`, `DELETE /{source}/credentials`.
- A panel or dialog from board 10 template C. "Remove access" shows the plain warning that the data stays (OQ-53 a). No MOCO area control (REQ-086).
- "Confirm the cleanup" (Tech Lead 2026-12-07 via main session: Q4 a, REQ-095): when the newest reconcile of the source was stopped by the mass-delete guard (`GET /api/admin/connectors/{source}/reconcile/stopped`, AIAD-352), Manage shows the plain cause, the number of records per entity type that the cleanup removes, and the button "Confirm the cleanup". After a confirmation it calls `POST /api/admin/connectors/{source}/reconcile/confirm` with the run ID.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-095`, `### REQ-058`, `### REQ-091`, `### REQ-009`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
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
- [ ] Given a connected source, then "Manage" shows the runs and the last error (REQ-095, REQ-058).
- [ ] Given "Replace access" with a failing key, then the old access stays and the message shows (REQ-095).
- [ ] Given "Pause sync", then the card says "Sync paused" and stays "Connected" (REQ-095).
- [ ] Given "Remove access", then the warning says that the data stays and the card shows "Not connected" after the confirmation (REQ-095).
- [ ] Given "Change what to sync" for Jira and a saved project that the Jira list no longer returns (archived or not readable), then the step names that project and lets the Admin remove it, behind the `RemovalWarning` confirmation; without that choice the save keeps it (REQ-091). Today `JiraChoice.tsx` (AIAD-374) always keeps such keys in the PUT, so the Admin cannot remove them. Added 2026-12-09 from the main-session review of PR #315.
- [ ] Given a stopped reconcile, then Manage shows the counts per entity type and "Confirm the cleanup"; after the confirmation the confirm API is called once with the run ID (REQ-095, REQ-009).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-095")`, or `REQ-095` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-382 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
