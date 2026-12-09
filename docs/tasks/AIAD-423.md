# AIAD-423: Connect dialog: TeamOS preselection, "Finish" after a failed window request, the test gaps and the heading props type

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-091, REQ-092, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3 (rank 2920)
**Risk:** risk:medium — the connect dialog holds the credential step (REQ-002, REQ-089). This task does not change the secret field, the connect API call, the credential handling or the stored data, so it is not risk:high. A change of the secret field would be risk:high (see "Out of scope"). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-374 is done)
**Branch:** `fix/AIAD-423-connect-dialog-gaps` off `development` · **Approx. changed lines:** 110 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-423.md`.

## Goal
"Continue setup" for TeamOS shows the saved database as selected. Step 4 shows "Finish" whenever the first import is queued, running or done, also when the window request fails. The test gaps of the connect dialog are closed.

## Context
- Files to change:
  - `frontend/src/features/data-sources/TeamosChoice.tsx` line 24: start `picked` from the saved `projectsDatabaseId` of the connector (`filters` of the connector in `frontend/src/features/data-sources/api.ts`) when the database list holds that ID. Without a saved ID, or when the list does not hold it, keep `undefined`. If the step does not get the saved filters yet, pass them through `StepProps` in `frontend/src/features/data-sources/StepParts.tsx` (from `ConnectDialog.tsx`, which has the connector).
  - `frontend/src/features/data-sources/FirstImportStep.tsx` lines 107-115: show "Finish" when the import state is `scheduled`, `running` or `succeeded`, whatever the state of the window query. Show "Close" only when the window query failed and no import is queued.
  - `frontend/src/components/ui/card.tsx` (`CardHeader`, about lines 30-44): type `headingProps` as `Omit<React.ComponentProps<'h2'>, 'className'>`, so a `className` in `headingProps` is a type error and is not lost without a warning.
  - `frontend/src/features/data-sources/connect-dialog.test.tsx`: in the server-422 test (about lines 173-189), assert the focus on the first error field.
  - `frontend/src/features/data-sources/sync-import.test.tsx`: rows for a PUT config 404 and a sync 422 with their own messages (add the messages to `frontend/src/features/data-sources/sync-strings.ts` if they do not exist), a test for the TeamOS preselection, and a test for "Finish" after a failed window request.
- File overlap: AIAD-418 changes `connect-dialog.test.tsx`; AIAD-382 changes `JiraChoice.tsx`, `ConnectDialog.tsx` and `sync-import.test.tsx`; AIAD-419 and 422 change `sync-import.test.tsx`. Do not run this task in the same batch as them. Merge `origin/development` before review.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-089`, `### REQ-091`, `### REQ-092`, `### REQ-076`.

## Constraints
- Design source of truth: `design.url` and `design.design_system_url` in `project/project.yaml`; read them with the Artifact tool. Boards: `docs/design/boards/05-components.png` to `05-components-3.png` (dialog, stepper, forms), `docs/design/boards/06-interaction-states.png`. Use the semantic tokens only. If the Artifact read fails, stop and comment on the item with the failed link. Never guess a style.
- Accessibility: WCAG 2.1 AA (REQ-076), WCAG 2.2 criteria 2.4.11 and 2.5.8 (OQ-55 a). Minimum width 1280 px (ADR-015). axe in Chromium (AIAD-416).
- Do not change the secret field of `ConnectDialog.tsx` (line 290): it keeps `autoComplete="new-password"` (decision AIAD-435, option (a), 2026-12-09). Change only its test (about line 115): see "Done when".
- All copy in the `strings.ts` files of `frontend/src/features/data-sources/`, English, ASD-STE100. No new dependency.
- Synthetic data only (ADR-008). The repository is public: no real tenant name, client name, ID or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill). This task needs no change in `.github/workflows/`: a change there ends with a local commit that the Tech Lead pushes (ADR-014).

## Out of scope
- **A change of the `autocomplete` value of the secret field.** The brief of AIAD-373 asks for `off`; the code has `new-password`. Decision AIAD-435 (2026-12-09, option (a)): the field keeps `new-password`. This task makes the test exact and records the reason (see "Done when"); it does not change the field. If the Tech Lead reopens AIAD-435 and wants `off`, the Orchestrator files that as a separate risk:high task.
- Any backend change.

## Done when
- [ ] AIAD-435 follow-up: the test in `frontend/src/features/data-sources/connect-dialog.test.tsx` (about line 115) asserts `autocomplete="new-password"` only, not `off|new-password`. `docs/tasks/AIAD-373.md` (line 15) names `new-password` and the reason: no browser fills a stored password into the field, and browsers respect this value best for "do not autofill" (AIAD-435).
- [ ] Given a TeamOS source with a saved projects database that the list holds, when the Admin selects "Continue setup", then that database is selected (REQ-091).
- [ ] Given an import that is scheduled, running or done, when the window request fails, then step 4 shows "Finish", and "Finish" closes the dialog as finished (REQ-092).
- [ ] Given a server 422 in step 1, then the focus is on the first field with an error (REQ-089, REQ-076).
- [ ] Given a PUT config 404 or a sync 422, then the dialog shows its own message, not the default message.
- [ ] A `className` in `headingProps` of `CardHeader` fails the type check.
- [ ] Tests carry their requirement ID in the title; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd frontend && npm test -- src/features/data-sources src/components/ui && npm run typecheck`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-423 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
