# AIAD-458: restore.sh fails on the current schema: pg_restore cannot set the owner of the curated views

**Story:** AIAD-73 · **Requirement IDs:** REQ-061, REQ-074, REQ-066 · **Labels:** devops · **Estimate:** M · **Sprint:** 3 (rank 3256)
**Risk:** risk:high — backup and restore of the database (infrastructure), and the owners, grants and row-level security policies of the restored data (tenant isolation). `deploy/restore.sh` is an always-check path. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-444 (it adds `deploy/tests/dry-restore.sh`)
**Branch:** `fix/AIAD-458-restore-curated-owner` off `development` · **Approx. changed lines:** 300 · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Bug details: `docs/backlog/items/AIAD-458.md`. Source: the AIAD-444 dry run on a real `pgvector/pgvector:pg16` database (Orchestrator, 2026-12-09). This task takes over "Done when" item 1 of AIAD-444 (a passing dry run with equal tables and row counts).

## Goal
`deploy/restore.sh` restores a backup of the current schema without an error. The restored database has the same tables and row counts as the source. It also has the same owners and privileges: schema owners and schema ACLs, relation owners and grants, function owners and EXECUTE grants, default privileges, and row-level security policies. The tenant isolation holds on the restored database.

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
- The dry-run harness today (`deploy/tests/dry-restore.sh`, final version of PR #382):
  - It seeds ONE synthetic tenant: `TENANT=dryrun`, one `app.tenant` row, then `aiad seed-synthetic --tenant dryrun --months 2`.
  - It compares only the table list and the row counts of `app`, `core` and `raw` (`counts.sql`). It compares no owner, no privilege and no policy.
  - It reads the restored database through a `docker` shim, just before `restore.sh` runs `docker compose -p aiad-restore down` (`restore.sh` removes its project at exit). Every new check on the restored database must run at the same point.
- AIAD-458 adds to the harness:
  - A SECOND synthetic tenant (tenant B): a second `app.tenant` row and a second `aiad seed-synthetic` run. Without it, the tenant-isolation probe cannot fail.
  - A privilege comparison that runs on the source and on the restored database (list in "Done when").
  - The tenant-isolation probe and its negative control on the restored database (see "Done when").
- Possible fixes (the engineer chooses one, proves it with the checks below, and writes the security reason for the choice in the PR body):
  1. Two `pg_restore` runs. `pg_restore` applies the ACL entries in a separate pass after the other entries, so the order of the entries in one `-L` list file does not change the order. Run 1 restores the schema entries and their ACL entries (a list file from `pg_restore -l`). Run 2 restores the rest with a list file that leaves those entries out. Then the CREATE grant on `curated` exists before `ALTER ... OWNER TO aiad_curated_owner`.
  2. A restore as the database superuser (`POSTGRES_USER` of the `db` container). The CREATE-on-schema rule does not block a superuser, and the restore keeps every owner and grant from the dump. Trade-off: the restore step uses the superuser credentials. They must not show in the output, a log or the PR.
  3. `--no-owner`, then an explicit reset of every owner to the source owner, from a list that the script reads from the dump (`pg_restore -l` or the TOC) and not from a hand-made list. The checks below must prove it.
  4. Another way that the engineer proves with the same checks.
- `--no-owner` alone is rejected: every object then belongs to the restoring role, and a view that belongs to `aiad_owner` (BYPASSRLS) can bypass row-level security.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; the AIAD-215 and AIAD-444 briefs (`docs/tasks/AIAD-215.md`, `docs/tasks/AIAD-444.md`); `docs/architecture.md` 3.2 and 3.3. Requirement text: `docs/requirements.md`, `### REQ-061`, `### REQ-074`, `### REQ-066`.

## Constraints
- The restored database has the SAME owners, privileges and row-level security policies as the source (the full list is in "Done when"). `--no-owner` alone is not acceptable.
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
- [ ] `deploy/tests/dry-restore.sh` also compares these catalog values between the source and the restored database. Any difference fails the script. The scope is the schemas `agent`, `app`, `core`, `curated` and `raw` (`agent` holds the chat checkpoint tables with their row-level security policies and the grants of migration 0024).
  - Schemas: `pg_namespace` (`nspname`, `nspowner`, `nspacl`).
  - Relations (tables, views, materialized views, sequences): `pg_class` (`relowner`, `relacl`), and the column grants (`pg_attribute.attacl`).
  - Functions (for example the SECURITY DEFINER functions in `app` and `core`): `pg_proc` (`proname` with the argument types, `proowner`, `proacl`).
  - Default privileges: every row of `pg_default_acl` (`defaclrole`, the schema, `defaclobjtype`, `defaclacl`).
  - Row-level security: `pg_policies`, and `relrowsecurity` and `relforcerowsecurity` of every table.
  - Compare names, not OIDs (`::regrole`, `::regnamespace`, `::regprocedure`). Sort the items of each ACL array before the comparison.
- [ ] The dry run seeds a second synthetic tenant (tenant B) next to `dryrun` (tenant A).
- [ ] The dry run runs one tenant-isolation probe on the restored database (REQ-066). As `aiad_app` with the settings of tenant A (`app.tenant_id`) and the Management role (`app.roles`), one curated view returns at least one row of tenant A and no row of tenant B. The engineer picks a view that has rows for the synthetic seed (for example `curated.v_billable_ratio`).
- [ ] Negative control (required; it proves that the probe can fail): the same probe query returns rows of BOTH tenants when the view belongs to the owner role. Run it as `aiad_owner` (a member of `aiad_curated_owner`) in one transaction on the restored database, after the comparison and the probe: `ALTER VIEW <view> OWNER TO aiad_owner`, the same tenant A and Management settings (`SET LOCAL`), the same probe query, then `ROLLBACK`. The view then runs with the rights of `aiad_owner` (BYPASSRLS), so the query must return rows of tenant B. If it returns no row of tenant B, the script fails. Note: a query as `aiad_owner` through the view with its correct owner is not a control. The view runs with the rights of its owner `aiad_curated_owner`, so the policies still apply.
- [ ] `deploy/tests/test_backup_restore.py` covers the new restore steps, and the tests pass.
- [ ] `docs/runbook/backup-restore.md` describes the new restore steps.
- [ ] shellcheck is clean for `deploy/*.sh` and `deploy/tests/*.sh`.
- [ ] End-to-end check: `bash deploy/tests/dry-restore.sh` passes. Paste its output summary, the comparison result, the probe and negative-control results and the restore JSON line in the PR body.
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-458 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
