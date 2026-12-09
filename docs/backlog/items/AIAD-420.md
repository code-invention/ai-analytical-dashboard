---
key: AIAD-420
type: bug
title: "Client mapping: keep the focus and show the right message after a failed
  Create client"
status: done
parent: AIAD-29
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2917
pr: "384"
---
Environment: dev; `development` at 1f74a57 (AIAD-402 merged in PR #302)

## Steps to reproduce
1. As an Admin, open `/admin/mapping/clients`. Pick an unlinked record whose name is the name of an existing AIAD client.
2. Select "Create client" with the keyboard. The API answers 409 "Name taken".
3. Repeat with a record that a sync removed (404), and with a 422.

## Expected / Actual
1. "Name taken": expected, the row stays and the focus stays on its "Create client" button. Actual: `createFrom` in `frontend/src/features/mapping/ClientMapping.tsx` (about lines 84-101) treats every 409 as "the reload drops the row". The focus jumps to the next row or to the section heading. The code comment is wrong for this case. `core.admin_create_registry_record` returns -3 for "Name taken" (migration 0030) and leaves the source record unlinked.
2. Off-screen message: expected, a sighted user sees the error next to the button that failed. Actual: every create error goes to the page-level `role="alert"` region at the top of the page (about line 117). The "Create client" buttons are in the third section, so at 1280 px the message is off-screen.
3. 404 and 422: expected, a plain message that says what happened. For a 404: "this record does not exist anymore", and the focus goes to the next row or to `unlinked-heading`, as the suggestion flow does with `s.gone`. Actual: both show "The change failed. Try again.", which a retry cannot fix. After a 404 the reload drops the row, `getElementById` returns null and the focus falls back to the Link suggestions heading at the top.
4. Tests: expected, the tests prove that each message is in a live region. Actual: `frontend/src/features/mapping/mapping.test.tsx` (about lines 139 and 226) uses `findByText`, so it does not prove the announcement. No test proves that the clients table reloads after a confirm (`frontend/src/features/mapping/api.ts`, about line 87).

Fix direction:
- Move the focus to the next row only when `err.reason === 'linked'` or the status is 404. Keep the focus on the row for "Name taken", 422 and 5xx.
- Show create errors in the unlinked records section (an inline alert above the table), or with `toast.error` after AIAD-419.
- Add the 404 and 422 messages to `frontend/src/features/mapping/strings.ts`.
- Tests: a focus assertion for "Name taken" and 404; `getAllByRole('alert').some(...)` or a scoped region for the message; a `[REQ-017]` test that a confirm reloads the clients table.

Severity: minor (the data is correct; the focus and the message mislead the Admin)

Linked story: AIAD-29, requirements: REQ-017, REQ-076

Risk: risk:low · Estimate: M · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: PR #302 review, round 1 findings 1, 2, 3 and 4; round 2 findings 1, 2 and 3.

Planning (2026-12-09): brief `docs/tasks/AIAD-420.md` · ≈170 lines · ≈1.0M tokens. The create errors go to an inline live region in the unlinked records section, not to a toast, so the task does not depend on AIAD-419. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `frontend/src/features/mapping/ClientMapping.tsx` (`createFrom` and a live region in the unlinked records section).
- `frontend/src/features/mapping/strings.ts`, `frontend/src/features/mapping/mapping.test.tsx`; `frontend/src/features/mapping/api.ts` only if the error needs more fields.
- `docs/design/screens/aiad-420/` (new).

## Dependencies
- AIAD-405 (PR #313 changes `ClientMapping.tsx`)

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): Design source: the Artifact is not read in this task. Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): use the board PNG files (10-admin-documents-c-d, 05-components-3 for the alert, 06-interaction-states) and the existing components, with no new style.
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
