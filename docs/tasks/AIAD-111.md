# AIAD-111: Rewrite deploy-dev.yml and promote-staging.yml for host: dedicated (SSH forced command)

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-041, REQ-062 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Deploy pipeline and deploy keys (infrastructure). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-110, AIAD-100
**Branch:** `ci/AIAD-111-deploy-dev-staging-dedicated` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`)

## Goal
A merge to `development` builds the `web` and `api` images once per SHA, pushes them to ghcr.io and runs `ssh deploy-dev@$AIAD_HOST <sha>`; `promote-staging.yml` does the same from `main` Monday to Friday 05:00 UTC plus manual dispatch, and skips when Staging already runs the SHA.

## Context
- Files to change or add:
  - `.github/workflows/deploy-dev.yml`
  - `.github/workflows/promote-staging.yml`
  - Remove the Portainer webhook steps (architecture §14 item 6)
- Interfaces to use or respect:
  - Secrets: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS`; images tagged with the SHA and the environment name using `GITHUB_TOKEN` (`packages: write`).
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-084`, `### REQ-041`, `### REQ-062`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- `StrictHostKeyChecking=yes` with `AIAD_KNOWN_HOSTS`.
- Least `permissions:` per job.
- Every job with `packages: write` uses `actions/checkout` with `persist-credentials: false` and runs no repository scripts and no local actions (`uses: ./…`) (ADR-014 residual risk "Registry overwrite").
- `promote-staging.yml` records the digest of each image it promotes, for the Production deploy by digest (AIAD-214).
- The workflow fails when the JSON summary has `"status":"failed"`.
- No URL health check from the runner (Dev/Staging are VPN-only; architecture §14 item 5).
- Docker layer cache (GitHub Free minutes).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- `deploy-prod.yml` (Sprint 3 task).

## Done when
- [ ] Given a merge to `development`, when `deploy-dev` runs, then Dev runs the new SHA and the run shows the JSON summary.
- [ ] Given an unchanged SHA on `main`, when the 05:00 UTC schedule fires, then `promote-staging` skips the deploy.
- [ ] Given both workflow files, when the reviewer reads them, then every job with `packages: write` checks out with `persist-credentials: false` and runs no repository script and no local action (`uses: ./…`) (ADR-014).
- [ ] Given a Staging promotion, when it finishes, then the run records the digest of each promoted image (input for AIAD-214).
- [ ] Tests: `actionlint` in CI for both files; the first real run on Dev is the end-to-end evidence (walking-skeleton task). Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-084")`, or `REQ-084` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `actionlint .github/workflows/deploy-dev.yml .github/workflows/promote-staging.yml`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-111 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
