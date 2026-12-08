---
key: AIAD-411
type: bug
title: Trim the pasted secret before the connect API tests and stores it
status: done
parent: AIAD-366
labels:
  - backend
  - risk:high
  - sprint-2
estimate: S
rank: 321.9
pr: "296"
---
Environment: dev; commit ea5d28f (AIAD-370 merged in PR #286)

## Steps to reproduce
1. As an Admin, call `POST /api/admin/connectors/moco/connect` with a valid key that ends in a space or in a line break (a usual result of copy and paste).

## Expected / Actual
Expected: AIAD removes the spaces and line breaks at the start and the end of the secret. The test passes, and AIAD stores the trimmed secret.
Actual: `_form_errors` checks the trimmed secret (`backend/src/aiad/admin/connectors.py`, about line 299), but `connect_connector` tests and stores the raw value (about line 324). With a trailing space, MOCO rejects the key, and the Admin sees "MOCO did not accept the key. Copy the whole key again from MOCO." With a trailing line break, httpx refuses the header, and the Admin sees the `unreachable` message "Check that MOCO is online", which is false (REQ-090).

Nobody sees this on Dev today: the connect dialog AIAD-373 (rank 322, `ready`) is the first screen that calls this endpoint. When AIAD-373 merges, an Admin who pastes a key with a trailing space or line break gets a wrong message.

Fix direction: trim the secret once, before the test and before `save_credentials`. Add a test for a trailing space and a trailing line break.

Severity: major after AIAD-373 merges; no effect on Dev today

Linked story: AIAD-366, requirements: REQ-089, REQ-090, REQ-070

Brief: [docs/tasks/AIAD-411.md](../../tasks/AIAD-411.md) · Risk: risk:high (it changes the value that the credential store writes, ADR-009) · Estimate: S · Sprint: 2 (rank 321.9, before AIAD-373; Tech Lead 2026-12-08, main session, on PR #294) · Branch: `fix/AIAD-411-connect-trim-secret` · Approx. lines: 50 · Tokens: ≈0.6M

Source: PR #286 review (head ca37b6b), finding 1.

## Dependencies
- None.

## Log
- 2026-12-08 (planner): created
- 2026-12-08 (planner): backlog -> ready
- 2026-12-08 (orchestrator): ready -> in_review
- 2026-12-08 (orchestrator): in_review -> done
- 2026-12-08 (backend-engineer): done -> in_review
- 2026-12-08 (orchestrator): in_review -> done
