---
key: AIAD-286
type: task
title: "CI: cache the Playwright browsers or retry apt so an Ubuntu mirror
  outage does not fail CI"
status: done
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-2
estimate: S
---
## Goal
A short Ubuntu mirror outage does not fail CI: cache the Playwright browsers and retry apt. Tech Lead approved 2026-12-01.

Brief: [docs/tasks/AIAD-286.md](../../tasks/AIAD-286.md) · Sprint: 2

## Areas likely touched
- `.github/workflows/ci.yml`

## Acceptance checks
- See the brief's Done when.

## Dependencies

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-01 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-01 (devops-engineer): ready -> in_progress
- 2026-12-01: in_progress -> in_review
- 2026-12-01: in_review -> done
