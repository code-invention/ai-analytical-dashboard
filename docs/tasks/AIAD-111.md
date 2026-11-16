# AIAD-111: Rewrite deploy-dev.yml and promote-staging.yml for host: dedicated (SSH forced command)

**Story:** AIAD-96 · **Requirement IDs:** REQ-084, REQ-041, REQ-062 · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high — Deploy pipeline and deploy keys (infrastructure). The PR merges only after the Tech Lead approves it on the code host.
**Depends on:** AIAD-110, AIAD-100
**Branch:** `ci/AIAD-111-deploy-dev-staging-dedicated` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
A merge to `development` builds the `web` and `api` images once per SHA, pushes them to ghcr.io, and runs `ssh deploy-dev@$AIAD_HOST "deploy <sha>"`; `promote-staging.yml` does the same from `main` Monday to Friday 05:00 UTC plus manual dispatch, with its own build, records the image digests for Production, and skips when the deploy record of the SHA exists and succeeded (Gate 2 decision 8). The deploy record of a `main` SHA is the newest (highest `run_number`) run of `promote-staging.yml` that uploaded the artifact `digests-<sha>`, whose `head_branch` is `development` (the default branch, where schedules run) and whose event is `schedule` or `workflow_dispatch`. The SHA comes from `.sha` in `digests.json`, never from the run's `head_sha` (a scheduled run has the `development` SHA there). Every run that deploys uploads `digests.json` right after the push, before the deploy and the digest check, so a failed run is still the deploy record; a skip run uploads nothing. A manual dispatch with the input `rebuild: true` builds and deploys again even for an unchanged SHA, to recover from a digest mismatch.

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
- Dockerfile builds count as repository code. A job with `packages: write` that runs `development` code can overwrite any tag. Staging deploys by tag (`deploy <sha>`; risk accepted, ADR-014). Production deploys only by the digests in `digests.json` (ADR-014 residual risk "Registry overwrite").
- `promote-staging.yml` builds its own images from the `main` checkout and never reuses a tag that another workflow pushed. It deploys Staging with `deploy <sha>` and uploads the digests as a run artifact (`digests.json`, keyed by SHA) for the Production deploy (AIAD-214).
- The workflow fails when the JSON summary has `"status":"failed"`.
- No URL health check from the runner (Dev/Staging are VPN-only; architecture §14 item 5).
- Docker layer cache (GitHub Free minutes), with separate scopes: `promote-staging.yml` reads no cache that a `development` run can write (a cache scope that only `main` runs write, or no cache) (ADR-014 residual risk "Build cache").
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- `promote-staging.yml` has a `concurrency:` group (one group for all its runs) with `cancel-in-progress: false`, so two runs never deploy at the same time (PR #10 review).
- "Newest" deploy record means the run with the highest `run_number`. If that run is still in progress, the next run waits (concurrency group) and then reads it again.
- Upload `digests.json` with an explicit `retention-days` (90). An expired artifact counts as a missing deploy record, so the next run deploys again; `rebuild: true` also recovers.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- `deploy-prod.yml` (Sprint 3 task).

## Done when
- [ ] Given a merge to `development`, when `deploy-dev` runs, then Dev runs the new SHA and the run shows the JSON summary.
- [ ] Given an unchanged SHA on `main` whose deploy record succeeded, when the 05:00 UTC schedule fires, then `promote-staging` skips the deploy and uploads no artifact (Gate 2 decision 8). If the deploy record failed (for example a failed `rebuild: true` run), it deploys again. The forced command has no read-only status command, so the digest check runs only on a deploy.
- [ ] Given a manual dispatch with `rebuild: true`, when it runs, then it builds the images again, deploys, uploads a new `digests.json` and runs the digest check, even for an unchanged SHA.
- [ ] Given both workflow files, when the reviewer reads them, then every `ssh` deploy sends exactly `deploy <sha>` (IT Operations contract of 2026-11-11 (AIAD-100)), and `promote-staging.yml` builds its own images and never pulls or re-tags an image that another workflow pushed (ADR-014).
- [ ] Given both workflow files, when the reviewer reads them, then `promote-staging.yml` reads no build cache that a `development` run can write (ADR-014).
- [ ] Given a Staging promotion, when the deploy summary arrives, then the workflow fails if a running image digest differs from the digest in `digests.json` (ADR-014).
- [ ] Given `promote-staging.yml`, when the reviewer reads it, then it has a `concurrency:` group with `cancel-in-progress: false` and uploads `digests.json` with an explicit `retention-days` (PR #10 review).
- [ ] Given a Staging promotion, when it finishes, then the run artifact `digests.json` holds the SHA and the digest of each promoted image (input for AIAD-214).
- [ ] Tests: `actionlint` in CI for both files; the first real run on Dev is the end-to-end evidence (walking-skeleton task). Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-084")`, or `REQ-084` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `actionlint .github/workflows/deploy-dev.yml .github/workflows/promote-staging.yml`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-111 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
