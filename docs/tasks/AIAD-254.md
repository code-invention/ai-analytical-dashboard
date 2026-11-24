# AIAD-254: Fix the two Alembic heads: chain 0005 after 0004

**Story:** AIAD-62 · **Requirement IDs:** none (build fix) · **Labels:** backend · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high (data migration). Only the Tech Lead merges the PR (ADR-014). It is the first merge in the queue.
**Depends on:** AIAD-118 (done), AIAD-122 (done)
**Branch:** `fix/AIAD-254-alembic-single-head` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`development` has one Alembic head again. CI `backend` and the Dev deploy are green.

## Context
- #59 (AIAD-118) added `0004_core_crm_issues_docs.py` with `down_revision = "0003"`. #63 (AIAD-122) added `0005_auth_session_functions.py` with `down_revision = "0003"` too. Both merged on 2026-11-23, so `development` (c29e611) has two heads.
- Effect: the `ci` push run fails ("Multiple head revisions are present"), and the Dev deploy of c29e611 failed at the migrate step. Every branch that merges `origin/development` gets a red `backend` job.
- Database state: the Dev deploy of 1d324c8 succeeded, so Dev is at revision 0004. The deploy of c29e611 failed before it applied 0005. No environment has 0005 applied. Staging deploys from `main` and has neither. Therefore it is safe to change the `down_revision` of 0005.
- Open PR #72 (AIAD-123) adds `0006` as a merge migration with `down_revision = ("0004", "0005")`. After this fix merges, #72 must change 0006 to `down_revision = "0005"`. Do not touch #72 in this task.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Changes
1. Check that 0005 does not depend on anything that 0004 changes, and that 0004 does not depend on 0005 (objects, grants, schemas).
2. Set `down_revision = "0004"` in `backend/migrations/versions/0005_auth_session_functions.py`. Do not change 0004 or any other merged migration. Do not add a merge migration.
3. If no test asserts a single head yet, add one that fails when `ScriptDirectory.get_heads()` returns more than one head (check `backend/tests/db/test_migration_heads.py` first; reuse it if it exists).

## Done when
- `uv run alembic heads` prints exactly one head, 0005.
- On PostgreSQL 16 + pgvector: `alembic upgrade head`, then `alembic downgrade base`, then `alembic upgrade head` all succeed. Also `upgrade 0004` then `upgrade head` succeeds (the Dev path).
- The full backend lint and test commands from `project/project.yaml` pass, including the DB tests.
- The PR is labelled `risk:high` and states the Dev database state from Context.
