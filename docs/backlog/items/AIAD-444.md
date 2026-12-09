---
key: AIAD-444
type: task
title: Prove the backup and restore scripts on a real PostgreSQL 16 container
  and add them to the CI shellcheck step
status: done
parent: AIAD-73
labels:
  - devops
  - risk:high
  - sprint-3
estimate: M
rank: 3255
pr: "382"
---
## Goal
A repeatable dry run proves that `deploy/backup.sh` and `deploy/restore.sh` (AIAD-215) work against a real `pgvector/pgvector:pg16` database with synthetic data: backup, encrypted upload to a local S3 stub, download, restore, and the same row counts. CI runs shellcheck on both scripts.

Why: the AIAD-215 tests use stub `docker`, `age` and `aws` only. The PR #329 review (APPROVE on e099a301) asks for a dry restore on a real PostgreSQL 16 before the go-live restore test of AIAD-216 (REQ-074), and for both scripts in the CI shellcheck step (finding 2; CI runs shellcheck on `deploy/deploy.sh` only).

Brief: [docs/tasks/AIAD-444.md](../../tasks/AIAD-444.md) · Requirements: REQ-061, REQ-074, REQ-063 · Risk: risk:high (backup and restore of the database: infrastructure; a CI workflow change) · Estimate: M (≈220 lines, ≈1.3M tokens) · Sprint: 3 (rank 3255) · Branch: `test/AIAD-444-dry-restore-pg16`

The change in `.github/workflows/ci.yml` is a workflow path: the engineer commits it locally, the Tech Lead pushes the branch (ADR-014), and the PR merges as a batch of one.

## Areas likely touched
- `deploy/tests/dry-restore.sh` (new), `deploy/tests/README.md` or a section in `docs/runbook/backup-restore.md`
- `.github/workflows/ci.yml` (the shellcheck step, line 59)

## Acceptance checks
- Given a synthetic database on `pgvector/pgvector:pg16`, when the dry run runs backup and restore, then the restore project has the same tables and row counts, and only encrypted files reached the S3 stub (REQ-061, REQ-074).
- Given the CI shellcheck step, then it checks `deploy/deploy.sh`, `deploy/backup.sh`, `deploy/restore.sh` and the new script.

## Dependencies
- AIAD-215

## Log
- 2026-12-09 (planner): created from the PR #329 review (finding 2 and the `Tech Lead check:` line on the dry restore)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (devops-engineer): ready -> in_progress
- 2026-12-09 (planner): brief: ci.yml is an always-check path; deploy/db-init/*.sh added to the shellcheck command (PR #345 review, findings 2 and 6; brief changed in PR #374)
- 2026-12-09 (orchestrator): Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md): the dry run found a defect, restore.sh cannot restore the current schema (pg_restore cannot set the owner of the curated views). The fix is the separate bug AIAD-458. This task merges with the failing step 5 on record; Done-when item 1 and the end-to-end check move to AIAD-458.
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
