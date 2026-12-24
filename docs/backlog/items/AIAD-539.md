---
key: AIAD-539
type: bug
title: The Asana first import still fails on Dev, and the access test does not
  name the permission that Asana asks for
status: done
parent: AIAD-488
labels:
  - backend
  - risk:medium
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/466
---
Environment: dev; deploy `b13243df` (2026-12-24). The tenant with the Asana sign-in. Found by the main session in the data status of the `deploy-dev` log, 2026-12-24.

Requirements: REQ-090, REQ-098, REQ-077 · Risk: risk:medium

## Steps to reproduce
1. Connect Asana with "Connect with Asana" and select projects.
2. Let the first import run (it starts at the end of the business hours).
3. Read the data status after the run.

## Expected / Actual
- Expected: the first import stores the selected projects and their tasks. If Asana refuses a request, the Admin can see why.
- Actual: the first import failed again on 2026-12-23 with `SourceAccessRejected`. The source has no record. All five tries of the job ran after the deploy of AIAD-527 (`4abb890f`), so the section field was not the cause, or not the only cause. The nightly reconciliation succeeds: it reads the same projects and tasks with `opt_fields=gid` only.
- The cause is not known. AIAD keeps only the error class of a failed run (REQ-077), and the access test gives the failure class and the entity type only.
- Facts from the public Asana API description (`Asana/openapi`, read 2026-12-24): the field tables of "Get a project" and "Get a task" list no additional scope for a field that AIAD asks for. The `opt_fields` list of "Get multiple tasks" has `assignee` and `projects`, not `assignee.gid` and `projects.gid`. Asana staff state that `assignee.email` fails with a 403 without the scope `users:read`, and that a 403 for a missing scope names the scope. The sign-in asks for no user scope. So `assignee.gid` is the first suspect, but this is not proven.
- No field changes in this task. A request for `assignee` without a sub-field can make Asana return more of the user record. That is a decision for the Tech Lead.

## Fix
- The access test takes the permission names that the answer of a refused read (403) lists, and the message names them. It takes only names of the form `name:read`, `name:write` or `name:delete`, five at most, and no other text of the answer.
- The Asana access test reads the task with `completed_since`, as the first import does. The test then sends the task request of the first import, with `limit=1`.

## Acceptance checks
- Given a 403 whose answer lists permission names, when the test result shows, then the message names the entity type and these permissions, and tells the Admin to contact IT Operations (REQ-090).
- Given a 403 without a permission name, then the message does not change.
- Given an answer with a secret, an ID, an address or other text, then none of it reaches the result, the message or the log (REQ-077, REQ-070).
- Given the Asana access test with a selected project, then the task request has the `opt_fields` and the `completed_since` of the first import (REQ-098).

## Check on Dev (Tech Lead)
- Select "Test again" on the Asana card. A refused read then names the permission that Asana asks for. A passed test means that the cause is not in the task fields.

Severity: major

## Log
- 2026-12-24 (main-session): created
- 2026-12-24 (main-session): backlog -> in_progress
- 2026-12-24 (main-session): in_progress -> in_review
- 2026-12-24 (main-session): Review of PR 466 (APPROVE on 18e17b03). Finding 1: this bug item is the brief of the task, as for AIAD-527; it holds the fix and the acceptance checks, so no file docs/tasks/AIAD-539.md exists. Finding 2 (a word that crosses the 2000-character limit gave a wrong name): fixed. Finding 3 (a permission name with a dot, for example workspace.typeahead:read, does not count): not changed, the form name:read is the rule of this item; a refusal for such a name keeps the message without a name. Tech Lead checks of the review: the new REQ-090 criterion (confirm or reverse), and the message can show up to five permission names from the answer of any source.
- 2026-12-24 (main-session): in_review -> done
