---
key: AIAD-249
type: task
title: Remove the CI audit exception for picomatch GHSA-fc5q-39xc-vjpf when a
  fix ships, or by 2026-12-18
status: backlog
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-2
estimate: S
rank: 1480
---
## Goal
AIAD-248 adds a time-limited exception for picomatch GHSA-fc5q-39xc-vjpf to the frontend `npm audit` step in CI. The exception expires on 2026-12-18 and then fails the job. Remove the exception when picomatch ships a fixed version (bump or override to it), or by 2026-12-18 at the latest. Tech Lead decision, 2026-11-18.

Brief: to be written by the planner before the task starts (see the AIAD-248 brief for the mechanism) · Sprint: 2

## Areas likely touched
- `.github/workflows/ci.yml` (frontend audit step), `frontend/package.json`, `frontend/package-lock.json`

## Acceptance checks
- The CI `audit` job has no exception for GHSA-fc5q-39xc-vjpf and is green, or the Tech Lead decides again before 2026-12-18.

## Dependencies
- AIAD-248

## Log
- 2026-11-18 (orchestrator): created
