---
key: AIAD-285
type: task
title: Stop PRs merging while behind development
status: done
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-2
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/151
---
## Goal
A PR merges into `development` only when its head contains the current `origin/development` head and CI is green on that head. Compare GitHub "require branches to be up to date" (check availability on GitHub Free) with a rule in `/sprint` and the `code-host` skill; recommend one. Tech Lead approved 2026-12-01 after #138 and #140 broke mypy together.

Brief: [docs/tasks/AIAD-285.md](../../tasks/AIAD-285.md) · Sprint: 2

## Areas likely touched
- `.claude/` sprint command, `.claude/skills/code-host/SKILL.md`

## Acceptance checks
- See the brief's Done when.

## Dependencies

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-02: ready -> in_progress
- 2026-12-02: in_progress -> in_review
- 2026-12-02: PR #151 opened
- 2026-12-02 (devops-engineer): in_review -> done
