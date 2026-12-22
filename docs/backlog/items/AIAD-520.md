---
key: AIAD-520
type: bug
title: Remove access does not end the Asana sign-in at Asana
status: done
parent: AIAD-489
labels:
  - backend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/443
---
Environment: dev; `3ebe3db9`. Found in the check of the Asana sign-in by the Tech Lead, 2026-12-17.

Brief: [docs/tasks/AIAD-520.md](../../tasks/AIAD-520.md) · Requirements: REQ-095, REQ-099 · Risk: risk:high · Branch: `fix/AIAD-520-asana-revoke-token`

## Steps to reproduce
1. Connect Asana with "Connect with Asana".
2. Select **Manage**, then **Remove access**.

## Expected / Actual
- Expected: AIAD deletes the stored access, and the access ends at Asana too.
- Actual: AIAD sends the access token to the revoke call. The Asana documentation says that this call rejects an access token. AIAD deletes the stored access, but the access at Asana does not end.

## Acceptance checks
- Given a stored Asana sign-in, when an Admin selects "Remove access", then AIAD sends the refresh token to the revoke call (REQ-095, REQ-099).
- Given a stored Notion sign-in, then nothing changes (REQ-096).
- Given an Asana revoke that fails, then the page still says where to remove the connection (REQ-095).

Severity: major

## Log
- 2026-12-17 (orchestrator): created
- 2026-12-17 (orchestrator): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): in_review -> done
