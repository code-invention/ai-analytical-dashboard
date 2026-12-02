---
key: AIAD-287
type: task
title: "CI: make the deploy-dev late-entry case safe (tip re-check or documented
  manual run)"
status: done
parent: AIAD-96
labels:
  - devops
  - risk:low
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/163
---
## Goal
Follow-up to the non-blocking low finding in the AIAD-284 review (PR #150, https://github.com/code-invention/ai-analytical-dashboard/pull/150#issuecomment-7340700715).
The comment "Entry order follows gate order" in `.github/workflows/deploy-dev.yml` (lines 77-84) is true in normal operation, but it is not a guarantee.
If GitHub delays the scheduling of an older run's `build` job by minutes, that job can enter the `deploy-dev-build` group after the tip run's `build` and cancel it.
Dev then runs an older commit that also has green `ci`. No commit without green `ci` deploys. The tip deploys only on the next push or a manual run.

Choose one of the two options from the review:
1. Code: in `build`, before the checkout, read the tip of `development` again (`gh api repos/$REPO/commits/development --jq .sha`). If the tip is not the gate SHA, either stop with a warning (the runbook tells the operator to start a manual run), or deploy the tip after the same green-ci query that the manual path uses (this needs `actions: read` on `build`).
2. No code: change the comment to say "normally", and add one line to `docs/runbook.md`: if Dev is not on the tip after a deploy, start a manual run of `deploy-dev` from `development`.

Brief: [docs/tasks/AIAD-287.md](../../tasks/AIAD-287.md) (option 2 chosen) · Sprint: 2 · Branch: `ci/AIAD-287-deploy-dev-late-entry`

## Areas likely touched
- `.github/workflows/deploy-dev.yml`, `docs/runbook.md`

## Acceptance checks
- The comment at `deploy-dev.yml` no longer states the entry order as a guarantee.
- The late-entry case either re-checks the tip in `build` or has a documented manual recovery step in the runbook.

## Dependencies
- AIAD-284

## Log
- 2026-12-02 (orchestrator): created
- 2026-12-02 (planner): brief written (docs/tasks/AIAD-287.md)
- 2026-12-02 (backend-engineer): backlog -> ready (dependencies done)
- 2026-12-02 (devops-engineer): ready -> in_progress
- 2026-12-02 (orchestrator): in_progress -> in_review
- 2026-12-02 (orchestrator): in_review -> done
