# AIAD-109: Add a CI check of deploy/compose.yaml for ports, limits, restart policy and networks

**Story:** AIAD-96 · **Requirement IDs:** REQ-084 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes a GitHub workflow; ADR-010 requires the Tech Lead to review workflow changes by hand (PR #6 review).
**Depends on:** AIAD-108, AIAD-106
**Branch:** `ci/AIAD-109-compose-config-check` off `development`
**ADRs:** ADR-002 (`project/decisions/adr-002-hosting-and-environment-isolation.md`)

## Goal
CI fails when any service publishes a port, lacks CPU or memory limits or the restart policy, when a service other than `web`/`api` joins `app`, or when `db` joins a non-internal network.

## Context
- Files to change or add:
  - `scripts/check-compose.mjs` (reads `docker compose config --format json` output)
  - `scripts/check-compose.test.mjs`
  - `.github/workflows/ci.yml` (new step in `validate-project`)
  - Also run the deploy script checks in CI (AIAD-110, PR #28 review): `cd deploy && python -m pytest -q tests` and `shellcheck deploy/deploy.sh`. Add the pytest command to `commands.test` in `project/project.yaml`, so the verification hook runs it too.
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a compose file with a published port, when the check runs, then it exits 1 and names the service.
- [ ] Given the real `deploy/compose.yaml`, when the check runs, then it exits 0.
- [ ] Tests: node:test cases for each rule with small fixture files; test names contain REQ-084. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-084")`, or `REQ-084` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `npm test --prefix scripts && docker compose --env-file deploy/.env.example -f deploy/compose.yaml config --format json | node scripts/check-compose.mjs`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-109 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
