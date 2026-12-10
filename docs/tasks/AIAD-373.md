# AIAD-373: Build the connect dialog: access and test steps for the API key path

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-090, REQ-076, REQ-002 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 322)
**Risk:** risk:medium — Credential entry UI. The secret goes to the API once and never back. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-369, AIAD-370, AIAD-202
**Branch:** `feat/AIAD-373-connect-dialog` off `development` (PR #308; it replaces the closed PR #303 and its deleted branch `feat/AIAD-373-connect-dialog-access-test`) · **Approx. changed lines:** 390
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
"Connect" on a "Not connected" card opens a four-step dialog. Steps 1 (Access) and 2 (Test) work for MOCO, TeamOS, Jira and HubSpot with an API key, and the Admin needs no console and no IT Operations.

## Context
- Page and cards: `frontend/src/routes/admin/data-sources.tsx` and `frontend/src/features/data-sources/` (AIAD-202). A card shows "Connect" only when the page passes a handler; this task passes it.
- Components: `frontend/src/components/ui/dialog.tsx`, `stepper.tsx`, `toast.tsx`. API: `POST /api/admin/connectors/{source}/connect` → `AccessTestResult` (`docs/api/openapi.yaml`).
- Step 1 fields per source (requirements table "Access and choices per source"): label, a short help text that says where the value is in the source app, and an example (`example.mocoapp.com`, `example.atlassian.net`). The MOCO help text recommends an account API key with read-only access; the Jira and HubSpot help texts tell the Admin to use the AIAD service user (OQ-52 a). Secret fields: masked, paste allowed, `autocomplete="new-password"` (no browser fills a stored password into the field, and browsers respect this value best for "do not autofill"; decision AIAD-435), a "Show" toggle button with `aria-pressed`.
- Client checks (required fields, MOCO and Jira address form, email) and server 422 `errors[]` show next to the field; the dialog stays on step 1.
- "Next" calls connect (step 2 shows "Testing the access…" with `aria-busy`). Pass: the pass sentence and what AIAD can read; the next step comes from the steps 3 and 4 task, so until it ships the dialog offers "Close" after a pass. Fail: the message, "Back" (to change the access) and "Test again".
- Escape and close ask for a confirmation when step 1 has unsaved values. The focus moves to the heading of each new step and goes back to the card button on close.
- Design: docs/architecture.md §5.2 "Data sources page" ("Frontend", "Connect and test").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-089`, `### REQ-090`, `### REQ-076`, `### REQ-002`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The secret stays in component state only; never in the URL, the query cache, local storage or a log.
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Steps 3 and 4.
- "Connect with Notion" (REQ-096).
- The onboarding checklist block (AIAD-212).
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given each source, when step 1 shows, then only the fields of that source with help text and example show (REQ-089).
- [ ] Given a pasted secret, then the field accepts and masks it; "Show" shows it (REQ-089, WCAG 3.3.8).
- [ ] Given `example.com` as MOCO address, when the Admin selects "Next", then a plain message shows next to the field and the dialog stays on step 1 (REQ-089).
- [ ] Given a fake API failure `permission_missing`, then step 2 shows the message and "Back" and "Test again" work (REQ-090).
- [ ] Given a pass, then the card shows "Connected" after the dialog closes (REQ-089).
- [ ] Given the keyboard only, then every step works, the focus moves to the step heading, Escape asks for a confirmation with unsaved values, and the focus returns to the card (REQ-076).
- [ ] Screenshots in the PR body of every new state at 1280 px width and at 200% browser zoom, each next to the matching crop of board 10 (template C), board 05 or board 06, with a short list of the differences and why. No waiver: a difference without a reason is a review finding.
- [ ] The new route or dialog is in the axe-core suite of AIAD-187 (axe in Chromium; end-to-end tests in Chromium and Firefox) and has 0 serious or critical violations; a keyboard-only walk through every new control passes (REQ-076).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-089")`, or `REQ-089` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-373 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
