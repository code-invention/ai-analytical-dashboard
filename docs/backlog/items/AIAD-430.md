---
key: AIAD-430
type: bug
title: "CI: the e2e-stack job sometimes hangs in the apt step of the browser OS
  dependencies"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-3
estimate: S
rank: 2927
pr: "357"
---
Environment: GitHub Actions, CI workflow `.github/workflows/ci.yml`, job `e2e-stack`; seen on several sprint-2 PRs up to 2026-12-09

## Steps to reproduce
1. Push to a PR branch that runs the `e2e-stack` job.
2. Some runs stop in the step "Install browser OS dependencies" (about line 289: `sudo env "PATH=$PATH" npx playwright install-deps chromium firefox`).

## Expected / Actual
Expected: the step ends in a few minutes. If apt cannot finish, the step fails fast, and a retry inside the job runs it again.
Actual: the step hangs with no output until the job timeout (`timeout-minutes: 20`, about line 237). Today the only fix is to cancel and rerun the job by hand. AIAD-286 (done) added the browser cache and apt retries (`Acquire::Retries "3"`, HTTP timeouts of 20 s), but these do not cover a hang that is not a network timeout, for example a wait for the dpkg lock or a stalled download.

Fix direction:
- Give the step its own `timeout-minutes` (for example 6).
- Run `install-deps` in a retry loop with `timeout` (for example three tries of 4 minutes), and print which try failed.
- Add `-o DPkg::Lock::Timeout=120` through the apt config file, so a held dpkg lock fails with a message and does not hang.
- Optional: run the job in the official Playwright container image, so that no apt step runs. That is a larger change; decide it in the PR.

`.github/` is an always-check path. A PR that changes `.github/workflows/` merges as a batch of one (`code-host` skill).

Severity: minor (CI time and manual reruns; no product impact)

Linked story: AIAD-76, requirements: none (CI reliability)

Risk: risk:medium (CI only; `.github/workflows/ci.yml` is an always-check path, and AIAD-286 changed the same step at risk:medium) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: main-session observation during sprint 2 batch 4 (finding 11); related to AIAD-286.

Planning (2026-12-09): brief `docs/tasks/AIAD-430.md` · ≈40 lines · ≈0.5M tokens. `.github/` is an always-check path, not a Tech Lead merge path: the Tech Lead pushes the branch (no Workflows permission for the agent token), and the PR merges on the `code-host` checklist. Risk and estimate checked: no change.

## Areas likely touched
- `.github/workflows/ci.yml`, job `e2e-stack`, step "Install browser OS dependencies" (lines 280-289) only.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): Moved to ready by hand: no open dependency, and promote handles only the type task.
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (devops-engineer): ready -> in_progress
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): PR #357
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): The step uses sudo timeout -k 10 240 env ... in place of timeout 240 sudo ..., because a user process cannot signal the root sudo process. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (Orchestrator correction before the push, PR #357).
