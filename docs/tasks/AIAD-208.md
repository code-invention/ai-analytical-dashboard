# AIAD-208: Add daily retention jobs for the audit log and chat sessions (12 months)

**Story:** AIAD-94 · **Requirement IDs:** REQ-082, REQ-040, REQ-055 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Deletes audit and chat data. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-160, AIAD-162
**Branch:** `feat/AIAD-208-audit-chat-retention` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`)

## Goal
`app.purge_audit()` (SECURITY DEFINER, owner `aiad_owner`, EXECUTE for `aiad_worker` only) deletes audit entries older than `AUDIT_RETENTION_DAYS` (365); a daily job also deletes chat sessions and their checkpoints older than `CHAT_RETENTION_DAYS`.

## Context
- Files to change or add:
  - `backend/migrations/versions/<NNNN>_purge_audit.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
  - `backend/src/aiad/audit/retention.py`
  - `backend/tests/audit/test_retention.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-082`, `### REQ-040`, `### REQ-055`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: use the next free revision; `/sprint` gives the number in the delegation message. The head on `development` is 0045 on 2026-12-09. At rebase, set `down_revision` to the current head on `development`; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given back-dated rows of 366 and 364 days, when the job runs, then only the 366-day rows are gone (REQ-082).
- [ ] Given `aiad_app`, when it calls `app.purge_audit()`, then permission is denied.
- [ ] Tests: Integration tests; names contain REQ-082. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-082")`, or `REQ-082` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/audit/test_retention.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-208 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
