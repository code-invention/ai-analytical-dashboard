# AIAD-430: CI: stop the e2e-stack job from hanging in the apt step of the browser OS dependencies

**Story:** AIAD-76 · **Requirement IDs:** none (CI reliability) · **Labels:** devops · **Estimate:** S · **Sprint:** 3 (rank 2927)
**Risk:** risk:medium — CI only, no product code; `.github/` is an always-check path (`code-host` skill), and AIAD-286 changed the same step at risk:medium. The Tech Lead pushes the branch (the agent token has no Workflows permission); the PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `ci/AIAD-430-e2e-apt-timeout` off `development` · **Approx. changed lines:** 40 · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 planning). Bug details: `docs/backlog/items/AIAD-430.md`.

## Goal
The step "Install browser OS dependencies" of the `e2e-stack` job ends in a few minutes, or fails fast with a message. A short stall gets an automatic retry inside the job. Nobody has to cancel and rerun the job by hand.

## Context
- Why: in `.github/workflows/ci.yml`, job `e2e-stack` (line 232, `timeout-minutes: 20` at line 237), the step at lines 280-289 writes `/etc/apt/apt.conf.d/80-ci-retries` (retries and 20 s HTTP timeouts, AIAD-286) and runs `sudo env "PATH=$PATH" npx playwright install-deps chromium firefox`. Some runs hang in this step with no output until the job timeout: a wait for the dpkg lock or a stalled download is not an HTTP timeout.
- Files to change: `.github/workflows/ci.yml` only (this one step):
  - Give the step its own `timeout-minutes` (for example 8).
  - Add `DPkg::Lock::Timeout "120";` to the apt config file, so a held dpkg lock fails with a message.
  - Run `install-deps` in a loop of three tries, each under `timeout 240`, print the try number and the exit code, and fail after the third try.
- The `frontend` job (lines 185-195) runs in the Playwright container image and needs no apt step. Moving `e2e-stack` into that image is a larger change, because the job starts the Compose stack with Docker; do not do it here (see "Out of scope").
- Agent token: it has no Workflows permission (ADR-014). The engineer ends with a local commit; the Orchestrator asks the Tech Lead to push the branch, then opens the PR. The same applies to each review fix.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `code-host` skill (always-check and Tech Lead merge paths).

## Constraints
- Do not change any other job or step, the triggers, or the permissions of the workflow. Do not disable or skip a check.
- Pin nothing new; add no action.
- One PR into `development`, Conventional Commits (`ci: ...`), under 400 changed lines. The PR merges as a batch of one.
- The repository is public: no secret, host name or real ID in the PR.

## Out of scope
- Running `e2e-stack` in the Playwright container image (note it on the item if the engineer sees a simple path).
- The Firefox axe skip (AIAD-295).

## Done when
- [ ] The step has its own timeout, the dpkg lock timeout and a retry loop of three tries with a log line per try.
- [ ] Given a normal run, the step time is not longer than before (compare with a recent green run; state both times in the PR body).
- [ ] End-to-end check: the CI run of the PR shows the `e2e-stack` job green, and its log shows "try 1" of the new loop. `actionlint .github/workflows/ci.yml` (if installed) gives no error.
- [ ] CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-430 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
