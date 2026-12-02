# AIAD-287: CI: make the deploy-dev late-entry case safe (documented manual run)

**Story:** AIAD-96 · **Requirement IDs:** none (deploy workflow hygiene; ADR-011) · **Labels:** devops · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — A comment in `.github/workflows/deploy-dev.yml` and one runbook line. No workflow behaviour changes. If you change any line of the workflow that is not a comment, stop: that is option 1 below, and it makes the task risk:high.
**Depends on:** AIAD-284 (job-level concurrency in `deploy-dev.yml`, PR #150; done)
**Branch:** `ci/AIAD-287-deploy-dev-late-entry` off `development`
**ADRs:** ADR-011 (environments and deploy flow), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`, workflow handoff)
**Migration:** no · **Workflows (`.github/workflows/`):** yes (`deploy-dev.yml`, comment only)

## Why
The AIAD-284 review (PR #150, comment 7340700715, finding 1, low, non-blocking) found that the comment "Entry order follows gate order, so a newer pending run replaces an older one, never the reverse" in the `build` job of `deploy-dev.yml` is true in normal operation, but not guaranteed. If GitHub delays the scheduling of an older run's `build` job by minutes, that job can enter the `deploy-dev-build` concurrency group after the tip run's `build` and cancel it. Dev then runs an older commit that also has green `ci`. No commit without green `ci` deploys. The tip deploys only on the next push or a manual run.

## Decision (planner)
The item offers two options. This brief chooses **option 2 (no code)**:
1. Code: re-read the tip in `build` and stop or deploy the tip. A stop alone does not bring back the cancelled tip run, so the operator must still start a manual run. Deploying the tip from `build` adds a second green-ci query and `actions: read` to a job with `packages: write`. The case needs an Actions scheduling incident, so this cost is not worth it.
2. **Chosen:** say "normally" in the comment, and add one runbook step for the manual recovery.

## Goal
The `deploy-dev.yml` comment no longer states the entry order as a guarantee, and `docs/runbook.md` tells the operator what to do when Dev is not on the tip of `development` after a deploy.

## Context
- Files to change:
  - `.github/workflows/deploy-dev.yml`, job `build`, the concurrency comment block (about lines 77 to 84). Today the last line reads: `# Entry order follows gate order, so a newer pending run replaces an older one, never the reverse.`
  - `docs/runbook.md`, section "Dev deploy order (AIAD-284)".
- Suggested comment text (keep it short, STE style):
  `# Entry order normally follows gate order, so a newer pending run replaces an older one. If GitHub delays an older run's build by minutes, it can cancel the tip's pending build; docs/runbook.md has the recovery.`
- Suggested runbook text, after the paragraph about the manual run: "If Dev does not run the tip of `development` after a deploy (the deploy summary shows an older SHA, and no newer `deploy-dev` run is pending), start a manual run: `gh workflow run deploy-dev.yml --ref development`. Cause: a delayed older run cancelled the tip's pending build (AIAD-287)."
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill (documentation in ASD-STE100).

## Constraints
- Change comments only in `deploy-dev.yml`. Do not change triggers, jobs, `if:`, concurrency groups or permissions.
- `actionlint` stays clean.
- ADR-014 handoff: the agent token has no Workflows permission, also for a comment. Commit on the branch, do not push, and tell the Orchestrator. The main session pushes the branch with the Tech Lead's credential, then opens the PR. Conventional Commits (type `ci` or `docs`).

## Out of scope
- Option 1 (tip re-check in `build`). If the case happens in practice, the Orchestrator creates a new item.
- `promote-staging.yml` (one workflow-level group, no `workflow_run` trigger, so it has no such case).

## Done when
- [ ] The comment at the `build` concurrency block in `deploy-dev.yml` says "normally" and names the late-entry case; it no longer states the order as a guarantee.
- [ ] `docs/runbook.md` has the manual-run recovery step for "Dev is not on the tip".
- [ ] `git diff origin/development -- .github/workflows/` shows changed comment lines only.
- [ ] End-to-end check: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint@sha256:887a259a5a534f3c4f36cb02dca341673c6089431057242cdc931e9f133147e9 -color .github/workflows/deploy-dev.yml`
- [ ] CI green; reviewer APPROVE.
- [ ] Item AIAD-287 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
