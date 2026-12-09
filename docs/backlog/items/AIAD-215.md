---
key: AIAD-215
type: task
title: Write the encrypted nightly backup script and the restore procedure
status: done
parent: AIAD-73
labels:
  - devops
  - risk:high
  - sprint-3
estimate: M
rank: 3250
---
## Goal
`deploy/backup.sh` dumps the Production database as `aiad_owner` (`pg_dump -Fc`), archives the uploads volume, encrypts both with `age` for the recipient key, uploads them to the EU off-site storage, applies retention (14 daily, 8 weekly), and emails IT Operations on failure; `deploy/restore.sh` restores into a temporary `aiad-restore` Compose project with a memory limit and reports the duration.

Brief: [docs/tasks/AIAD-215.md](../../tasks/AIAD-215.md) · Requirements: REQ-061, REQ-074, REQ-063 · Sprint: 3 · Branch: `feat/AIAD-215-backup-script-restore-runbook`

## Areas likely touched
- `deploy/backup.sh`, `deploy/restore.sh`, `deploy/tests/*`
- `docs/runbook/backup-restore.md`

## Acceptance checks
- Given a stub storage target, when the script runs, then an encrypted file and no plain dump leave the VM (REQ-061).
- Given a failed upload, when the script ends, then it exits non-zero and sends the alert (REQ-063).
- Given 30 daily files, when retention runs, then 14 daily and 8 weekly remain.

## Dependencies
- AIAD-108

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (devops-engineer): ready -> in_progress
- 2026-12-09 (devops-engineer): in_progress -> in_review
- 2026-12-09 (devops-engineer): PR: https://github.com/code-invention/ai-analytical-dashboard/pull/329 (in_review)
- 2026-12-09 (orchestrator): in_review -> done
