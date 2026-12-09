# AIAD-420: Client mapping: keep the focus and show the right message, next to the row, after a failed "Create client"

**Story:** AIAD-29 · **Requirement IDs:** REQ-017, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 2917)
**Risk:** risk:low — frontend only, existing endpoints, no data change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-405 is done)
**Branch:** `fix/AIAD-420-create-client-errors` off `development` · **Approx. changed lines:** 170 (tests included) · **Tokens:** ≈1.0M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-420.md`.

## Goal
After a failed "Create client" on `/admin/mapping/clients`, the Admin sees a plain message next to the unlinked records table, and the focus stays on the row when the row stays. The focus moves to the next row only when the row is gone.

## Context
- Why: `createFrom` in `frontend/src/features/mapping/ClientMapping.tsx` (lines 85-104) treats every `ConflictError` as "the reload drops the row". The API answers 409 "Name taken" (`core.admin_create_registry_record` returns -3, migration 0030) for a name that an AIAD client has already, and then the row stays. Every create error goes to the page-level `role="alert"` region at the top of the page (line 137), which is off-screen at 1280 px when the Admin works in the third section. A 404 (the record is gone) and a 422 show "The change failed. Try again.", which a retry cannot fix.
- Files to change:
  - `frontend/src/features/mapping/ClientMapping.tsx`:
    - Focus: move the focus to the next row (or to `unlinked-heading`) only when `err.reason === 'linked'` or the status is 404. Keep the focus on `create-<source>-<sourceId>` for "Name taken", 422 and 5xx. Correct the code comment at line 95.
    - Message: show the create errors in a live region inside the unlinked records section, above its table (a `role="alert"` region that stays mounted, with the error style of the page region at line 137). Keep the page-level region for the suggestion and dialog errors.
  - `frontend/src/features/mapping/strings.ts`: a message for a 404 ("This record does not exist anymore.") and for a 422 ("AIAD cannot create a client from this record."), in ASD-STE100. Reuse `nameTaken` and `alreadyLinked`.
  - `frontend/src/features/mapping/api.ts`: only if the create mutation does not give the status and the reason to `onError` yet.
  - `frontend/src/features/mapping/mapping.test.tsx`: the focus after "Name taken", after a 404 and after a 500; the message is inside the unlinked section (`within(section).getByRole('alert')`), not found by `findByText` alone (today at about lines 139 and 226); a `[REQ-017]` test that a confirmed suggestion reloads the clients table.
- The fix does not use `toast.error`: the message must stay until the next action, and AIAD-419 is not a dependency.
- File overlap: AIAD-418, 419 and 421 change `mapping.test.tsx`; AIAD-419 and 421 change `ClientMapping.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-017`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/10-admin-documents-c-d.png` (template C), `docs/design/boards/05-components.png` to `05-components-3.png` (alert), `docs/design/boards/06-interaction-states.png` (error state). Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a), WCAG 2.4.3 and 4.1.3. Minimum width 1280 px (ADR-015). axe in Chromium (AIAD-416).
- All copy in `frontend/src/features/mapping/strings.ts`, English, ASD-STE100. No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- The dialogs of the screen (AIAD-421) and the shared Dialog (AIAD-418).
- Any backend change.

## Done when
- [ ] Given an unlinked record whose name an AIAD client has already, when the Admin selects "Create client" with the keyboard and the API answers 409 "Name taken", then the row stays, the focus stays on its "Create client" button, and the "Name taken" message is in the unlinked section (REQ-017, REQ-076).
- [ ] Given a record that a sync removed, when the API answers 404, then the message says that the record does not exist anymore, and the focus goes to the next row or to the "Unlinked records" heading (REQ-076).
- [ ] Given a 422 or a 500, then the row stays, the focus stays on its button, and the message is the 422 text or "The change failed. Try again." (REQ-076).
- [ ] Each message is inside a live region of the unlinked section (test with `within`).
- [ ] Given a confirmed suggestion, then the clients table loads again (REQ-017).
- [ ] Screenshot of the inline error at 1280 px and at 200% in the PR body, saved in `docs/design/screens/aiad-420/`, next to the board 05 alert crop. No waiver.
- [ ] axe: 0 serious or critical violations on `/admin/mapping/clients` (`frontend/e2e/a11y.spec.ts`).
- [ ] Tests carry their requirement ID in the title; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/mapping`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-420 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
