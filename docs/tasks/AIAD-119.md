# AIAD-119: Build the synthetic data generator for tests and the eval tenant

**Story:** AIAD-90 · **Requirement IDs:** REQ-078, REQ-066, REQ-077 · **Labels:** qa · **Estimate:** M · **Sprint:** 1
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-118, AIAD-116
**Branch:** `test/AIAD-119-synthetic-data-generator` off `development`
**ADRs:** ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`), ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
A deterministic generator (`aiad seed-synthetic --tenant <key> --months 24 --scale small|perf`) fills `core` with synthetic people, teams, clients, projects, time entries, invoices, deals, issues and TeamOS-like pages for any tenant, so that tests, the isolation suite, the `eval` tenant and the performance test use no real data.

## Context
- Files to change or add:
  - `backend/src/aiad/synthetic/generator.py`, `backend/src/aiad/cli.py` (Typer or argparse command `seed-synthetic`)
  - `backend/tests/fixtures/` (pytest fixtures that call the generator)
  - `backend/tests/synthetic/test_generator.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-078`, `### REQ-066`, `### REQ-077`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Fixed random seed; obviously fake names (for example "Synthetic Person 042", `@example.invalid`).
- Optional flag `--with-never-store` adds never-store values to raw payload fixtures for the scan test (REQ-077).
- Runs as `aiad_worker` through the tenant context.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the same seed, when the generator runs twice, then the row sets are equal.
- [ ] Given `--scale perf`, when it runs for 3 tenants, then it creates 24 months per tenant at the sizes of architecture §3.1.
- [ ] Tests: Unit tests for determinism and scale; names contain REQ-078. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-078")`, or `REQ-078` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/synthetic`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-119 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
