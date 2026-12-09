# AIAD-213: Load and run the management evaluation set per onboarded tenant on Staging

**Story:** AIAD-92 · **Requirement IDs:** REQ-080, REQ-041, REQ-078 · **Labels:** backend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:high — Real management questions and answers on Staging. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-172, AIAD-174 (both done). The Staging run waits for AIAD-150 and moved to the external item AIAD-448.
**Tech Lead decision (2026-12-09, relayed by the Orchestrator):** build and merge the code now, with tests on synthetic fixtures. The first run on Staging with the management question set cannot happen yet (no Staging stack, AIAD-150 open). The external item AIAD-448 (Tech Lead and IT Operations) holds that run.
**Scope note (MOCO scope, Management 2026-11-30):** Management questions on deferred metrics (utilization, budget burn, revenue, revenue forecast, project margin, unbilled hours) expect the answer that AIAD does not have this data yet (OQ-48 decided, Tech Lead 2026-11-30).
**Branch:** `feat/AIAD-213-management-eval-set-staging` off `development`
**ADRs:** ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`), ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`)

## Goal
`aiad eval-cases import --tenant <key> <file>` loads the COO-confirmed cases into `app.eval_case` (tenant-scoped, RLS) on Staging only; the Staging deploy runs them per onboarded tenant; results keep no answer text. This task builds and tests the code with synthetic fixtures. The real run on Staging is AIAD-448.

## Context
- Files to change or add:
  - `backend/src/aiad/eval/import_cases.py`, `backend/src/aiad/cli.py`
  - `backend/tests/eval/test_import_cases.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-080`, `### REQ-041`, `### REQ-078`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The case file never enters the repository, a ticket or a prompt (REQ-078); IT Operations or the Tech Lead runs the import on the VM.
- The import refuses to run when `AIAD_ENV` is not `staging`.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given `AIAD_ENV=dev`, when import runs, then it exits 1 (REQ-078).
- [ ] Given a synthetic case file for two synthetic tenants and `AIAD_ENV=staging` in the test, when the import and the Staging eval step run, then each tenant has a management-set result, a score >= 90% passes and a lower score fails, and no result row keeps answer text (REQ-080, REQ-078). The tests use a fake AI provider and synthetic fixtures only.
- [ ] The run on the real Staging stack with the management question set is not part of this task: the external item AIAD-448 holds it (Tech Lead decision 2026-12-09).
- [ ] Tests: Unit tests with a synthetic case file; names contain REQ-080. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-080")`, or `REQ-080` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/eval/test_import_cases.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-213 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
