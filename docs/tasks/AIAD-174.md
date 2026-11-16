# AIAD-174: Run the evaluation in the deploy script: 10-case smoke on Dev, full set on Staging

**Story:** AIAD-53 · **Requirement IDs:** REQ-041, REQ-080, REQ-072 · **Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Deploy script on the production-like host. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-173, AIAD-110
**Branch:** `ci/AIAD-174-eval-in-deploy-script` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
The deploy script runs `aiad eval` inside the environment after the health check (Dev `EVAL_SMOKE_CASES=10`, Staging and Production full synthetic set, Staging also the management set per onboarded tenant) and fails the deploy on a failed run.

## Context
- Files to change or add:
  - `deploy/deploy.sh`, `deploy/tests/*`
  - `deploy/.env.example` (`EVAL_SMOKE_CASES`)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-041`, `### REQ-080`, `### REQ-072`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The deploy jobs stop after 45 minutes (AIAD-238), and `deploy.sh` has no trap, so a timeout can stop a remote step half-way. Measure the eval run time on Dev; if the full set comes near the limit, set `EVAL_SMOKE_CASES` on Dev and Staging (PR #35 review).
- Remove the `aiad eval --help` check from `deploy/deploy.sh` (AIAD-110, PR #28 review). The evaluation always runs after the health check, and any failure, including a failed `exec`, fails the deploy.
- CLI contract used by `deploy/deploy.sh`: `aiad eval --cases <n>`. `n=0` runs the full synthetic set; `n>0` runs the first `n` cases. The command exits non-zero when the score is below the ADR-013 threshold. Never read `0` as "zero cases".
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an eval exit code 1, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-041).
- [ ] Tests: Script tests with a stub; names contain REQ-041. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-041")`, or `REQ-041` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `bats deploy/tests || (cd deploy && python -m pytest -q tests)`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-174 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
