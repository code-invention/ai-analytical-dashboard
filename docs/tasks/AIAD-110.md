# AIAD-110: Write the forced-command deploy script for the VM

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-062, REQ-041 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Runs on the production-like host with deploy privileges. The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-108
**Branch:** `feat/AIAD-110-vm-deploy-script` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
`deploy/deploy.sh` runs as the SSH forced command per environment and accepts only `deploy <40-hex SHA>`: validate it, set `IMAGE_TAG` to the SHA, `docker compose pull`, run migrations with the one-off `migrate` service, `up -d`, a local health check against `web` on the proxy network, the evaluation run when the `aiad eval` CLI exists, and a JSON summary on stdout; any failed step exits non-zero.

## Context
- Files to change or add:
  - `deploy/deploy.sh` (bash, `set -euo pipefail`)
  - `deploy/tests/deploy_test.bats` or `deploy/tests/test_deploy.py` (with a fake `docker` on PATH)
  - `deploy/README.md` (install root-owned in `/usr/local/bin` as the forced command)
  - IT Operations installs the script root-owned in `/usr/local/bin` as the forced command (IT Operations contract of 2026-11-11 (AIAD-100))
- Interfaces to use or respect:
  - Input: `$SSH_ORIGINAL_COMMAND` = exactly `deploy <40-hex SHA>`. The environment comes from the invoking user `deploy-<env>` (`dev` or `staging`); it selects `/opt/stacks/aiad-<env>` and fills `"env"`. Any other user exits 2 (Production gets its own form in AIAD-214).
  - Output JSON: `{"env","sha","pull","migrate","up","health","eval","images","status"}`; `images` holds the digest that each running `web` and `api` container uses (for the check in AIAD-111).
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`, `### REQ-062`, `### REQ-041`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Accept nothing but `deploy <40-character hex SHA>` (reject every other input before any action).
- Never print `.env` values.
- Eval step: `EVAL_SMOKE_CASES` from `.env`; skip with `"eval":"skipped"` until the eval CLI task lands.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given input `deploy abc; rm -rf /` or a bare SHA without `deploy`, when the script runs, then it exits 2 and runs no docker command.
- [ ] Given `deploy <valid SHA>`, when the script runs, then it sets `IMAGE_TAG` to that SHA and Compose pulls and starts that tag.
- [ ] Given a successful deploy, when the script prints the JSON summary, then `images` holds the digest of each running `web` and `api` container (input for the AIAD-111 check).
- [ ] Given an invoking user other than `deploy-dev` or `deploy-staging`, when the script runs, then it exits 2 and runs no docker command.
- [ ] Given a failing health check, when the script runs, then the summary has `"status":"failed"` and the exit code is non-zero.
- [ ] Tests: Script tests with a stub `docker` binary that records calls; test names contain REQ-084 and REQ-062. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-084")`, or `REQ-084` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `bats deploy/tests || (cd deploy && python -m pytest -q tests)`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-110 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
