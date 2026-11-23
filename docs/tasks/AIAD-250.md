# AIAD-250: CI minutes: skip backend and frontend jobs on docs-only changes, cancel stale runs, run the Claude review less often

**Story:** AIAD-76 · **Requirement IDs:** none (CI maintenance; `CLAUDE.md` engineering standards) · **Labels:** devops · **Estimate:** M · **Sprint:** 1
**Risk:** risk:high. Changes `.github/workflows/ci.yml` and `.github/workflows/claude.yml` (infrastructure; workflow handoff, ADR-014). A wrong gate can hide a failing test. Only the Tech Lead merges the PR.
**Depends on:** none
**Branch:** `ci/AIAD-250-ci-minutes` off `development`
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`)

## Goal
The `code-invention` organisation reached its GitHub Actions minutes and spending limit on 2026-11-19. While the limit applies, no workflow runs, so no PR can show green CI and no merge can happen. Reduce the minutes that CI and the Claude review use, and keep every check that runs exactly as strict as today:
1. A docs-only or tracker-only change does not run the `backend` and `frontend` jobs. These jobs show as skipped (GitHub counts a skipped job as a pass), not as pending or failed.
2. A newer push to the same PR cancels the older CI run of that PR. A new `claude-review` label on a PR cancels the older Claude review run of that PR. A push does not start a review (item 3), so a push cannot cancel a review. Push runs on `development` and `main` never cancel: every merge gets its full CI run (Tech Lead decision, 2026-11-19). Deploy workflows never cancel.
3. The Claude `review` job does not run on every push. It runs when a PR opens, is reopened or becomes ready for review, and when an agent or the Tech Lead asks for a new review with a label.

## Context
- Files to change:
  - `.github/workflows/ci.yml`: a new `changes` job, and `needs:` + `if:` on `backend` and `frontend`. **Workflow change: workflow handoff (ADR-014), see Constraints.**
  - `.github/workflows/claude.yml`: the `review` job triggers and a job-level `concurrency`. **Workflow change.**
  - `.claude/commands/fix-review.md` (step 7) and `.claude/skills/code-host/SKILL.md` (a new operation "request a new review"): the review loop must ask for the new review, because a push no longer starts it.
- **Current state of `ci.yml`** (checked on `development` d1e3cd4):
  - Triggers: `pull_request` to `development` and `main`, `push` to `development` and `main`.
  - It **already has** a workflow-level `concurrency` block: `group: ci-${{ github.ref }}`, `cancel-in-progress: true`. For a PR, `github.ref` is `refs/pull/<n>/merge`, so each PR has its own group. For a push, the group is `ci-refs/heads/development`, so today a new merge cancels the CI run of the previous merge. This task changes that block (see Changes, section 2).
  - Jobs (the `name:` of each job is the check name): `validate-project`, `backend`, `frontend`, `audit`, `secret-scan`, `sbom`. AIAD-242 adds `e2e-stack` (not merged yet).
  - `backend` and `frontend` check out with `fetch-depth: 0` and run `diff-cover` against `origin/$BASE_REF` on PRs. The `frontend` job installs the Playwright browsers and runs the E2E tests; it is the longest job.
- **Current state of `claude.yml`** (checked on `development` d1e3cd4):
  - `on.pull_request.types: [opened, synchronize, ready_for_review, reopened]`, plus `issue_comment` and `pull_request_review_comment` for the `mention` job. No `concurrency`.
  - `review` runs when `github.event_name == 'pull_request' && !github.event.pull_request.draft && github.event.pull_request.user.login != 'dependabot[bot]'`. PR #67 added the Dependabot condition: the action rejects bot actors, and Dependabot runs get no repository secrets. Keep this condition. The `review` job uses `CLAUDE_CODE_OAUTH_TOKEN` and posts one comment that starts with `## Code review`.
  - AIAD-232 (ADR-014, residual risk, "`claude.yml` jobs"): on pull requests, `claude-code-action` restores `.claude`, `CLAUDE.md` and seven other paths from the base branch, so a PR cannot change the hooks of its own review. Keep this: do not change the action version, the checkout step, `fetch-depth`, `permissions`, the prompt or `claude_args`. Do not add a step that installs script dependencies or starts an engineer subagent in the `review` job (ADR-014 open point 1).
