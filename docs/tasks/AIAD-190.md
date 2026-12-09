# AIAD-190: Sync GitHub repositories, pull requests and commits through the connector contract (Could, if confirmed)

**Story:** AIAD-57 · **Requirement IDs:** REQ-045, REQ-058 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Adds tables through a data migration and stores PR and commit authors, which is personal data (PR #6 review).
**Depends on:** AIAD-188, AIAD-130, AIAD-128
**Branch:** `feat/AIAD-190-github-activity-connector` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
A `connectors/github` module implements the contract for repositories, pull requests and commits with the fields decided in OQ-29.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/github/*`
  - migration for the tables
  - `backend/tests/connectors/github/test_github.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-045`, `### REQ-058`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Starts only after the go decision (AIAD-188).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given GitHub access, when the connector runs, then repositories, PRs and commits are stored and the run shows in the sync overview (REQ-045, REQ-058).
- [ ] Every new table has `tenant_id`, RLS enabled and forced, and policies per role; the tenant isolation suite (AIAD-120) covers it (REQ-066).
- [ ] The PII inventory in `docs/architecture.md` lists the stored PR and commit author fields.
- [ ] Tests: Integration tests with synthetic fixtures; names contain REQ-045. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-045")`, or `REQ-045` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/github`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-190 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
