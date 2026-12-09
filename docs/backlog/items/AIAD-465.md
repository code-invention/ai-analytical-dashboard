---
key: AIAD-465
type: task
title: "Manage panel tests: focus after the cleanup refetch, Escape while busy,
  a stable testing-status query"
status: backlog
parent: AIAD-360
labels:
  - frontend
  - risk:low
estimate: S
---
## Goal
Three low findings of the PR #381 review (AIAD-442, APPROVE on c90d57df). Tests only; the code of AIAD-442 is correct.
1. Finding 1 (REQ-076): the refetch test (`frontend/src/features/data-sources/manage-panel.test.tsx`, "a refetch to no stopped run while the cleanup step is open ...") passes also without the reset of `confirm` (`ManagePanel.tsx` lines 102-104). Add `await waitFor(() => expect(within(dialog).getByRole('heading', { name: 'Manage MOCO' })).toHaveFocus());`. Optional: check that a stopped run that comes back shows the "Confirm the cleanup" button and not the confirm step.
2. Finding 2: no test runs the `if (busy) return;` branch (`ManagePanel.tsx` line 131). In the test "Close is disabled while an action runs", press `{Escape}` while the request is held, and assert that the dialog is still open before `release(...)`.
3. Finding 3 (possible flaky test): `getByRole('status')` in the same test throws if the "Loading…" status line of the run list still shows. Await `findByRole('table')` first, or query `getByText('Testing the access…')` and check its role.

Source: PR #381 review, findings 1 to 3. Requirements: REQ-095, REQ-076 · Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- `frontend/src/features/data-sources/manage-panel.test.tsx`

## Acceptance checks
- The refetch test fails when the reset of `confirm` (`ManagePanel.tsx` lines 102-104) is removed (REQ-076).
- The "Close is disabled while an action runs" test fails when the busy guard `if (busy) return;` (`ManagePanel.tsx` line 131) is removed (REQ-095).
- The testing-status query of the same test does not depend on the "Loading…" status line of the run list. It finds the "Testing the access…" status also while the run list still loads. This finding is a flakiness fix, so no code line goes with it.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #381 review (findings 1 to 3)
