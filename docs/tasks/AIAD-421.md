# AIAD-421: Client mapping dialogs: focus after a failed delete, the link dialog on a failed reload, name length, test gaps and the 200% screenshots

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2918)
**Risk:** risk:low — frontend only, existing endpoints, no data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-418 (it changes the first focus of every dialog; this task asserts the focus in the same dialogs)
**Branch:** `fix/AIAD-421-mapping-dialogs` off `development` · **Approx. changed lines:** 230 (tests and screen spec included, screenshots not counted) · **Tokens:** ≈1.0M (M, risk:low; corrected 2026-12-09 from ≈1.3M, PR #327 review finding 2)
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-421.md`.

## Goal
The rename, delete and link dialogs of the client mapping screen keep the focus on a control after an error, stay open with a message when a reload fails, accept every name that the API accepts, and show a field error only for a 422. The 200% screenshots of AIAD-405 and AIAD-406 are correct.

## Context
- Files to change or add:
  - `frontend/src/features/mapping/ClientDialogs.tsx`:
    - Delete error (`DeleteDialog`, about lines 102-155, `setError(s.failed)` at line 127): keep a ref to the Delete button and focus it after the error. The button was disabled while the request ran, so the browser dropped the focus (WCAG 2.4.3).
    - Name length (`RenameDialog`, line 46): `[...trimmed].length > 200`, so the client counts code points as the API does (`max_length=200`).
    - Field errors (lines 86 and 221): use `aria-invalid`, the red border and the focus on the field only for a 422. Show a 403 or a 5xx as a dialog-level alert. The same rule in the rename and the link dialog.
  - `frontend/src/features/mapping/ClientMapping.tsx` line 399: render `LinkDialog` while `linking && clients.data`, not while `clients.isSuccess`. A failed reload sets `status: 'error'` in TanStack Query v5 but keeps `data`, so the dialog stays open and shows its error.
  - `frontend/src/features/mapping/mapping.test.tsx`: the focus assertion in "a 500 on delete"; the focus on the "AIAD clients" heading in the 404 `it.each` (about line 409); the focus after Cancel by mouse (about line 362); the 422 branch of the rename dialog; a name of 200 code points with an emoji is accepted; the link dialog stays open when the POST and the reload both fail.
  - `frontend/e2e/screens/aiad-421.spec.ts` (new): open the rename, delete and link dialogs with mocked APIs at the sizes of `SCREEN_SIZES` (`frontend/e2e/support/screens.ts`, device scale factor 2 for 200%), and save the screenshots with `saveScreens`. Copy the mock style of `frontend/e2e/screens/aiad-410.spec.ts`.
  - `docs/design/screens/aiad-405/*-zoom200.png` and `docs/design/screens/aiad-406/*-zoom200.png`: replace them with 1280 x 800 images of a 640 x 400 CSS px viewport (today they are 640 px wide at scale 1). No spec made the old files; the new spec makes them.
- File overlap: AIAD-418, 419 and 420 change `mapping.test.tsx`; AIAD-419 and 420 change `ClientMapping.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-017`, `### REQ-076`. ADR-015.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/05-components.png` to `05-components-3.png` (dialog, forms and validation), `docs/design/boards/06-interaction-states.png`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a), WCAG 2.4.3 and 3.3.1. Minimum width 1280 px; 200% zoom is 640 x 400 CSS px at device scale factor 2 (ADR-015). axe in Chromium; end-to-end tests in Chromium and Firefox (AIAD-416).
- All copy in `frontend/src/features/mapping/strings.ts`, English, ASD-STE100. No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The shared `Dialog` component (AIAD-418) and the create errors of the unlinked records (AIAD-420).
- Any backend change.

## Done when
- [ ] Given the delete dialog and a 500, then the error shows in the dialog and the focus is on the Delete button (REQ-076, WCAG 2.4.3).
- [ ] Given the link dialog, when the POST fails and the reload of the clients list fails too, then the dialog stays open and shows the error (REQ-017).
- [ ] Given a rename to a name of 200 code points with an emoji, then the client sends it; given 201 code points, then the field error shows.
- [ ] Given a 403 or a 500 in the rename or the link dialog, then a dialog-level alert shows and the field has no `aria-invalid`; given a 422, then the field error shows.
- [ ] The three test gaps of the item (404 focus, Cancel focus, rename 422) have tests.
- [ ] The 200% screenshots in `docs/design/screens/aiad-405/` and `aiad-406/` are 1280 x 800 (check with `file` or an image tool; state the sizes in the PR body). The PR body shows them next to the board 05 dialog crop. No waiver.
- [ ] axe: 0 serious or critical violations on `/admin/mapping/clients` with each dialog open.
- [ ] Tests carry their requirement ID in the title; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping && npx playwright test e2e/screens/aiad-421.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-421 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
