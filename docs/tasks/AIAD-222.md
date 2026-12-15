# AIAD-222: Write the operations runbook: deploy, rollback, backup and restore, alerts, onboarding

**Story:** AIAD-77 · **Requirement IDs:** REQ-065, REQ-074, REQ-061, REQ-063, REQ-085, REQ-079 · **Labels:** docs · **Estimate:** M · **Sprint:** 3
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-215, AIAD-209, AIAD-211
**Branch:** `docs/AIAD-222-operations-runbook` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
`docs/runbook/` covers deploy per environment, rollback by previous SHA, migrations, backup and monthly restore test (with RTO timing), alerts and their response, uptime report, secret rotation at handover, and tenant onboarding.

## Context
- Files to change or add:
  - `docs/runbook/README.md`, `deploy.md`, `backup-restore.md`, `alerts.md`, `onboarding.md`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-065`, `### REQ-074`, `### REQ-061`, `### REQ-063`, `### REQ-085`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Document the operator CLI commands that run as `aiad_owner` (BYPASSRLS) during tenant onboarding: `aiad tenant-groups set` (AIAD-124) and `aiad excluded-pages import <tenant> <file>` (AIAD-135: one `<pageId>` per line, `#` comments and blank lines skipped; a line with text after the page ID is rejected (exit 1); exit 1 for an unknown tenant, a bad line or a file with no page IDs; exit 2 for an empty tenant).
- `docs/runbook/backup-restore.md` exists since AIAD-215 (PR #329). Its install step (line 26) asks for an EU-region check of the backup bucket but gives no command. Add it: `aws s3api get-bucket-location --bucket <bucket>` (with `--endpoint-url "$BACKUP_ENDPOINT_URL"` when that variable is set), and list the values that count as EU (for AWS a `LocationConstraint` that starts with `eu-`; for another S3 provider, its EU region names from its documentation). Source: PR #329 review (APPROVE on e099a301), finding 1; added 2026-12-09.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- Moved to AIAD-481 (Tech Lead 2026-12-15): the restore walk-through by IT Operations with the runbook alone (REQ-074). It is due before Gate 4.
- [ ] `docs/runbook/backup-restore.md` gives the command for the EU-region check of the backup bucket and the values that count as EU (REQ-079, REQ-061).
- Moved to AIAD-481 (Tech Lead 2026-12-15): the docs review by IT Operations. It is due before Gate 4.
- [ ] Tests: Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-065")`, or `REQ-065` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `test -f docs/runbook/README.md && grep -q "restore" docs/runbook/backup-restore.md`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-222 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
