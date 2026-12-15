---
key: AIAD-481
type: task
title: "External: IT Operations reviews the operations runbook and restores a
  backup with it alone (before Gate 4)"
status: ready
parent: AIAD-77
labels:
  - devops
  - risk:high
  - sprint-3
  - external
estimate: S
rank: 3321
---
## Goal
IT Operations confirms that the operations runbook is correct and complete: a person who has only `docs/runbook/` can restore a backup. Due before Gate 4 (Tech Lead 2026-12-15).

Brief: [docs/tasks/AIAD-481.md](../../tasks/AIAD-481.md) · Requirements: REQ-074, REQ-065 · Sprint: 3 · Owner: IT Operations (external)

## Areas likely touched
- None (no repository file). Findings become fix tasks.

## Acceptance checks
- IT Operations reviewed every page of `docs/runbook/` (REQ-065).
- IT Operations completed a restore with the runbook and no other source, and recorded the duration against the RTO of 1 business day (REQ-074).
- Each finding is a fix task in the tracker.
- IT Operations confirms in a comment on this item.

## Dependencies
- AIAD-222

## Log
- 2026-12-15 (orchestrator): created
- 2026-12-15: Correct with the document review (PR #417 review 4, findings 1 to 3): deploy.md must say that deploy/README.md lists nine keys without data and worker; deploy.md must name the Dev and Staging workflows for AIAD_HOST and AIAD_KNOWN_HOSTS, and AIAD_PROD_HOST and AIAD_PROD_KNOWN_HOSTS for Production; backup-restore.md must run the region check and the restore block as the cron user in a subshell.
- 2026-12-15: backlog -> ready (dependencies done)
