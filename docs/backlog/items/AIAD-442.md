---
key: AIAD-442
type: bug
title: "Manage panel: clear an old error in the confirm steps, Escape cancels
  only the confirm step, keep Close in view and off while busy, refresh the run
  list"
status: done
parent: AIAD-360
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: M
rank: 2908.6
pr: "381"
---
Environment: dev; `development` at 0f056c97 (AIAD-382 merged in PR #331)

## Steps to reproduce
1. Open "Manage" on a connected source. Select "Test again" and let the test fail (or let "Pause sync" fail). Then select "Remove access".
2. Open "Remove access" or "Confirm the cleanup", then press Escape.
3. Open "Confirm the cleanup" and let the stopped-cleanup query refetch to no stopped run (another Admin confirms it, or the worker starts a new reconcile).
4. Start an action and select the footer "Close" while it runs.
5. Run "Test again", "Pause sync" or "Resume sync" and look at the run list.

## Expected / Actual
1. Expected: the "Remove access?" warning shows only its own errors. Actual: the old error of the failed action shows inside the warning as `role="alert"` (`ManagePanel.tsx`, line 119; the openers at lines 166 and 235 do not clear `message`).
2. Expected: Escape cancels the confirm step and returns to the main view, as in `ConnectDialog`. Actual: Escape closes the whole Manage dialog (`ManagePanel.tsx`, line 111 ignores the `reason` of `onRequestClose`). The e2e test "Escape back" presses Escape only from the main view.
3. Expected: the dialog always has a way out. Actual: the body shows the main view again, but `confirm` stays `'cleanup'`, so the footer hides "Close" (`ManagePanel.tsx`, lines 104 and 125).
4. Expected: Close is off while an action runs, like Escape and the X button. Actual: the footer Close stays on (`ManagePanel.tsx`, line 105).
5. Expected: the run list refreshes after each action. Actual: `act` does not invalidate `['admin', 'sync-runs', tenantId, source]` (`ManagePanel.tsx`, lines 60-61); the list refreshes only when the panel opens again.
Also: the `testing` string (`manage-strings.ts`, line 26) is not used, and "Test again" shows no progress status. The PR #331 body has no board crops next to the screenshots.

Severity: minor (an Admin can still finish each action; the wrong error text and the lost Close button confuse a non-technical Admin)

Linked story: AIAD-360, requirements: REQ-095, REQ-076

Source: PR #331 review (APPROVE on a64e1282), findings 1 to 7. Finding 8 (the risk text of the AIAD-382 brief) is fixed in the planning PR of 2026-12-09.

Brief: [docs/tasks/AIAD-442.md](../../tasks/AIAD-442.md) · Risk: risk:high (UI of the credential removal and the cleanup confirmation, the confirm steps of a credential removal and a data deletion; REQ-095 is risk:high; PR #345 review, finding 1) · Estimate: M (≈220 lines, ≈1.0M tokens) · Sprint: 3 (rank 2908.6)

## Areas likely touched
- `frontend/src/features/data-sources/ManagePanel.tsx`, `manage-strings.ts`
- `frontend/src/features/data-sources/manage-panel.test.tsx`
- `frontend/e2e/screens/aiad-382.spec.ts`
- `docs/design/screens/aiad-382/` (retaken confirm-step screenshots and a new `README.md` with the board crops)

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the PR #331 review
- 2026-12-09 (planner): backlog -> ready
- 2026-12-09 (planner): backlog -> ready by hand: a bug with a brief and no open dependency; promote moves only tasks.
- 2026-12-09 (planner): Risk raised to risk:high in the item and the brief: the confirm steps remove credentials and confirm a data deletion, and REQ-095 is risk:high; the brief now uses the WCAG wording of AIAD-382 (PR #345 review, findings 1 and 7).
- 2026-12-09 (frontend-engineer): Design artifact: list of design.url worked (board files are .dc.html), but the board text is not readable as images here. Built from the board PNG files in docs/design/boards and the existing components; no new style (Orchestrator decision, standing instruction 2026-12-09, docs/plan.md).
- 2026-12-09 (frontend-engineer): ready -> in_review
- 2026-12-09 (orchestrator): in_review -> done
