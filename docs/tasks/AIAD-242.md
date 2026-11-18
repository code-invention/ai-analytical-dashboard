# AIAD-242: CI: run skeleton.spec.ts against a Compose stack (headers, proxy, db ok)

**Story:** AIAD-74 · **Requirement IDs:** REQ-062, REQ-068, REQ-084 · **Labels:** devops · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Changes `.github/workflows/ci.yml` (infrastructure; workflow handoff, ADR-014) and tests the production web config (`frontend/nginx.conf`). Only the Tech Lead merges the PR.
**Depends on:** AIAD-113
**Branch:** `ci/AIAD-242-compose-e2e-job` off `development`
**ADRs:** ADR-001 (`project/decisions/adr-001-application-stack.md`), ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
A new CI job builds the `web` and `api` images, starts `web`, `api` and `db` with Compose (`deploy/compose.yaml` + `--env-file deploy/.env.example` + a CI-only override that publishes `web`), and runs `frontend/e2e/skeleton.spec.ts` with `E2E_BASE_URL`. A `location` block that drops the inherited security headers, or a broken proxy rule, then fails CI.

## Context
- Files to change or add:
  - `.github/workflows/ci.yml`: a new job, for example `e2e-stack`. **Workflow change: workflow handoff (ADR-014), see Constraints.**
  - `deploy/compose.e2e.yaml` (new, CI only): adds `build:` to `web` (context `../frontend`) and `api` (context `../backend`), and publishes `web` port 8080 on `127.0.0.1:8080`. Start the file with a comment: "CI and local tests only. Never copy it to a VM."
  - `frontend/e2e/skeleton.spec.ts`: add the rate-limit test (see Done when).
- Current state:
  - `skeleton.spec.ts` calls `test.skip(!process.env.E2E_BASE_URL, ...)`. The `frontend` CI job runs `npm run e2e` against `vite preview` (no nginx, no backend), so the spec never runs in CI today. `frontend/playwright.config.ts` uses `E2E_BASE_URL` as `baseURL` and starts no web server when it is set.
  - `frontend/nginx.conf`: the security headers are set only at server level. A `location` that calls `add_header` drops every inherited header. `/health` and `/api/ping` share one `limit_req` zone `probe` (10 r/s, `burst=20 nodelay`, status 429). Requests from `127.0.0.1` inside the container are not limited; requests through the published port come from the Docker bridge, so they are limited.
  - `deploy/compose.yaml`: no service publishes a port; network `proxy` is the external network `edge` (create it with `docker network create edge` before `up`). Images use `${IMAGE_TAG:?...}`; set `IMAGE_TAG` (for example `${{ github.sha }}`) in the job env. The `worker` service runs `python -m aiad.worker`, which does not exist until AIAD-128: do not start `worker`.
  - `deploy/deploy.sh` order: `docker compose run --rm migrate`, then `docker compose up -d`. `deploy/db-init/01-roles.sh` creates the database roles at the first start of an empty volume.
  - Required values. `deploy/db-init/01-roles.sh` stops with an error (`${VAR:?}`) when `AIAD_OWNER_DB_PASSWORD`, `AIAD_APP_DB_PASSWORD` or `AIAD_WORKER_DB_PASSWORD` is empty. `backend/src/aiad/config.py` (`Settings`) stops the api and `migrate` at start-up when a required value is missing or invalid. Compose turns an unset variable into an empty string (`AI_PROVIDER: ${AI_PROVIDER}` in `deploy/compose.yaml`), and `Settings` rejects `AI_PROVIDER=""` (checked on 2026-11-18: `Input should be 'openai' or 'azure_openai'`). So "unset" is not enough: the container must get a valid `AI_PROVIDER` and the settings that it requires (`OPENAI_BASE_URL` with `https://`, `OPENAI_API_KEY`, `AI_CHAT_MODEL`, `AI_EMBEDDING_MODEL` for `openai`).
  - `deploy-dev.yml` builds `web` from `frontend/` and `api` from `backend/` (one `Dockerfile` each).
  - The `validate-project` job checks `deploy/compose.yaml` with `scripts/check-compose.mjs` (REQ-084). It does not read the override.
- Requirement text: `docs/requirements.md` (`### REQ-062`, `### REQ-068`, `### REQ-084`). Design: `docs/architecture.md` §7, §8, §11.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- **Workflow handoff (ADR-014):** this task changes `.github/workflows/`. Commit on the branch and do not push. Tell the Orchestrator. The Tech Lead pushes the branch with the full login; then the Orchestrator opens the PR.
- Do not change `deploy/compose.yaml`. Every CI-only setting goes into the override.
- Pin every new action by full commit SHA, as the other jobs do. `permissions: contents: read`; `persist-credentials: false` on checkout. No secret in the job: `deploy/.env.example` holds placeholders only.
- CI-only placeholder values are allowed. If `deploy/.env.example` leaves a required value empty (the three `AIAD_*_DB_PASSWORD` values, `AI_PROVIDER` and its settings, or any other value that `Settings` requires), set it in the job `env:` with an obvious CI-only placeholder, for example `ci-only-not-a-secret` and `OPENAI_BASE_URL: https://ci.invalid/v1`. Shell values override `--env-file` values in Compose. These values are not secrets: do not put them in GitHub secrets, and never use a real key. The api must not call the AI provider at start-up; if it does, stop and tell the Orchestrator.
- The rate-limit test shares the `probe` bucket with the other tests. Run the job with `--project=chromium --workers=1` and put the burst test last in the file, or wait until the bucket refills after it, so that other tests do not get a 429.
- On failure, print `docker compose logs web api` to the job log (the logs hold no PII; AIAD-121 redaction). Always run `docker compose down -v` at the end.
- Synthetic data only (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Stack per ADR-001; no new dependency; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Changes to `frontend/nginx.conf` (the request ID is AIAD-243).
- Starting the `worker` service (AIAD-128 builds it).
- Firefox in this job (the `frontend` job already covers Firefox against `vite preview`).

## Done when
- [ ] Given the new CI job, when it runs on the PR, then `skeleton.spec.ts` runs against the Compose stack and passes, and no test is skipped.
- [ ] Given a scratch commit that adds an `add_header` line to one `location` (so that it drops the inherited headers), when the job runs locally with the commands below, then it fails on a missing security header. Put the output in the PR description; do not commit the scratch change.
- [ ] Given a burst of 40 requests to `/health` from outside `web` (the published port), then some responses are 429, and every 429 has the CSP, HSTS, `nosniff` and `Referrer-Policy` headers (REQ-068). The test title contains `[REQ-068]`.
- [ ] `deploy/compose.yaml` keeps its rules: the `validate-project` checks (`docker compose ... config -q` and `scripts/check-compose.mjs`) pass.
- [ ] `actionlint` is clean on `ci.yml` (same pinned image as the `validate-project` job).
- [ ] End-to-end check (local; the CI job runs the same steps). First export the same CI-only placeholder values as the job `env:` (see Constraints):
  `docker network create edge; export IMAGE_TAG=local; C="docker compose -p aiad-e2e --env-file deploy/.env.example -f deploy/compose.yaml -f deploy/compose.e2e.yaml"; $C build web api && $C run --rm migrate && $C up -d --wait web api db && (cd frontend && E2E_BASE_URL=http://127.0.0.1:8080 npx playwright test e2e/skeleton.spec.ts --project=chromium --workers=1); $C down -v`
- [ ] Lint and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-242 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
