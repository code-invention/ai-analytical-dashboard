# AIAD-214: Write the manual deploy-prod.yml with the actor guard (ADR-010, Gate 2 decisions 1 and 2)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064, REQ-084 · **Labels:** devops · **Estimate:** M · **Sprint:** 3
**Risk:** risk:high — Production configuration and deploy. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014). The PR changes `.github/workflows/`: the agent token has no Workflows permission, so the Tech Lead pushes the branch and each fix (ADR-014), and the PR merges as a batch of one. AIAD-99 must be done before any Production secret is added, not before this PR merges (Tech Lead 2026-12-15, ADR-014). The workflow itself runs only after the Tech Lead's approval (ADR-010).
**Depends on:** AIAD-111, AIAD-216
**Branch:** `ci/AIAD-214-prod-workflow-actor-guard` off `development` (Tech Lead decision 2026-12-10, option (a): the guard hook `.claude/hooks/guard-bash.sh` blocks every shell command that contains the workflow file name. Change files that contain the name with the file tools only, and keep the name out of every shell command and commit message. PR #396.)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
`deploy-prod.yml` runs only on `workflow_dispatch` with a SHA; the job continues only if `github.actor == 'orges-ci'` and `github.triggering_actor == 'orges-ci'` (ADR-010 OQ-30 A; a re-run keeps the original `github.actor`), the ref is `main`, the SHA is on `main` and is the SHA Staging runs (`.sha` in `digests.json` of the newest successful deploy record of `promote-staging`, across all SHAs, as defined in AIAD-111; never the run's `head_sha`; there is no status command), and `project/decisions/gate-4.md` has `status: approved`; then it reads `digests.json` from the deploy record of the SHA (the newest `promote-staging` run that uploaded the artifact `digests-<sha>`, as defined in AIAD-111), runs `ssh deploy-prod@$AIAD_PROD_HOST "deploy <sha> <web-digest> <api-digest>"` with `AIAD_DEPLOY_KEY_PROD` and `AIAD_PROD_KNOWN_HOSTS`, and checks the public URL with an inline health check in the workflow YAML (for example `curl -fsS --retry 5 <prod URL>/health`). Production runs the images that `promote-staging` built for that SHA, by digest, never by tag (ADR-014 residual risk "Registry overwrite").

## Context
- Files to change or add:
  - `.github/workflows/deploy-prod.yml`
  - `deploy/deploy.sh`: for the user `deploy-prod`, accept only `deploy <sha> <web-digest> <api-digest>` (digests `sha256:` + 64 hex) and export them as `AIAD_WEB_DIGEST` and `AIAD_API_DIGEST`; Dev and Staging keep `deploy <sha>` (AIAD-110)
  - `deploy/compose.prod.yaml`: a Compose override for `aiad-prod` that sets `image: ghcr.io/code-invention/ai-analytical-dashboard/web@${AIAD_WEB_DIGEST}` and `image: ghcr.io/code-invention/ai-analytical-dashboard/api@${AIAD_API_DIGEST}` for `api`, `worker` and `migrate` (they share the `api` image; two digest variables only)
  - VM side: IT Operations agrees the Production command and installs it in `aiad-prod` (AIAD-216)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`, `### REQ-084`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No `push` trigger; pushes to `main` never deploy Production (OQ-40).
- The guard is the first step of every job.
- The workflow does not run repository scripts or local actions from the deployed SHA (no `scripts/`, `deploy/` or Dockerfile step and no `uses: ./…` from the checkout). The health check is inline in the workflow YAML. The server-side forced command does the work (ADR-014 residual risk).
- Production pulls the images by the digests from the deploy record of the SHA (AIAD-111), never by tag (ADR-014 residual risk "Registry overwrite").
- Agents never run this workflow (CLAUDE.md Safety); the Tech Lead tests it.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- Workflow handoff (ADR-014): the agent token cannot push `.github/workflows/`. Commit the change on the branch and do not push. Tell the Orchestrator; the Tech Lead pushes the branch with the full login, and the Orchestrator then opens the PR.
- The Production deploy fails when the deploy record of the SHA is still in progress, has expired (artifact gone) or did not succeed. "Newest" means the highest `run_number` (AIAD-111, PR #10 review).
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a run by another actor, when it starts, then it fails before any secret is used.
- [ ] Given the user `deploy-prod` and the command `deploy <sha>` without digests, when `deploy.sh` runs, then it exits 2 and runs no docker command (script test, ADR-014).
- [ ] Given the user `deploy-prod`, a valid SHA and two valid digests, when `deploy.sh` runs, then Compose pulls `web@<digest>` and `api@<digest>`, and no image reference uses a tag (script test, ADR-014).
- [ ] Given the user `deploy-prod` and a malformed digest (not `sha256:` + 64 hex), when `deploy.sh` runs, then it exits 2 and runs no docker command (script test, ADR-014).
- [ ] Given a re-run, by another actor, of a run that `orges-ci` dispatched, when it starts, then it fails before any secret is used (`github.triggering_actor` check).
- [ ] When this PR merges, no Production secret exists in GitHub (repository, environment or organisation secret). The restricted agent credentials (AIAD-99) come before any Production secret is added (Tech Lead 2026-12-15, ADR-014). Until then an agent passes the `orges-ci` guard, but a run cannot deploy.
- [ ] Given `gate-4.md` not approved, when it starts, then it fails (REQ-064).
- [ ] Given the workflow file, when the reviewer reads it, then no step runs a repository script or a local action (`uses: ./…`) from the deployed SHA, and the health check is inline (ADR-014).
- [ ] Given a run, when it starts the Production deploy, then it sends the digests from `digests.json` of the deploy record of the SHA (the newest `promote-staging` run that uploaded the artifact `digests-<sha>`, as defined in AIAD-111), and fails if the deploy record is missing or did not succeed (ADR-014).
- [ ] Given a deploy record that is in progress, expired or failed, when the Production workflow starts, then it fails before any secret is used (ADR-014).
- [ ] Tests: `actionlint`; reviewer reads the guard logic; the Tech Lead does a dry run after Gate 4. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-064")`, or `REQ-064` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `actionlint` (no arguments: it checks every workflow file in `.github/workflows/`, so the shell command does not contain the workflow file name; Tech Lead decision 2026-12-10)
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014); the Tech Lead pushed the final head; batch of one.
- [ ] Item AIAD-214 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
