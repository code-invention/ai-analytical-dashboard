---
key: AIAD-527
type: bug
title: The Asana first import fails with SourceAccessRejected, and the card
  hides the cause
status: done
parent: AIAD-488
labels:
  - backend
  - frontend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/451
---
Environment: dev; deploy `485f7d66` (2026-12-23). Tenant with the Asana sign-in. Found by the Tech Lead on the Data sources page, 2026-12-23.

Requirements: REQ-098, REQ-088, REQ-090, REQ-077 · Risk: risk:high · Branch: `fix/AIAD-527-asana-import-scope`

## Steps to reproduce
1. Connect Asana with "Connect with Asana" and select projects.
2. Wait for the first import (after business hours).
3. Open Admin > Data sources the next day.

## Expected / Actual
- Expected: the first import stores the selected projects and their tasks. When an import fails, the card names the cause.
- Actual: the card says "Connected" and "Sync failed" with "No records yet" and "The import stopped. It continues where it stopped." The data status of the Dev deploy shows the backfill `failed` on 2026-12-22 17:07 UTC with `SourceAccessRejected` (a 403 from Asana, or a refused refresh) and 0 records. The nightly reconcile passed on 2026-12-23 01:00 UTC with the same access: it reads IDs only. The backfill also reads `memberships.section.name`. Asana support said on 2025-09-05 that the sections scopes are not available to OAuth apps, so this field is the likely cause.
- The card text is wrong too: the newest run (the reconcile) passed, so the card has no cause to show and shows a fixed sentence. Nothing restarts the import on its own, so "It continues where it stopped" is not true.

## Fix
- The task fields: `projects.gid` in place of `memberships.project.gid` and `memberships.section.name`. AIAD stores no section name (REQ-098 changed).
- The access test reads the project and the task with the fields of the sync, so a field that the access cannot read fails the test and not the first import.
- `firstImport.message` holds the cause of the failed backfill. The card shows it. The fallback sentence says only that the import stopped.

## Acceptance checks
- Given a task with `projects` and `memberships`, when AIAD maps it, then it stores the IDs of the selected projects and no section name (REQ-098, REQ-077).
- Given the Asana access test, then it requests the project and the task with the opt_fields of the sync (REQ-090).
- Given a failed backfill and a later successful reconcile, then the card is Connected, and `firstImport.message` and the card name the cause of the failed backfill (REQ-088).
- After the merge and the Dev deploy: "Try again" on the Asana card, then the first import ends `success` with records (Tech Lead check on Dev).

Severity: major

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): Tech Lead decision 2026-12-23 (main session): after the cause analysis, the Tech Lead chose the recommended fixes, which include that AIAD no longer reads or stores the section name of an Asana task (REQ-098 narrowed), and said: do all in one PR. Bot review of f3cc5f02: APPROVE, risk raised to risk:high (personal-data area); findings 3 (architecture 5.3 access-test wording) and 5 (no brief) go to AIAD-528 and the PR text.
- 2026-12-23 (main-session): in_review -> done
