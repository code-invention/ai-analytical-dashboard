---
key: AIAD-222
type: task
title: "Write the operations runbook: deploy, rollback, backup and restore,
  alerts, onboarding"
status: in_review
parent: AIAD-77
labels:
  - docs
  - risk:low
  - sprint-3
estimate: M
rank: 3320
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/417
---
## Goal
`docs/runbook/` covers deploy per environment, rollback by previous SHA, migrations, backup and monthly restore test (with RTO timing), alerts and their response, uptime report, secret rotation at handover, and tenant onboarding.

Brief: [docs/tasks/AIAD-222.md](../../tasks/AIAD-222.md) · Requirements: REQ-065, REQ-074, REQ-061, REQ-063, REQ-085, REQ-079 · Sprint: 3 · Branch: `docs/AIAD-222-operations-runbook`

## Areas likely touched
- `docs/runbook/README.md`, `deploy.md`, `backup-restore.md`, `alerts.md`, `onboarding.md`

## Acceptance checks
- Moved to AIAD-481 (Tech Lead 2026-12-15): the document review and the restore walk-through by IT Operations (REQ-074). They are not done. They are due before Gate 4.
- `docs/runbook/` covers every topic of the Goal and describes the code as it is.

## Dependencies
- AIAD-215
- AIAD-209
- AIAD-211

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): Brief: the EU-region check command for the backup bucket in docs/runbook/backup-restore.md is added to the scope (PR #329 review, finding 1).
- 2026-12-09 (planner): REQ-079 added to the brief header and the item, because the Done when cites it for the EU-region check (PR #345 review, finding 4).
- 2026-12-10 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-15 (orchestrator): ready -> in_progress
- 2026-12-15 (orchestrator): in_progress -> in_review
- 2026-12-15 (orchestrator): Open for people: the document review by IT Operations and a restore walk-through by IT Operations (REQ-074). No script or tested procedure restores a backup into a live Production stack; restore.sh is a test only.
- 2026-12-15 (orchestrator): Tech Lead 2026-12-15 (relayed by the main session): merge after the Bot APPROVE and green CI. The document review and the restore walk-through by IT Operations move to the external item AIAD-481, due before Gate 4. They are not done.
