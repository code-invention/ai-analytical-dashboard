---
key: AIAD-458
type: bug
title: "restore.sh fails on the current schema: pg_restore cannot set the owner
  of the curated views"
status: done
parent: AIAD-73
labels:
  - devops
  - risk:high
  - sprint-3
estimate: M
rank: 3256
pr: "395"
---
Environment: AIAD-444 dry run on a real `pgvector/pgvector:pg16` database with synthetic data, 2026-12-09; `deploy/restore.sh` as on `development` (AIAD-215). The same failure applies to every environment, Production included.

## Steps to reproduce
1. Make a backup of a database at the current migration head with `deploy/backup.sh` (or `pg_dump -Fc` as `aiad_owner`).
2. Run `deploy/restore.sh <YYYYMMDD>` (or `bash deploy/tests/dry-restore.sh` from AIAD-444).

## Expected / Actual
Expected: the restore ends with the JSON line, and the restored database has the same tables, row counts, owners, grants and row-level security policies as the source (REQ-061, REQ-074).
Actual: `pg_restore --exit-on-error` stops with `ERROR: permission denied for schema curated` at `ALTER VIEW curated.v_billable_ratio OWNER TO aiad_curated_owner;`. The curated views belong to `aiad_curated_owner` (migration 0014 and later, added after AIAD-215). `ALTER ... OWNER TO` needs CREATE on the schema for the new owner, and `pg_restore` restores that grant after the objects. So a restore of the current schema fails.

An experiment with `--no-owner` made the dry run pass (48 tables, equal row counts). It is not committed and it is not the fix: views that belong to the restoring role (`aiad_owner`, BYPASSRLS) can bypass row-level security (`docs/architecture.md` 3.2 and 3.3).

Severity: critical (the monthly restore test and a real restore fail; REQ-074)

Linked story: AIAD-73, requirements: REQ-061, REQ-074, REQ-066

Brief: [docs/tasks/AIAD-458.md](../../tasks/AIAD-458.md) · Risk: risk:high (backup and restore of the database, infrastructure; tenant isolation of the restored data) · Estimate: M · Sprint: 3 (rank 3256, after AIAD-444) · Branch: `fix/AIAD-458-restore-curated-owner`

## Acceptance checks
- Given a synthetic database at the current migration head on `pgvector/pgvector:pg16`, when `bash deploy/tests/dry-restore.sh` runs, then `restore.sh` ends with its JSON line and the restore has the same tables and row counts as the source (REQ-061, REQ-074).
- Given the source and the restored database, when the dry run compares schema owners and ACLs, relation owners and grants, function owners and EXECUTE grants, default privileges and row-level security policies in `agent`, `app`, `core`, `curated` and `raw`, then it finds no difference.
- Given two synthetic tenants A and B in the restored database, when `aiad_app` with the settings of tenant A and the Management role reads a curated view, then it gets at least one row of tenant A and no row of tenant B; and when the same view belongs to `aiad_owner` in a rolled-back transaction, then the same query returns rows of tenant B (negative control, REQ-066).

## Areas likely touched
- `deploy/restore.sh`
- `deploy/tests/dry-restore.sh` (new in AIAD-444), `deploy/tests/test_backup_restore.py`
- `docs/runbook/backup-restore.md`

## Dependencies
- AIAD-444

## Log
- 2026-12-09 (planner): created from the AIAD-444 dry run (Orchestrator, 2026-12-09); it takes over "Done when" item 1 of AIAD-444
- 2026-12-09 (planner): PR #383 review fixes: acceptance checks added; the brief now requires a second synthetic tenant, a negative control for the isolation probe, and a wider privilege comparison, and it names the superuser restore and the two-run restore as options
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-10 (devops-engineer): ready -> in_progress
- 2026-12-10 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction): option 1, two pg_restore runs as aiad_owner (schemas and schema grants first, the rest second). Reason: it keeps every owner, grant, default privilege and policy from the dump, so the curated views stay with aiad_curated_owner and row-level security holds. It needs no superuser credential. Option 2 adds a superuser secret to the restore step. Option 3 and --no-owner alone give the restoring role (BYPASSRLS) the views.
- 2026-12-10 (devops-engineer): in_progress -> in_review
- 2026-12-10 (orchestrator): Bot review APPROVE on 3f8ab87d (PR #395). Orchestrator decision under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: fix option 1 (two pg_restore runs as aiad_owner: schema entries and their ACLs first, then the rest; owners, grants, default privileges and policies come from the dump; no superuser secret). The dry restore stays a manual check, not in CI. Tech Lead check lines: deploy/restore.sh, deploy/tests/dry-restore.sh and deploy/tests/test_backup_restore.py are always-check paths.
- 2026-12-10 (orchestrator): in_review -> done
