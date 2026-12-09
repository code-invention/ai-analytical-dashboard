# AIAD-444: Prove the backup and restore scripts on a real PostgreSQL 16 container and add them to the CI shellcheck step

**Story:** AIAD-73 · **Requirement IDs:** REQ-061, REQ-074, REQ-063 · **Labels:** devops · **Estimate:** M · **Sprint:** 3 (rank 3255)
**Risk:** risk:high — backup and restore of the database (infrastructure), and a change in `.github/workflows/ci.yml`. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-215 (done)
**Branch:** `test/AIAD-444-dry-restore-pg16` off `development` · **Approx. changed lines:** 220 · **Tokens:** ≈1.3M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Source: PR #329 review (APPROVE on e099a301), finding 2 and the `Tech Lead check:` line on the dry restore.

## Goal
One command runs a dry backup and restore against a real `pgvector/pgvector:pg16` database with synthetic data and proves the result. CI runs shellcheck on every script under `deploy/`.

## Context
- Scripts under test (AIAD-215, do not change their behaviour):
  - `deploy/backup.sh`: `pg_dump -Fc` as `aiad_owner` through `docker compose exec -T db`, the uploads archive through `docker compose exec -T api`, both encrypted with `age`, then `aws s3` upload and retention. Settings: `AIAD_STACK_DIR`, the `BACKUP_*` variables, `BACKUP_ENDPOINT_URL` for a non-AWS S3 endpoint (line 38).
  - `deploy/restore.sh <YYYYMMDD>`: downloads, decrypts with `BACKUP_IDENTITY_FILE`, restores into the compose project `aiad-restore`, prints a JSON line with `backupAgeHours` and `durationSeconds`, and runs `down -v`. It refuses to run while the compose project `${AIAD_DEV_PROJECT:-aiad-dev}` runs (line 20).
  - Unit tests with stubs: `deploy/tests/test_backup_restore.py`. Runbook: `docs/runbook/backup-restore.md`.
- New file `deploy/tests/dry-restore.sh` (bash, `set -euo pipefail`, cleanup in an EXIT trap):
  1. Make a throwaway work directory and a throwaway `age` key pair (`age-keygen`). Never use a real key.
  2. Start a source stack from `deploy/compose.yaml` with the e2e override (`deploy/compose.e2e.yaml`, as the CI `e2e-stack` job does, `--env-file deploy/.env.example`) under its own project name, and load synthetic data with `aiad seed-synthetic` (`backend/src/aiad/cli.py`), run in the `api` or `migrate` container of that stack. Put one synthetic file into the uploads directory.
  3. Start an S3 stub with a permissive licence, for example the `motoserver/moto` image (Apache-2.0). Do not use MinIO (AGPL-3.0). Set `BACKUP_ENDPOINT_URL` to it and create the bucket.
  4. Run `deploy/backup.sh` against the source stack. Check that every object in the bucket is `age`-encrypted (header `age-encryption.org/v1`) and that no plain dump is in the work directory.
  5. Stop the source stack, run `deploy/restore.sh <today>`, and compare the table list and the row count per table of `app`, `core` and `raw` with the source counts saved in step 2. Print the JSON line of the restore.
  6. Remove every container, volume and network that the script made.
- CI: in `.github/workflows/ci.yml` (line 59, step "Lint deploy scripts (shellcheck)"), change the command to `shellcheck deploy/*.sh deploy/db-init/*.sh deploy/tests/*.sh`. If CI fails on the info note SC2016 at `restore.sh` lines 40-41, add `# shellcheck disable=SC2016` above those lines with a reason (the single quotes are on purpose). If shellcheck reports a finding in `deploy/db-init/01-roles.sh`, fix it without a change of behaviour, or disable that one rule with a reason. `.github/` is an always-check path, not a Tech Lead merge path. The agent token has no Workflows permission: commit the change locally, and the Tech Lead pushes the branch (ADR-014).
- Running the dry run in CI is out of scope (see below). The evidence is a local run.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; the AIAD-215 brief (`docs/tasks/AIAD-215.md`). Requirement text: `docs/requirements.md`, `### REQ-061`, `### REQ-074`, `### REQ-063`.

## Constraints
- Synthetic data only (ADR-008, REQ-078). The repository is public: no real host, bucket, key, tenant, client or person name, no ID and no secret in the script, the docs, this PR or a log.
- No change to the behaviour of `backup.sh` or `restore.sh`. If the dry run finds a defect, write it in the PR body and tell the Orchestrator; a fix is a separate bug.
- Decision 2026-12-09 (Orchestrator under the standing instruction of the Tech Lead, `docs/plan.md`; not a decision that the Tech Lead took in person): the dry run found a defect. `restore.sh` cannot restore the current schema, because `pg_restore` cannot set the owner of the curated views. The fix is the separate bug AIAD-458. This task merges with the dry run that fails at step 5 on record. "Done when" item 1 (the restore has the same tables and row counts) and the end-to-end check move to AIAD-458, whose acceptance check is a passing `bash deploy/tests/dry-restore.sh`. All other "Done when" items stay with this task.
- Run it on a machine with Docker. Do not run it on the Dev VM: `restore.sh` refuses while Dev runs, and the Dev stack must keep running.
- No new runtime dependency; test images only, with permissive licences (no GPL-3.0, AGPL-3.0 or SSPL).
- One PR into `development`, Conventional Commits (`test(deploy): …`), under 400 changed lines.
- The `.github/workflows/ci.yml` change and `deploy/tests/dry-restore.sh` are always-check paths (list in the `code-host` skill). Touch no Tech Lead merge path.

## Out of scope
- A CI job that runs the dry restore (a later devops task if the Tech Lead wants it).
- The go-live and monthly restore tests on Production (AIAD-216, external).
- The EU-region check command in the runbook (AIAD-222).

## Done when
- [ ] Given a synthetic database on `pgvector/pgvector:pg16`, when `deploy/tests/dry-restore.sh` runs, then the restore has the same tables and row counts as the source, and every uploaded object is encrypted (REQ-061, REQ-074). Paste the output summary and the restore JSON line in the PR body.
- [ ] Given a backup with a broken upload target, when the dry run runs, then `backup.sh` exits non-zero and the script reports it (REQ-063).
- [ ] The CI shellcheck step checks every `deploy/*.sh`, `deploy/db-init/*.sh` and `deploy/tests/*.sh` file and passes.
- [ ] `docs/runbook/backup-restore.md` names the dry run in one short section (how to run it, what it proves).
- [ ] End-to-end check: `bash deploy/tests/dry-restore.sh`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014). The Tech Lead pushes the branch (workflow file, ADR-014).
- [ ] Item AIAD-444 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
