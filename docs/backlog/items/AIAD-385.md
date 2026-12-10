---
key: AIAD-385
type: task
title: Add "Connect with Notion" to step 1 of the connect dialog
status: in_review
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
