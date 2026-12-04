# AIAD-174: Run the evaluation in the deploy script: 10-case smoke on Dev, full set on Staging

**Story:** AIAD-53 · **Requirement IDs:** REQ-041, REQ-080, REQ-072 · **Labels:** devops · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — It changes the deploy script, the api image and the Compose environment of every host (infrastructure). `backend/Dockerfile`, `deploy/` and `.github/workflows/` are always-check paths, so the risk stays high. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014, amended 2026-12-02 and 2026-12-03); the Orchestrator reports the always-check paths to the Tech Lead.
**Depends on:** AIAD-173 (the case files in `eval/cases/`; the Dev check below needs them on `development`), AIAD-172 (`aiad eval`, PR #194, done), AIAD-110 (done)
**Closes:** AIAD-173 acceptance check 2 ("Given Dev with the walking skeleton, when `aiad eval --set synthetic --cases 10` runs, then it prints a score"). Say so in the PR body.
**Branch:** `ci/AIAD-174-eval-in-deploy-script` off `development`
**ADRs:** ADR-011 (`project/decisions/adr-011-environments-and-deploy-flow.md`), ADR-013 (`project/decisions/adr-013-ai-evaluation-on-deploy.md`)

## Goal
The deploy script runs `aiad eval` inside the environment after the health check (Dev `EVAL_SMOKE_CASES=10`, Staging and Production full synthetic set) and fails the deploy on a failed run. The Staging management set per onboarded tenant is not part of this task (see Out of scope): REQ-080's per-tenant Staging criterion stays partial until a follow-up item exists. The api image contains the synthetic case files, and the api service has the environment that the synthetic run needs, so the run on Dev prints a score and does not skip.

## Context
- Why the eval skips today: the Dev deploy of `b8cc0db` logged `WARNING: no evaluation cases found, eval skipped (tenant eval)`.
  - `backend/Dockerfile` builds with the context `backend/` (`.github/workflows/deploy-dev.yml` and `.github/workflows/promote-staging.yml`: `context: backend`; `deploy/compose.e2e.yaml`: `context: ../backend`). It copies only `src` (into the venv), `alembic.ini` and `migrations`. The repository-root `eval/cases/*.yaml` (AIAD-173) never reaches the image.
  - `backend/src/aiad/cli.py`, `SYNTHETIC_CASES`: the path is `EVAL_CASES_DIR`, or else `Path(__file__).resolve().parents[3] / "eval" / "cases"`. In the image, `aiad` is installed into `/app/.venv/lib/...`, so that default path does not exist. The CLI already reads `EVAL_CASES_DIR`; the image does not set it. Update the stale comment above `SYNTHETIC_CASES` ("The image holds no cases yet").
  - With no cases, `aiad eval` prints `NO_CASES_WARNING` and exits 0 (Tech Lead 2026-12-03, PR #194 finding 1, option c). `deploy.sh` must turn this into a failed `eval` step now that AIAD-173 adds the cases (item log of AIAD-174).
- (a) Ship the cases into the api image:
  - Preferred: keep the build context `backend/` and add a named build context `eval` that points at the repository-root `eval/` directory. In `backend/Dockerfile` (runtime stage): `COPY --from=eval cases /app/eval/cases` and `ENV EVAL_CASES_DIR=/app/eval/cases`. Add the named context at every build site: `build-contexts: eval=eval` in the `api` step of `deploy-dev.yml` and `promote-staging.yml` (`docker/build-push-action` input), and `additional_contexts: { eval: ../eval }` under `api.build` in `deploy/compose.e2e.yaml`. A build site that you miss fails its build, so check all three.
  - Alternative: move the build context to the repository root (`context: .`, `file: backend/Dockerfile`) and add a root `.dockerignore`. This changes every `COPY` path; use it only if the named context does not work, and say why in the PR.
  - The cases are synthetic (ADR-008), so they may be in every image. The files are read-only for the `aiad` user.
- (b) Environment of the api service (`deploy/compose.yaml`, service `api`): the eval runs with `docker compose exec -T api aiad eval ...`, so the api container needs what the synthetic run needs. Add `AIAD_WORKER_DB_PASSWORD: ${AIAD_WORKER_DB_PASSWORD}` (item log of AIAD-174, PR #194 review); the `worker` service already has it. Check in `backend/src/aiad/cli.py` and `backend/src/aiad/eval/` which other variables the synthetic run reads (the AI provider variables already reach `api` through `*ai`), and add only those. `AIAD_OWNER_DB_PASSWORD` is for `--set management` only: do not add it to `api` in this task (see Out of scope).
- (c) Dev check: after the merge, the Dev deploy run of the merge commit runs `aiad eval --cases 10` (Dev `.env` has `EVAL_SMOKE_CASES=10`). Its log shows a score for 10 cases and no `NO_CASES_WARNING`, and its JSON summary has `"eval":"ok"`. To check by hand on Dev: `docker compose exec -T api aiad eval --set synthetic --cases 10`. Use the `deploy` skill to read the run; do not call the hosting provider directly.
- Files to change or add:
  - `deploy/deploy.sh`, `deploy/tests/test_deploy.py` (and fixtures in `deploy/tests/fixtures/`)
  - `deploy/.env.example` (`EVAL_SMOKE_CASES` and every new variable), `deploy/compose.yaml` (`api` environment), `deploy/compose.e2e.yaml` (`api.build`)
  - `backend/Dockerfile`, `.github/workflows/deploy-dev.yml`, `.github/workflows/promote-staging.yml` (the `api` build steps only)
  - `backend/src/aiad/cli.py` (the comment above `SYNTHETIC_CASES` only)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-041`, `### REQ-080`, `### REQ-072`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- The deploy jobs stop after 45 minutes (AIAD-238), and `deploy.sh` has no trap, so a timeout can stop a remote step half-way. Measure the eval run time on Dev; if the full set comes near the limit, set `EVAL_SMOKE_CASES` on Dev and Staging (PR #35 review).
- Remove the `aiad eval --help` check from `deploy/deploy.sh` (AIAD-110, PR #28 review). The evaluation always runs after the health check, and any failure, including a failed `exec`, fails the deploy.
- A `NO_CASES_WARNING` line in the eval output fails the `eval` step, even when the exit code is 0.
- Add only the variables that the synthetic run needs to the `api` service. The api serves user requests and has egress (networks `app`, `internal`, `egress` in `deploy/compose.yaml`), so every extra password there widens what a compromise of the api exposes. Name each new variable and the reason for it in the PR body.
- This PR changes `.github/workflows/`. Per the `code-host` skill (ADR-014), a PR that changes `.github/workflows/` ends with a local commit and merges as a batch of one. If the agent token cannot push or merge a workflow change, the Tech Lead pushes or merges it. Stop and report to the Orchestrator in that case.
- In the build workflows, change only the `api` build steps. Do not change scan, SBOM, digest or cache steps, and do not change the production deploy workflow.
- CLI contract used by `deploy/deploy.sh`: `aiad eval --cases <n>`. `n=0` runs the full synthetic set; `n>0` runs the first `n` cases. The command exits non-zero when the score is below the ADR-013 threshold. Never read `0` as "zero cases".
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- `AIAD_OWNER_DB_PASSWORD` in the api service and the Staging management set per tenant (`--set management`). Note on the item how Staging could get the owner password (for example a one-off `docker compose run --rm` eval service), so the Orchestrator can raise it with the Tech Lead.
- New evaluation cases (AIAD-173) and changes to the grading (AIAD-172).
- Anything else not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given an eval exit code 1, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-041).
- [ ] Given eval output with `NO_CASES_WARNING` and exit code 0, when the deploy runs, then the JSON summary has `"eval":"failed"` and the workflow fails (REQ-080).
- [ ] Given the api image built from `backend/Dockerfile` with the `eval` context, when you run `docker run --rm <image> sh -c 'echo $EVAL_CASES_DIR && ls $EVAL_CASES_DIR'`, then it prints `/app/eval/cases` and the `*.yaml` files of `eval/cases/`. The `api` builds in `deploy-dev.yml`, `promote-staging.yml` and `deploy/compose.e2e.yaml` succeed in CI.
- [ ] `deploy/compose.yaml` gives the `api` service `AIAD_WORKER_DB_PASSWORD` and every other variable that the synthetic run needs, and no `AIAD_OWNER_DB_PASSWORD`. `deploy/.env.example` lists every new variable with a placeholder, not a value.
- [ ] Dev deploy check (closes AIAD-173 acceptance check 2): the Dev deploy run of the merge commit shows a score for the 10-case smoke (`aiad eval --set synthetic --cases 10`, through `EVAL_SMOKE_CASES=10`), no `NO_CASES_WARNING`, and `"eval":"ok"` in the JSON summary (REQ-080, REQ-041). Put the run link in the item logs of AIAD-174 and AIAD-173. If the run fails, the task is not done.
- [ ] Tests: Script tests with a stub; names contain REQ-041. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-041")`, or `REQ-041` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `bats deploy/tests || (cd deploy && python -m pytest -q tests)`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; merge checklist in the `code-host` skill all green (risk:high, ADR-014).
- [ ] Item AIAD-174 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
