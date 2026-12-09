# AIAD-458: restore.sh fails on the current schema: pg_restore cannot set the owner of the curated views

**Story:** AIAD-73 · **Requirement IDs:** REQ-061, REQ-074, REQ-066 · **Labels:** devops · **Estimate:** M · **Sprint:** 3 (rank 3256)
**Risk:** risk:high — backup and restore of the database (infrastructure), and the owners, grants and row-level security policies of the restored data (tenant isolation). `deploy/restore.sh` is an always-check path. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-444 (it adds `deploy/tests/dry-restore.sh`)
**Branch:** `fix/AIAD-458-restore-curated-owner` off `development` · **Approx. changed lines:** 250 · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Bug details: `docs/backlog/items/AIAD-458.md`. Source: the AIAD-444 dry run on a real `pgvector/pgvector:pg16` database (Orchestrator, 2026-12-09). This task takes over "Done when" item 1 of AIAD-444 (a passing dry run with equal tables and row counts).

## Goal
`deploy/restore.sh` restores a backup of the current schema without an error. The restored database has the same tables, row counts, object owners, grants and row-level security policies as the source, and the tenant isolation holds on it.

## Context
- The failure: `pg_restore --exit-on-error` (`deploy/restore.sh`, the `age -d ... | dc exec -T db sh -c '... pg_restore ...'` line) stops with `ERROR: permission denied for schema curated` at `ALTER VIEW curated.v_billable_ratio OWNER TO aiad_curated_owner;`.
- The cause: the curated views belong to `aiad_curated_owner` (migration `backend/migrations/versions/0014_curated_hours.py`, `SET LOCAL ROLE aiad_curated_owner` before the views; later migrations, for example 0032 and 0050, follow the same pattern). These views came after AIAD-215 wrote `restore.sh`. `ALTER ... OWNER TO` needs CREATE on the schema for the new owner. `pg_restore` restores the schema grants after the objects, so the owner change comes too early.
- Why the views have their own owner: `docs/architecture.md` 3.2 (last bullet) and 3.3 (roles table). A view runs with the rights of its owner. `aiad_curated_owner` has no BYPASSRLS and does not own the base tables, so the FORCE RLS policies (for example `tenant_management_read ... TO aiad_curated_owner` in migration 0014) limit every view to the current tenant and the Management role. `aiad_owner` owns the tables and has BYPASSRLS. A view that belongs to `aiad_owner` returns the rows of all tenants to `aiad_app` and `aiad_ai`.
- An experiment with `pg_restore --no-owner` made the dry run pass (48 tables, equal row counts), but every object then belongs to the restoring role. It was not committed.
- The restore runs as `aiad_owner` into a new `db` container of the Compose project `aiad-restore`. The roles come from `deploy/db-init/01-roles.sh` at the first start of the container.
- Files to change:
  - `deploy/restore.sh`
  - `deploy/tests/dry-restore.sh` (AIAD-444)
  - `deploy/tests/test_backup_restore.py` (stub tests; today `test_req_061_req_074_restore_reports_duration_and_removes_project` asserts the exact `pg_restore` command line)
  - `docs/runbook/backup-restore.md` (section "Restore test (go-live, then monthly)", step 3)
- Possible fixes (the engineer chooses and proves one):
  1. A restore in passes: restore the schema and the grants (for example `pg_restore --section=pre-data` with a list file from `pg_restore -l`, the ACL entries first) before the owner changes and the data.
  2. `--no-owner`, then an explicit reset of every owner to the source owner, from a list that the script reads from the dump (`pg_restore -l` or the TOC) and not from a hand-made list. The check below must prove it.
  3. Another way that the engineer proves with the same check.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; the AIAD-215 and AIAD-444 briefs (`docs/tasks/AIAD-215.md`, `docs/tasks/AIAD-444.md`); `docs/architecture.md` 3.2 and 3.3. Requirement text: `docs/requirements.md`, `### REQ-061`, `### REQ-074`, `### REQ-066`.

## Constraints
- The restored database has the SAME owners, grants and row-level security policies as the source. `--no-owner` alone is not acceptable.
- No change of the backup format (`pg_dump -Fc` as `aiad_owner` in `deploy/backup.sh`) without need. If a change is needed, say why in the PR body; old backups must still restore.
- Synthetic data only (ADR-008, REQ-078). The repository is public: no real host, bucket, key, tenant, client or person name, no ID and no secret in the scripts, the docs, this PR or a log.
- Do not run the dry run on the Dev VM (`restore.sh` refuses while Dev runs).
- shellcheck stays clean for every changed script.
- `deploy/restore.sh` and `deploy/tests/` are always-check paths. Touch no Tech Lead merge path.
- One PR into `development`, Conventional Commits (`fix(deploy): …`), under 400 changed lines.

## Out of scope
- A CI job that runs the dry restore.
- The go-live and monthly restore tests on Production (AIAD-216, external).
- Other changes to `deploy/backup.sh`.

## Done when
- [ ] Given a synthetic database at the current migration head on `pgvector/pgvector:pg16`, when `deploy/tests/dry-restore.sh` runs, then `restore.sh` ends with its JSON line, and the restore has the same tables and row counts as the source (REQ-061, REQ-074). This is "Done when" item 1 of AIAD-444.
- [ ] `deploy/tests/dry-restore.sh` also compares, between source and restore: the owner of every object in `curated` (views and tables), the grants (`information_schema.role_table_grants` or `pg_class.relacl` for `app`, `core`, `curated`, `raw`), and the policies (`pg_policies`). Any difference fails the script.
- [ ] The dry run runs one tenant-isolation probe on the restored database: as `aiad_app` with the settings of tenant A and the Management role, one curated view returns no row of tenant B (REQ-066).
- [ ] `deploy/tests/test_backup_restore.py` covers the new restore steps, and the tests pass.
- [ ] `docs/runbook/backup-restore.md` describes the new restore steps.
- [ ] shellcheck is clean for `deploy/*.sh` and `deploy/tests/*.sh`.
- [ ] End-to-end check: `bash deploy/tests/dry-restore.sh` passes. Paste its output summary, the comparison result and the restore JSON line in the PR body.
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-458 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