- **Required checks.** GitHub Free gives this private repository no branch protection and no enforced required status checks (ADR-010 context; `docs/architecture.md` §14 item 2). The merge gate is procedural: `/fix-review` step 7 and `/sprint` step 3 wait with `gh pr checks <n> --watch` ("CI is green"), and the Tech Lead merges. So every check that `gh pr checks` lists counts as required today: `validate-project`, `backend`, `frontend`, `audit`, `secret-scan`, `sbom` (workflow `ci`), and `review` (workflow `claude`). Keep every job `name:` unchanged, so that the same names can become required checks if the project moves to GitHub Team (ADR-014, Consequences).
- **Deploy workflows are out of scope and must not cancel.** `deploy-dev.yml`, `promote-staging.yml` and `deploy-prod.yml` use `cancel-in-progress: false` on purpose. A cancel stops the runner during `ssh ... "deploy <sha>"`. On the VM, `deploy/deploy.sh` runs `docker compose run --rm migrate` and then `docker compose up -d`. A cancel at that point can stop the deploy between the migration and `up`, or let it continue with nobody to read the result. Either way the job writes no JSON summary, and `promote-staging.yml` uploads no deploy record (`digests-<sha>`), which its next run and `deploy-prod.yml` depend on (ADR-014, Registry overwrite). Do not change any deploy workflow.
- **A docs file that the backend tests read.** `backend/tests/dashboards/test_spec.py::test_generated_files_are_not_stale` compares `docs/api/widget-spec.schema.json` with the generator output. So `docs/api/**` is **not** docs-only.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Changes
### 1. Changed-paths gate in `ci.yml`
- Add a job `changes` (name `changes`) with `permissions: contents: read`, a checkout with `persist-credentials: false` and `fetch-depth: 0`, and one output, `code` (`true` or `false`).
- Write the logic as an inline shell step in `ci.yml`, not as a file under `scripts/`. Reason: agents cannot change workflow files (ADR-014), so a PR cannot weaken the gate without the Tech Lead's push. Do not add a third-party paths-filter action; `git diff --name-only` is enough, and it adds no dependency to the SBOM.
- The gate applies to `pull_request` events only. Every `push` event (to `development` or `main`) sets `code=true` and runs everything. Reason: the Tech Lead decided on 2026-11-19 that every merge gets its full CI run.
- Example: merge A (code) and merge B (docs only) land a few minutes apart. Both push runs complete, because push runs do not cancel (section 2). The run for B also runs `backend` and `frontend`. So every `development` commit that `deploy-dev.yml` deploys has a full test run.
- Changed files on `pull_request`: `git diff --name-only "$BASE_SHA...$HEAD_SHA"`. The three dots give the diff from the merge base, so commits that `development` got after the branch point do not count.
- Pass `github.event.pull_request.base.sha` and `head.sha` through `env:`. Never interpolate `${{ }}` into the script.
- If no merge base exists, `git diff` fails and the gate sets `code=true`.
- `code=false` only when **every** changed file matches the docs-only list. Allow-list, deny by default:
  - `docs/**`, except `docs/api/**`
  - `project/decisions/**`
  - `*.md` in any directory, except under `backend/` and `frontend/`
- `code=true` (run everything) in every other case, and also when: the event is any `push`; `git diff` fails; the list of changed files is empty. The gate fails closed: it never skips a job because it could not decide. Do not let the `changes` job fail for these cases; print the reason and set `code=true`.
- Print the changed files and the decision in the job log and in `$GITHUB_STEP_SUMMARY`.
- On `backend` and `frontend`: add `needs: changes` and `if: needs.changes.outputs.code == 'true'`.
- A job that `if:` skips shows as "Skipped". GitHub treats it as a pass, and `gh pr checks` reports it as `skipping` (not pending, not failed).
- Do not use a workflow-level `paths` or `paths-ignore` filter. Such a filter starts no run at all, so a required check would wait forever.
- Leave `validate-project`, `audit`, `secret-scan` and `sbom` ungated. They run on every change (the backlog check, the secret scan of docs, and the dated audit exception in `scripts/audit-gate.mjs` need them).
- Do not change any step inside `backend` or `frontend`. Same steps, same coverage gates, same `diff-cover` threshold, same E2E tests.

