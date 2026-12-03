# AIAD-172: Build the evaluation harness: aiad eval CLI, grading and app.eval_run

**Story:** AIAD-53 · **Requirement IDs:** REQ-041, REQ-080, REQ-072 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Data migration (`0021_eval_tables`) on tenant-scoped data with row-level security. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-162, AIAD-119, AIAD-301 (PR #194 must not merge before AIAD-301 is done)
**Branch:** `feat/AIAD-172-eval-harness-cli` off `development`
**ADRs:** ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
`aiad eval --set synthetic|management [--cases N]` runs cases against the `eval` tenant (or per onboarded tenant for the management set), grades numbers within the stated rounding and text by a rubric on the small model, stores case ID, pass/fail, latency, tokens and cost in `app.eval_run` (no answer text for the management set), prints score, median and max latency, and exits 1 when the score is under 90% or any injection case fails.

## Context
- Files to change or add:
  - `backend/src/aiad/eval/runner.py`, `eval/grading.py`, `eval/cases.py`
  - `backend/migrations/versions/0021_eval_tables.py` (`app.eval_case`, `app.eval_run`)
  - `backend/tests/eval/test_runner.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-041`, `### REQ-080`, `### REQ-072`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Alembic revision: the number in the file name is a placeholder. At rebase, set `down_revision` to the current head on `development` and use the next free number; `uv run alembic heads` must show one head (the CI test from AIAD-114 fails otherwise).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a score of 89%, when the run ends, then the exit code is 1 (REQ-041, REQ-080).
- [ ] Given the stored results of a management run, when read, then they contain no answer text (REQ-041).
- [ ] Given a run, when it ends, then median and max latency are printed and stored (REQ-072).
- [ ] Tests: Unit tests with a fake agent; names contain REQ-041, REQ-080. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-041")`, or `REQ-041` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/eval/test_runner.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-172 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
