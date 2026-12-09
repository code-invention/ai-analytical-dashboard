# AIAD-442: Manage panel: clear an old error in the confirm steps, Escape cancels only the confirm step, keep Close in view and off while busy, refresh the run list

**Story:** AIAD-360 · **Requirement IDs:** REQ-095, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2908.6)
**Risk:** risk:high — the confirm steps of "Remove access" and "Confirm the cleanup" (Escape, Close, the cleared error). These steps remove credentials and confirm a data deletion, and REQ-095 is risk:high (PR #345 review, finding 1). The task changes no API call, no request body and no credential handling. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-442-manage-panel-review` off `development` · **Approx. changed lines:** 220 (tests and screen spec included, screenshots not counted) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Bug details: `docs/backlog/items/AIAD-442.md`. Source: PR #331 review (APPROVE on a64e1282), findings 1 to 7.

## Goal
In the Manage panel of a data source, each confirm step shows only its own errors, Escape in a confirm step returns to the main view, the dialog always has an enabled way out when no action runs, and the run list refreshes after each action.

## Context
- Files to change:
  - `frontend/src/features/data-sources/ManagePanel.tsx`
  - `frontend/src/features/data-sources/manage-strings.ts`
  - `frontend/src/features/data-sources/manage-panel.test.tsx`
  - `frontend/e2e/screens/aiad-382.spec.ts`
  - `docs/design/screens/aiad-382/` (retake the confirm-step screenshots if they change; add `README.md`)
- The fixes, one per finding (line numbers at `development` 0f056c97):
  1. **Old error in a confirm step** (line 119; openers at lines 166 and 235): clear the message when a confirm step opens (`setMessage(undefined)` next to `setConfirm(...)`). The `error` prop of the remove `ConfirmPanel` then shows only an error of the remove call.
  2. **Escape** (line 111): `Dialog` calls `onRequestClose(reason)` with `'escape' | 'button'` (`frontend/src/components/ui/dialog.tsx`, line 9). When `confirm` is set and `reason === 'escape'`, call `cancel()` (focus goes back to the opener, as today). The X button and Escape in the main view still close the dialog. While `busy`, nothing closes.
  3. **No Close after a refetch** (lines 104 and 125): build the footer from what the body shows. When `confirm === 'cleanup'` and `stopped.data` is empty, reset `confirm` to `null` (an effect on `stopped.data`) so the main view and its Close button come back.
  4. **Close while busy** (line 105): `disabled={busy}` on the footer Close.
  5. **Run list refresh** (lines 60-61): in `act`, also invalidate `['admin', 'sync-runs', tenantId, source]` (the key of `useSyncRuns` in `manage.ts`, line 25).
  6. **`testing` string** (`manage-strings.ts`, line 26): while "Test again" runs, show it in the existing `role="status"` line of the panel. Do not delete it.
  7. **Board crops:** add `docs/design/screens/aiad-382/README.md` with a table: each screenshot next to the matching crop of `docs/design/boards/10-admin-documents-c-d.png`, `05-components*.png` or `06-interaction-states.png`, and the reason for each difference. Follow `docs/design/screens/aiad-410/README.md`.
- REQ-095 (Tech Lead 2026-12-09): "Confirm the cleanup" has a confirm step (`ConfirmPanel`); "Pause sync" stays one click. Keep both.
- Tests (Vitest, `manage-panel.test.tsx`), each title with `[REQ-095]` and, for focus and keyboard, `[REQ-076]`:
  - after a failed "Test again", "Remove access" shows no old error;
  - Escape in the remove step and in the cleanup step returns to the main view, the dialog stays open, and the focus is on the opener;
  - a refetch to no stopped run while the cleanup step is open shows the main view with Close;
  - Close is disabled while an action runs;
  - after an action, the sync-runs query refetches;
  - "Test again" shows the testing status while it runs.
- E2E (`aiad-382.spec.ts`): extend the keyboard test so it presses Escape inside the "Remove access" step and checks that the main view and the focus come back.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; the AIAD-382 brief (`docs/tasks/AIAD-382.md`). Requirement text: `docs/requirements.md`, `### REQ-095`, `### REQ-076`.

## Constraints
- No change to `manage.ts` calls, `connect.ts`, the API or `openapi.yaml`.
- Do not change `frontend/src/components/ui/dialog.tsx` (AIAD-418 changes it). Use its `reason` argument as it is.
- Design system: semantic tokens only. Accessibility: WCAG 2.1 AA (REQ-076) and, for the Data sources page and its dialogs, also WCAG 2.2 criteria 2.4.11 (focus not obscured), 2.5.8 (target size at least 24 × 24 CSS px) and 3.3.8 (accessible authentication) (OQ-55 a), as in the AIAD-382 brief. Screenshots at 1280 px and 200% for each changed state, next to the board crop. No waiver.
- Synthetic data only (ADR-008, REQ-078). The repository is public: no real tenant, client or person name, no ID and no secret.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill).

## Out of scope
- "Pause sync" with a confirm step (the Tech Lead decided one click).
- The shared Dialog focus and height (AIAD-418), the Data sources page texts (AIAD-422) and the connect dialog (AIAD-423).

## Done when
- [ ] Every finding 1 to 7 above has a code change or a README row, and a test where it is behaviour (REQ-095, REQ-076).
- [ ] Given a confirm step, when the Admin presses Escape, then the step closes, the Manage dialog stays open and the focus is on the opener (REQ-076).
- [ ] Given no running action, then the dialog always shows an enabled Close or an enabled Cancel (REQ-095).
- [ ] `docs/design/screens/aiad-382/README.md` shows each screenshot next to its board crop.
- [ ] End-to-end check: `cd frontend && npx vitest run src/features/data-sources/manage-panel.test.tsx && npx playwright test e2e/screens/aiad-382.spec.ts`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-442 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
