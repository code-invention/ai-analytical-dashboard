---
key: AIAD-250
type: task
title: "CI minutes: skip backend and frontend jobs on docs-only changes, cancel
  stale runs, run the Claude review less often"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: M
rank: 1095
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/70
---
## Goal
The organisation reached its GitHub Actions minutes and spending limit on 2026-11-19. This blocks every merge. Reduce the minutes:
- Docs-only and tracker-only changes skip the `backend` and `frontend` jobs. A skipped job counts as a pass, never as pending.
- A newer push to a PR cancels the older CI run of that PR. Push runs on `development` never cancel: every merge gets its full CI run.
- The Claude `review` job runs on open, reopen, ready for review and the `claude-review` label, not on every push. A new `claude-review` label cancels the older review run of that PR. A push starts no review, so it cancels no review.
- The `review` job keeps its Dependabot skip (PR #67).

Every check that runs stays as strict as today. Deploy workflows never cancel. Tech Lead decision, 2026-11-19.

Brief: [docs/tasks/AIAD-250.md](../../tasks/AIAD-250.md) · Sprint: 1 · Branch: `ci/AIAD-250-ci-minutes` · Workflow change: the Tech Lead pushes (ADR-014)

## Areas likely touched
- `.github/workflows/ci.yml` (new `changes` job; `needs`/`if` on `backend` and `frontend`; `concurrency` cancels PR runs only), `.github/workflows/claude.yml` (review triggers, job-level `concurrency`); workflow change: the Tech Lead pushes it, ADR-014
- `.claude/commands/fix-review.md` (step 7), `.claude/skills/code-host/SKILL.md` (request a new review with the `claude-review` label)
- Merge conflict in `ci.yml` with the task that adds the `e2e-stack` job (see the brief): whichever merges second merges `origin/development` and resolves it.

## Acceptance checks
- actionlint is clean on `ci.yml` and `claude.yml`.
- A docs-only PR shows `backend` and `frontend` as skipped, and `gh pr checks` exits 0. Every `push` event runs every job.
- Adding a label other than `claude-review` does not cancel a running review.
- A change to `docs/api/**` or to any code path runs every job.
- A push to an open PR does not start the `review` job; the `claude-review` label does.
- Two quick pushes to a PR cancel the first CI run.
- Two quick merges to `development` both get a complete CI run.
- No step, threshold, audit, SBOM, licence or secret-scan setting is removed or weakened.

## Dependencies
- None.

## Log
- 2026-11-19 (planner): created
- 2026-11-19 (planner): Brief written (docs/tasks/AIAD-250.md). Tech Lead approval 2026-11-19. Ranked first among open Sprint 1 agent tasks (rank 1095): CI minutes block every merge.
- 2026-11-19 (planner): backlog -> ready
- 2026-11-19 (planner): PR #60 review round 1: the gate applies to pull_request only (every push runs everything); three-dot diff; claude-review label only after headRefOid equals the fix commit on handoff branches, createdAt compared with the label time; check that other labels do not cancel a running review.
- 2026-11-19 (planner): Tech Lead 2026-11-19: CI and review cancel only PR runs, every merge to development gets its full CI run (ci.yml concurrency changes); no path gate on deploy-dev.yml and no separate task; the claude-review label exists.
- 2026-11-19 (planner): PR #60 review round 2: the CI review job skips on this PR by workflow validation (run 43884847301, PR #34); APPROVE comes from a local code-reviewer run that the Orchestrator posts; label checks moved to after the merge.
- 2026-11-23 (planner): PR #60 review round 4: merged origin/development (d1e3cd4); the review `if:` keeps the Dependabot skip from PR #67; the review concurrency applies to label-started runs (a push starts no review).
- 2026-11-23 (devops-engineer): ready -> in_progress
- 2026-11-24 (orchestrator): in_progress -> done
- 2026-11-24 (orchestrator): 2026-11-24: PR #70 was in review from 2026-11-23 (Tech Lead opened it after the push); the /sprint close step moves the item to done on the PR branch, so done reaches development only with the Tech Lead's merge. The post-merge checks (docs-only PR timing, label cancel, push runs) are recorded here after the merge.
