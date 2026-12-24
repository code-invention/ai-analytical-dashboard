---
key: AIAD-540
type: bug
title: The Asana first import fails because the task request asks for the
  assignee, which needs the scope users:read
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/467
---
Environment: dev; deploy `103f3c2b` (2026-12-24). The tenant with the Asana sign-in. Cause shown by the access test of AIAD-539: the Tech Lead selected "Test again" on 2026-12-24.

Requirements: REQ-098, REQ-077, REQ-090, REQ-099 · Risk: risk:high

## Steps to reproduce
1. Connect Asana with "Connect with Asana" and select projects.
2. Select "Test again" in the Manage panel of the Asana card.

## Expected / Actual
- Expected: the test passes, and the first import stores the selected projects and their tasks.
- Actual: "The access test failed. The token works, but it cannot read tasks. Asana asks for the permission users:read. Contact IT Operations." The first import fails with `SourceAccessRejected` for the same reason, and the source has no record.
- Cause: the task request names the field `assignee.gid`. Asana refuses a sub-field of a user without the scope `users:read`. The sign-in asks for `workspaces:read`, `projects:read` and `tasks:read` only (REQ-099, ADR-009). The section field of AIAD-527 was not the cause.

## Fix
- AIAD does not ask for the assignee. The field `assignee.gid` leaves the task request, and `assignee_gid` leaves the mapper and the field allow-list. AIAD then reads no user data from Asana.
- No screen, no metric and no table of `core` uses the assignee ID: it was only in `raw.record`. No Asana record exists in an environment, so no stored record changes.
- Not chosen: the scope `users:read` in the sign-in. It needs a change in the Asana developer console and a new connection of each tenant, and AIAD has no use for a user ID without a rule for Asana people (decision D1, OQ-58). A later task for Asana people adds the scope and the field together.

## Acceptance checks
- Given the task request of a sync run and of the access test, then it names no field of a user (REQ-098).
- Given a stored Asana task, then the record has no assignee field, and an assignee in the answer of Asana is not kept (REQ-077).
- Given the synthetic data, then an Asana task record has the fields of the allow-list only.

## Check on Dev (Tech Lead)
- "Test again" passes: "Asana accepted the token. AIAD can read projects and tasks."
- "Try again" on the Asana card starts the first import (at once with "Start now", or at the end of the business hours). The card then shows the counts of projects and tasks, and the Asana dashboard shows data.

Severity: major

## Log
- 2026-12-24 (main-session): created
- 2026-12-24 (main-session): backlog -> in_progress
- 2026-12-24 (main-session): in_progress -> in_review
- 2026-12-24 (main-session): Review of PR 467: the risk is high, because the change is about personal data (the Asana user ID is no longer read, and a row leaves the PII inventory). Label changed from risk:medium to risk:high.
- 2026-12-24 (main-session): Second review of PR 467 (APPROVE, 4 nits): the item text is corrected (risk:high, REQ-099, the field names), AIAD-488 has a note on its replaced criterion, and the never-store scan test now looks for the ID of an Asana user.
- 2026-12-24 (main-session): in_review -> done
