---
key: AIAD-284
type: task
title: "CI: deploy to Dev only after CI is green on the same development commit"
status: done
parent: AIAD-96
labels:
  - devops
  - risk:high
  - sprint-2
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/150
---
## Goal
`deploy-dev` deploys a `development` commit only after the `ci` workflow succeeded on the same SHA (`workflow_run` on ci with conclusion success, or a check gate). Tech Lead approved 2026-12-01 after 1946e66 deployed with a red CI.

Brief: [docs/tasks/AIAD-284.md](../../tasks/AIAD-284.md) · Sprint: 2

## Areas likely touched
- `.github/workflows/deploy-dev.yml`, `docs/runbook.md`

## Acceptance checks
- See the brief's Done when.

## Dependencies

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02 (orchestrator): ready -> done
