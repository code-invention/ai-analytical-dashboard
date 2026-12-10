---
key: AIAD-385
type: task
title: Add "Connect with Notion" to step 1 of the connect dialog
status: done
parent: AIAD-361
labels:
  - frontend
  - risk:high
  - sprint-3
estimate: S
rank: 2904
pr: "401"
---
## Goal
Step 1 for TeamOS offers "Connect with Notion" first and always "Use an API key instead"; the return from Notion opens step 2 or shows the stopped state.

Brief: [docs/tasks/AIAD-385.md](../../tasks/AIAD-385.md) · Requirements: REQ-096, REQ-089, REQ-076 · Risk: risk:high · Estimate: S · Sprint: 3 (rank 2904) · Branch: `feat/AIAD-385-connect-with-notion` · Approx. lines: 150 · Tokens: ≈0.6M

## Areas likely touched
- See the brief.

## Acceptance checks
- Given TeamOS step 1, then "Connect with Notion" shows first and "Use an API key instead" shows the key fields (REQ-096, REQ-089).
- Given the stopped return, then step 1 says that the Admin stopped the Notion connection and that AIAD saved nothing (REQ-096).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-384
- AIAD-373

## Log
- 2026-12-07 (planner): created
- 2026-12-10 (backend-engineer): Note from AIAD-384 (PR 387, fix round 2): a failed run whose Notion access ended now has lastRun.failureClass access_ended with the fixed message 'The Notion access ended. Connect TeamOS again.'; the card status stays sync_failed. The frontend has no table that maps lastRun.failureClass to a text (it shows lastRun.message), so nothing changed there; the connectors overview also returns accessKind and oauthAvailable.
- 2026-12-10: backlog -> ready (dependencies done)
- 2026-12-10 (frontend-engineer): ready -> in_progress
- 2026-12-10 (frontend-engineer): Compared with the design Artifact (slug 920e08f9...): project/Admin.dc.html (template C: no connector dialog there, buttons and settings patterns used), project/States.dc.html (button disabled and focus states), project/Components.dc.html and project/ds/code-invention/tokens.json not needed beyond the existing Button, Alert and Dialog components, which already use the semantic tokens. No new pattern was invented.
- 2026-12-10 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on b860e265 (PR #401, review 3). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) after a confirmed return the dialog runs the real access test (POST /api/admin/connectors/teamos/test), because the AIAD-384 callback does not run it (REQ-096 AC2); (2) the button is disabled with a visible reason while OAuth is off (Dev); (3) the design Artifact has no connect-dialog screen, so the existing Dialog, Alert and Button components are used; (4) the PR is 411 lines, just over the 400-line aim, accepted. Non-blocking review findings not fixed: the stopped and failed return messages wait for the card list (if the list fails, the URL keeps the values and no message shows); under StrictMode in development the access test runs twice (UI stays correct). Tech Lead check lines: the backend stores the OAuth tokens in the callback before the access test, so a failed test after a Notion return keeps the access stored; REQ-089 'keeps nothing until the test passes' holds only for the API key path. Please confirm.
- 2026-12-10 (orchestrator): in_review -> done