### 2. Cancel stale runs
- `ci.yml`: change the existing workflow-level `concurrency` block so that it cancels PR runs only:
  ```yaml
  concurrency:
    group: ci-${{ github.event.pull_request.number || github.sha }}
    cancel-in-progress: ${{ github.event_name == 'pull_request' }}
  ```
  An equivalent form is allowed. Each push run has its own group (its SHA), so two quick merges to `development` both get a complete run. Each PR keeps one group, so a newer push to the PR cancels the older run.
- `claude.yml`: add a **job-level** `concurrency` to `review` only: `group: claude-review-${{ github.event.pull_request.number }}`, `cancel-in-progress: true`.
- After section 3, a push does not start the `review` job. So this concurrency applies to review runs that a PR event (`opened`, `reopened`, `ready_for_review`) or the `claude-review` label starts. A new `claude-review` label cancels the older review run of the same PR.
- Do not put it at workflow level. `issue_comment` events have no `pull_request` number, and a `mention` run must not cancel a review or another mention.
- Every label change now starts a `claude` run. The reviewer and `/fix-review` step 6 add `risk:high` while a review can run. Such a run skips `review` through its `if:`, but it must not cancel the running review in the same group. Test this (see Done when).
- If it does cancel the review, give non-review label events a unique group, for example `claude-review-${{ (github.event.action == 'labeled' && github.event.label.name != 'claude-review') && github.run_id || github.event.pull_request.number }}`.
- No `concurrency` change on `mention` and on any deploy workflow.

### 3. Run the Claude review less often
- `claude.yml`, `on.pull_request.types`: remove `synchronize`; add `labeled`. Result: `[opened, ready_for_review, reopened, labeled]`.
- `review` job `if:`: keep every condition of today, including the Dependabot condition. Add one condition: the event is not `labeled`, or the label name is `claude-review`. Example:
  ```yaml
  if: >-
    github.event_name == 'pull_request' && !github.event.pull_request.draft &&
    github.event.pull_request.user.login != 'dependabot[bot]' &&
    (github.event.action != 'labeled' || github.event.label.name == 'claude-review')
  ```
- A PR opened with `--label risk:high` must start exactly one review (from `opened`), not two.
- The repository label `claude-review` exists (created on 2026-11-19). Do not create it.
- `.claude/skills/code-host/SKILL.md`: add the operation "request a new review": `gh pr edit <n> --remove-label claude-review` (ignore "label not found"), then `gh pr edit <n> --add-label claude-review`. Azure Repos column: "not used (no Claude review workflow)".
- `.claude/commands/fix-review.md`, step 7: after the fix push, run "request a new review" (code-host), then wait for the checks and the new review as today. A push alone no longer starts a review. Keep the 30-minute timeout.
- **Handoff branches (ADR-014)** in the same step 7 text and in the code-host operation: on a branch that changes `.github/workflows/`, the engineer does not push and the Tech Lead pushes later. The Orchestrator adds the `claude-review` label only after it confirms that the PR `headRefOid` (code-host "view PR") equals the fix commit. Otherwise the review runs on the old head.
- Step 7 compares the review's `createdAt` with the time when the `claude-review` label was added, not with the push time. Note the label time when the label is added. A review created before the label time is not accepted.
- Events made with the agent token (a PAT) start workflows; only `GITHUB_TOKEN` events do not. So the label added by `/fix-review` starts the review.

## Constraints
- **Workflow handoff (ADR-014):** this task changes `.github/workflows/`. Commit on the branch and do not push. Tell the Orchestrator. The Tech Lead pushes the branch with the full login; then the Orchestrator opens the PR. Every review fix on this branch follows the same rule.
- **Merge conflict with AIAD-242.** AIAD-242 adds the job `e2e-stack` to `ci.yml`. Whichever task merges second merges `origin/development` into its branch, resolves the conflict and runs actionlint again. If AIAD-242 merges first, give `e2e-stack` the same `needs: changes` and `if:` as `frontend` (it builds and tests the app). AIAD-249 (Sprint 1, ranked last) changes the `audit` job of the same file later.
- **Review of this PR.** The CI `review` job cannot review this PR. `claude-code-action@v1` gets its token through OIDC. It skips when the PR's `claude.yml` differs from the copy on the default branch (`development`). The job still ends as success. Evidence: run 43884847301 on PR #34 (which changed `claude.yml`) logs "Skipping action due to workflow validation: Workflow validation failed. The workflow file must exist and have identical content to the version on the repository's default branch." So on this PR:
  - A green `review` check is not a review. The reviewer APPROVE comes from a local `code-reviewer` subagent run, and the Orchestrator posts its `## Code review` comment on the PR.
  - `/fix-review` must not wait for a CI review comment on this PR. After each fix, the Orchestrator runs the local `code-reviewer` again and posts the result.
  - The checks that need a real review (label cancel, other labels during a review) run after the merge (see Done when).
