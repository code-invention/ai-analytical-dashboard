# AIAD-215: Write the encrypted nightly backup script and the restore procedure

**Story:** AIAD-73 · **Requirement IDs:** REQ-061, REQ-074, REQ-063 · **Labels:** devops · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Production data backups. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-108
**Branch:** `feat/AIAD-215-backup-script-restore-runbook` off `development`
**ADRs:** ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`)

## Goal
`deploy/backup.sh` dumps the Production database as `aiad_owner` (`pg_dump -Fc`), archives the uploads volume, encrypts both with `age` for the recipient key, uploads them to the EU off-site storage, applies retention (14 daily, 8 weekly), and emails IT Operations on failure; `deploy/restore.sh` restores into a temporary `aiad-restore` Compose project with a memory limit and reports the duration.

## Context
- Files to change or add:
  - `deploy/backup.sh`, `deploy/restore.sh`, `deploy/tests/*`
  - `docs/runbook/backup-restore.md`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-061`, `### REQ-074`, `### REQ-063`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Host-level secrets only (`BACKUP_*`, architecture §12), never in the app `.env` or the repo.
- Restore runs at night with Dev stopped (architecture §14 item 19).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a stub storage target, when the script runs, then an encrypted file and no plain dump leave the VM (REQ-061).
- [ ] Given a failed upload, when the script ends, then it exits non-zero and sends the alert (REQ-063).
- [ ] Given 30 daily files, when retention runs, then 14 daily and 8 weekly remain.
- [ ] Tests: Script tests with stubs; names contain REQ-061. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-061")`, or `REQ-061` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `bats deploy/tests || (cd deploy && python -m pytest -q tests)`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-215 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
