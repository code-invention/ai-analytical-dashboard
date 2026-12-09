---
key: AIAD-435
type: task
title: "External: Tech Lead decides the autocomplete value of the secret field
  in the connect dialog (off or new-password)"
status: done
parent: AIAD-366
labels:
  - frontend
  - risk:low
  - sprint-3
  - external
estimate: S
rank: 2919.5
---
## Goal
The Tech Lead decides the `autocomplete` value of the secret field (API key or token) in step 1 of the connect dialog: `off` or `new-password`. This is a question, not a bug: no change is made until the decision.

Facts:
- The brief `docs/tasks/AIAD-373.md` (line 15) asks for `autocomplete="off"` on secret fields.
- `frontend/src/features/data-sources/ConnectDialog.tsx` (about line 290) sets `autoComplete={secret ? 'new-password' : 'off'}`. The test `frontend/src/features/data-sources/connect-dialog.test.tsx` (about line 115) accepts both values.
- With `new-password`, Chrome's password manager can offer to save the value or to suggest a strong password. Browsers can also offer to save a masked field that has `off`; `off` does not stop this with certainty.
- The PR #308 review (round 4, finding 1) found the difference. AIAD-423 took the other findings and put this one out of scope.

Options:
- (a) Keep `new-password`. Recommended by the Orchestrator: no browser fills a stored password into the field, and it is the value that browsers respect best for "do not autofill". The Orchestrator then files a small change that makes the test assert `new-password` only and records the reason in `docs/tasks/AIAD-373.md`.
- (b) Change to `off`, as the AIAD-373 brief says. The Orchestrator files a separate risk:high frontend task (credential entry UI, REQ-002, REQ-089): about 10 changed lines with the test.

Requirements: REQ-002, REQ-089 · Risk: risk:low (a decision; a code change after it is a separate task, risk:high for option b) · Estimate: S · Sprint: 3 (planner 2026-12-09, on the Orchestrator's request after the PR #327 review; the Tech Lead can move it) · Owner: Tech Lead (external) · Linked from: AIAD-423

## Areas likely touched
- The decision is a comment on this item. Option (a): the test line in `connect-dialog.test.tsx` and a note in `docs/tasks/AIAD-373.md`. Option (b): `ConnectDialog.tsx` (about line 290) and its test.

## Acceptance checks
- The Tech Lead's choice is recorded on this item, and the Orchestrator files the follow-up task, or records that none is needed.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): item body written; linked from AIAD-423; no brief (external decision)
- 2026-12-09 (orchestrator): Decision 2026-12-09: option (a), keep new-password. Taken by the Orchestrator with its recommendation, under the Tech Lead's standing instruction of 2026-12-09 (decide without waiting). AIAD-423 makes the test assert new-password only and records the reason in docs/tasks/AIAD-373.md. The Tech Lead can reopen this item.
- 2026-12-09 (orchestrator): backlog -> done