- Do not weaken any check: no removed or changed step, threshold, audit level, SBOM, licence or secret-scan setting. No `continue-on-error`. No change to `permissions` other than the new `changes` job's `contents: read`.
- Pin every new action by full commit SHA, as the other `ci.yml` jobs do. The `changes` job uses only `actions/checkout` (the same pinned SHA as the other jobs).
- One PR into `development`, Conventional Commits, under 400 changed lines. No new dependency.

## Out of scope
- `deploy-dev.yml`, `promote-staging.yml`, `deploy-prod.yml`: no `concurrency` change, no path filter. Tech Lead decision, 2026-11-19: no path gate on `deploy-dev.yml` now. A docs-only merge to `development` still builds and deploys Dev, and there is no separate task for it.
- Caching the Playwright browsers, a smaller test matrix, or other speed-ups inside `backend` and `frontend`.
- The `mention` job triggers.
- The `actions/checkout@v4` hold in `claude.yml` (PR 34).

## Done when
- [ ] `actionlint` is clean on `ci.yml` and `claude.yml` (same pinned image as the `validate-project` job):
  `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9 -color .github/workflows/ci.yml .github/workflows/claude.yml`
- [ ] Gate logic, local check before the push. Run the shell of the `changes` step against these path lists and put the results in the commit body:
  - `docs/plan.md` + `docs/backlog/items/AIAD-250.md` → `code=false`
  - `project/decisions/gate-3.md` + `README.md` + `.claude/agents/planner.md` → `code=false`
  - `docs/api/widget-spec.schema.json` → `code=true`
  - `docs/plan.md` + `backend/src/aiad/config.py` → `code=true`
  - `frontend/README.md` → `code=true`
  - `.github/workflows/ci.yml` → `code=true`
  - empty list, or a failed `git diff` (for example, no merge base) → `code=true`
  - any `push` event, also with docs-only files → `code=true`
  - a docs-only PR branch that is behind `development` (`development` got code commits after the branch point) → `code=false` (three-dot diff)
- [ ] Parity check: `git diff origin/development -- .github/workflows/ci.yml` removes no line from `validate-project`, `backend`, `frontend`, `audit`, `secret-scan` or `sbom`. It only adds `needs:` and `if:` lines and the `changes` job, and it changes the workflow-level `concurrency` block (section 2).
- [ ] On this PR (it changes `.github/`): `changes` reports `code=true`, and all CI jobs run and pass.
- [ ] On this PR, check the job state with `gh run list --workflow claude.yml --branch ci/AIAD-250-ci-minutes` (not a review comment; see "Review of this PR" in Constraints above): a later push (by the Tech Lead) starts no `claude` run with a `review` job. Adding the label `claude-review` starts one `claude` run, and its `review` job runs and skips by workflow validation.
- [ ] After the merge, on the first docs-only PR (for example the next planning PR): `backend` and `frontend` show as skipped, `gh pr checks <n>` exits 0, and the CI run takes less time than before. Record the PR number and the run durations on this item with a `comment`.
- [ ] After the merge, on any PR: add `risk:high` (or any label other than `claude-review`) while its `review` run is in progress. That review is not cancelled and posts its `## Code review` comment. Record the run IDs on this item.
- [ ] After the merge, on any PR: remove and add the label `claude-review` twice within one minute. The first review run shows "cancelled", and the second posts its `## Code review` comment.
- [ ] After the merge: merge A (code) and then merge B (docs only) to `development` within a few minutes. Both push runs complete (neither is cancelled), and the run for B still runs `backend` and `frontend` (`changes` reports `code=true` for `push`). Record the run IDs on this item.
- [ ] After the merge: two merges to `development` within one minute both get a complete CI run; no `ci` push run shows "cancelled".
- [ ] Two pushes within one minute to the same PR (any PR, after the merge) leave the first `ci` run as "cancelled".
- [ ] `node scripts/backlog.mjs check` passes. Lint and tests green; CI green; reviewer APPROVE from a local `code-reviewer` run that the Orchestrator posts (see "Review of this PR"); Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-250 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
