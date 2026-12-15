---
key: AIAD-423
type: bug
title: "Connect dialog: TeamOS preselection, Finish after a failed window
  request and the test gaps"
status: done
parent: AIAD-366
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: S
rank: 2920
pr: "393"
---
Environment: dev; `development` at 1f74a57 (AIAD-373 merged in PR #308); AIAD-374 at PR #315 head 4c7432f

## Steps to reproduce
1. Open the connect dialog for MOCO in Chrome. Paste an API key and select "Next".
2. TeamOS: connect TeamOS, choose a database, close the dialog before step 4. Then select "Continue setup".
3. Step 4: let `GET /api/admin/connectors/first-import-window` fail while the first import is already scheduled.

## Expected / Actual
1. **Decided 2026-12-09 (AIAD-435, option (a)): the field keeps `new-password`. This task only makes the test exact and records the reason.** Expected: the secret field has `autocomplete="off"`, as `docs/tasks/AIAD-373.md` line 15 says, or the change has a recorded reason. Actual: `frontend/src/features/data-sources/ConnectDialog.tsx` (about line 290) sets `autoComplete="new-password"`. Chrome's password manager then offers to save or to suggest a password. The test at `connect-dialog.test.tsx` (about line 115) accepts `off|new-password`, so it does not check the brief. Note: Chrome can offer to save a password field also with `off`.
2. Expected: the saved TeamOS database is selected. Actual: `TeamosChoice.tsx` (PR #315, about line 24) starts `picked` as `undefined`, so the Admin must pick the database again. No data is at risk.
3. Expected: "Finish" shows when the import is already scheduled, running or done, because "Finish" does not need the window. Actual: `FirstImportStep.tsx` (PR #315, about line 107) shows "Close" whenever the window query fails. The step then never counts as finished (`onClose(false)`).
4. Test gaps: the server-422 test (`connect-dialog.test.tsx`, about lines 173-189) does not assert the focus on the first error field. `sync-import.test.tsx` has no row for a PUT 404 or a sync 422; both fall to the default message.
5. Nit: `frontend/src/components/ui/card.tsx` (about line 38) spreads `headingProps` before the fixed `className`, so a `className` in `headingProps` is lost without a warning. Type it as `Omit<React.ComponentProps<'h2'>, 'className'>`.

Fix direction:
- Secret field (point 1): decided in AIAD-435 (option (a), 2026-12-09): the field keeps `new-password`. In scope: the test asserts `new-password` only, and `docs/tasks/AIAD-373.md` records the reason. The field itself does not change, so the task changes no credential handling and stays risk:medium. If the Tech Lead reopens AIAD-435 and wants `off`, the Orchestrator files a separate risk:high task (credential entry UI, REQ-002, REQ-089).
- Start `picked` from the saved `projectsDatabaseId` when the list holds it.
- Show "Finish" whenever the import is queued, whatever the state of the window query.
- Add the 422 focus assertion and the two test rows.
- Change the `headingProps` type.

Severity: minor

Linked story: AIAD-366, requirements: REQ-089, REQ-091, REQ-092, REQ-076

Risk: risk:medium (the connect dialog holds the credential step, but this task does not change the secret field; was risk:high while point 1 was in scope) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #308 review, round 4 findings 1, 2 and 4, and round 3 finding 3; PR #315 review, round 4 findings 1, 2 and 3.

Planning (2026-12-09): brief `docs/tasks/AIAD-423.md` · ≈110 lines · ≈0.5M tokens (S, risk:medium). The `autocomplete` value of the secret field (point 1) is a Tech Lead question and is out of scope of the brief; if the Tech Lead wants a change, the Orchestrator files a separate risk:high task. Without the secret field, the task changes no credential handling: risk:high → risk:medium (scope only), estimate M → S, REQ-002 removed from the task requirements. Title changed to the new scope.

## Areas likely touched
- `frontend/src/features/data-sources/TeamosChoice.tsx`, `FirstImportStep.tsx`, `StepParts.tsx` (only if the step needs the saved filters), `sync-strings.ts`.
- `frontend/src/components/ui/card.tsx` (`headingProps` type).
- `frontend/src/features/data-sources/connect-dialog.test.tsx`, `sync-import.test.tsx`.
- `frontend/src/features/data-sources/ConnectDialog.tsx`: only the `StepProps` pass-through of the saved filters, if the step needs it. Not the secret field at line 290 (it keeps `new-password`: AIAD-435, option (a)).
- `docs/tasks/AIAD-373.md` (line 15): `new-password` and the reason (AIAD-435).

## Dependencies
- AIAD-374

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): the secret field autocomplete question is now tracked in the external item AIAD-435; token price 0.6M -> 0.5M (S, risk:medium rate)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (orchestrator): Scope change after the AIAD-435 decision (option (a), keep new-password): the test asserts new-password only and docs/tasks/AIAD-373.md records the reason. The field does not change; the task stays risk:medium.
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): no board was compared, because no new pattern or style is added (existing components, no UI change besides the shown selection and button). Choices: the saved TeamOS database is derived from the connector filters (no effect, no StepProps change); a queued import wins over a failed window request for the Finish button; new messages for PUT config 404 and sync 422 in sync-strings.ts; docs/tasks/AIAD-373.md names new-password. Stacked on PR 356.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on 48a44682 (PR #393). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) the branch was built on the branch of AIAD-342 and the PR opened after PR #356 merged; (2) the focus bug that the new test found (after a server 422 in step 1 the heading took the focus, not the first error field) is fixed in this task, in the focus code of ConnectDialog.tsx only; (3) no design board was compared, because the change adds no new pattern or style.
- 2026-12-10 (orchestrator): in_review -> done
