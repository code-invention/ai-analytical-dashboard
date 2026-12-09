# AIAD-418: Shared Dialog: a focus ring on the heading, the first focus on a useful control, and the footer in view at 200% zoom

**Story:** AIAD-88 · **Requirement IDs:** REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2915)
**Risk:** risk:low — one shared UI component and its tests; no data path, no API change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-374 and AIAD-405 are done)
**Branch:** `fix/AIAD-418-dialog-focus-and-height` off `development` · **Approx. changed lines:** 180 (tests included, screenshots not counted) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-418.md`.

## Goal
Every dialog shows a visible focus ring on its heading when the heading has the focus. A dialog opens with the focus on its heading, unless the caller moves the focus to a field. At 200% zoom the header and the footer buttons of a dialog stay in view, and only the body scrolls.

## Context
- Why: `frontend/src/components/ui/dialog.tsx` line 77 has `outline-none focus-visible:outline-2` on the `<h2>`. In Tailwind v4 `outline-none` sets the outline style to `none`, and `focus-visible:outline-2` sets only the width, so no ring shows (WCAG 2.4.7). `showModal()` (line 32) puts the first focus on the first focusable element, which is the "Close" button of the header in the delete and link dialogs of `ClientDialogs.tsx`. The `<dialog>` (line 70) has no maximum height, so at 640 x 400 CSS px the whole dialog scrolls as one block and the footer ("Next") is below the first screen (PR #315, open point 7).
- Files to change or add:
  - `frontend/src/components/ui/dialog.tsx`:
    - Heading: remove `outline-none focus-visible:outline-2`, so the base `:focus-visible` rule of `frontend/src/index.css` (about line 174) applies, as `frontend/src/components/ui/card.tsx` does since AIAD-373.
    - First focus: after `showModal()`, move the focus to the heading. A caller that moves the focus to a field in its own effect (the rename dialog in `ClientDialogs.tsx`, the steps of `ConnectDialog.tsx`) keeps that behaviour: check each caller in a test. If an explicit prop is cleaner, add `initialFocus?: 'heading' | RefObject<HTMLElement>` with the default `'heading'`. Keep the focus return to the opener.
    - Height: `max-h-[calc(100dvh-2rem)]` on the `<dialog>`, a flex column inside it, `overflow-y-auto` and `min-h-0` on the body `<div>`, and the header and the footer outside the scroll area.
  - `frontend/src/components/ui/overlays.test.tsx`: tests for the first focus (heading), the caller override (a field), and the heading classes (no `outline-none`).
  - `frontend/src/features/mapping/mapping.test.tsx`, `frontend/src/features/data-sources/connect-dialog.test.tsx`: change only the assertions that expect the first focus on "Close" or on the first control.
  - `frontend/e2e/screens/aiad-418.spec.ts` (new): open the connect dialog at the TeamOS list step at 640 x 400 with device scale factor 2 (`SCREEN_SIZES` and `saveScreens` in `frontend/e2e/support/screens.ts`) and assert that "Next" is in the viewport without a scroll. Copy the mocks of `frontend/e2e/screens/aiad-374.spec.ts`.
  - `docs/design/screens/aiad-418/` (new): screenshots of the connect dialog and the delete dialog at 1280 px and at 200%.
- Callers of `Dialog`: `frontend/src/features/data-sources/ConnectDialog.tsx`, `frontend/src/features/mapping/ClientDialogs.tsx`. Change them only if the first-focus rule needs it.
- File overlap: AIAD-421 (depends on this task), AIAD-420 and AIAD-419 change `mapping.test.tsx`; AIAD-423 changes `connect-dialog.test.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-076`. ADR-015 (1280 px minimum width and reflow).

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards in the repo: `docs/design/boards/05-components.png` to `05-components-3.png` (dialog), `docs/design/boards/06-interaction-states.png` (focus). Use the semantic tokens only (for example the focus-ring token of `index.css`). If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a), WCAG 2.4.3 and 2.4.7. The 640 x 400 check comes from the REQ-076 rule "usable layout at 200% text size": minimum width 1280 px, so 200% zoom is 640 x 400 CSS px at device scale factor 2 (ADR-015). WCAG 1.4.10 (Reflow) is out of scope (REQ-076 exception, ADR-015). axe in Chromium; end-to-end tests in Chromium and Firefox (AIAD-416).
- No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The focus after a failed delete and the link dialog mount (AIAD-421).
- The toast mount (AIAD-419).
- Any other style change of the dialogs.

## Done when
- [ ] Given a dialog whose heading has the focus from the keyboard, then the heading shows the focus ring of the design system (REQ-076, WCAG 2.4.7).
- [ ] Given the delete dialog or the link dialog of the client mapping screen, when it opens, then the focus is on the dialog heading, not on "Close" (REQ-076).
- [ ] Given the rename dialog, when it opens, then the focus is on the name field, as before.
- [ ] Given the connect dialog at 640 x 400 CSS px on the TeamOS list step, then "Next" is in the viewport without a scroll, and the body scrolls (Playwright, Chromium and Firefox) (REQ-076 200% text size, ADR-015).
- [ ] When a dialog closes, the focus goes back to the opener, as before.
- [ ] Screenshots in the PR body at 1280 px and at 200% (1280 x 800 images of a 640 x 400 CSS px viewport), saved in `docs/design/screens/aiad-418/`, next to the board 05 dialog crop, with a short list of the differences and why. No waiver.
- [ ] axe: 0 serious or critical violations on the screens that open a dialog (`frontend/e2e/a11y.spec.ts`).
- [ ] Tests carry their requirement ID in the title (`[REQ-076]`); coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/components/ui src/features/mapping src/features/data-sources && npx playwright test e2e/screens/aiad-418.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-418 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
