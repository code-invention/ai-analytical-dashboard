# AIAD-369: Add the dialog, stepper and toast components from design board 05

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 2 (rank 317)
**Risk:** risk:low — Shared presentational components; no API, auth or data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `feat/AIAD-369-dialog-stepper-toast` off `development` · **Approx. changed lines:** 300
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
The frontend has an accessible modal dialog, a step indicator and a toast, styled from board 05, for the connect dialog and later Admin screens.

## Context
- Existing UI components: `frontend/src/components/ui/` (alert, badge, button, card, empty-state, error-state, menu, segmented-control, skeleton, stat-card, tabs). No dialog, stepper or toast exists. `package.json` has no dialog library.
- Add `frontend/src/components/ui/dialog.tsx`: the native HTML `<dialog>` element with `showModal()` (no new dependency). Props: `open`, `title`, `onRequestClose` (Escape and the close button call it; the caller can ask for a confirmation first), `children`, `footer`. `aria-labelledby` the title. On close, the focus goes back to the element that opened the dialog. A `headingRef` lets the caller move the focus to a step heading.
- Add `frontend/src/components/ui/stepper.tsx`: the steps as an ordered list, the current step with `aria-current="step"`, and the text "Step <n> of <total>: <name>".
- Add `frontend/src/components/ui/toast.tsx`: a provider and a `useToast()` hook. Success toasts use `role="status"` and hide after 8 s, with a pause on hover and focus; error toasts use `role="alert"` and stay until the user closes them. Place the region so that it never covers the focused element (2.4.11).
- Design: docs/architecture.md §5.2 "Data sources page" ("Frontend").
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-089`, `### REQ-076`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No new runtime dependency.
- Each target at least 24 × 24 CSS px (2.5.8).
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/10-admin-documents-c-d.png` (template C, Admin platform, Settings → Integrations), `docs/design/boards/05-components.png`, `05-components-1.png`, `05-components-2.png`, `05-components-3.png` (dialog, badge, toast, card, forms and validation), `docs/design/boards/06-interaction-states.png` (loading, empty, error, input states). Use the semantic tokens only: no raw hex colour, font or arbitrary spacing. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication: paste works in every key, token and secret field; no memory or transcription test) (OQ-55 a). A status shows as text and an icon, never by colour only. Minimum width 1280 px (ADR-015).
- All copy in `frontend/src/strings.ts` or the feature `strings.ts`, English, ASD-STE100 (short sentences, active voice).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- The connect dialog content: a separate task.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an open dialog, when the user presses Escape, then `onRequestClose` runs; when the dialog closes, then the focus is on the opener again (REQ-076).
- [ ] Given a stepper on step 2 of 4, then the text "Step 2 of 4: <name>" is present and only step 2 has `aria-current="step"` (REQ-089).
- [ ] Given an error toast, then it has `role="alert"` and stays until closed; a success toast has `role="status"` and hides after 8 s unless hovered or focused (REQ-076).
- [ ] Screenshots: the dialog, the stepper and both toasts at 1280 px and at 200% zoom from a local harness that is not committed, each next to the board 05 crop, in the PR body.
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-089")`, or `REQ-089` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/components/ui`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-369 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
