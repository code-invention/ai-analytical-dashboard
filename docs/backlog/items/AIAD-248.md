---
key: AIAD-248
type: task
title: "Fix the red CI audit job: update frontend dev dependencies for the
  picomatch and minimatch advisories"
status: backlog
parent: AIAD-76
labels:
  - devops
  - risk:medium
  - sprint-1
estimate: S
rank: 1470
---
## Goal
The CI `audit` job is red on every open PR (#50 to #53). New upstream advisories for picomatch (GHSA-fc5q-39xc-vjpf) and minimatch (GHSA-g3hv-75wg-m249) reach the frontend dev dependencies through vite, vitest, tinyglobby, fdir and jest-util: 12 high, 6 moderate, 0 critical. Update the frontend dev dependencies so that `npm audit --audit-level=high --prefix frontend` passes again. Tech Lead decision, 2026-11-18 (option a).

Brief: [docs/tasks/AIAD-248.md](../../tasks/AIAD-248.md) · Sprint: 1 · Branch: `chore/AIAD-248-frontend-audit-advisories`

## Areas likely touched
- `frontend/package.json`, `frontend/package-lock.json`

## Acceptance checks
- `npm audit --audit-level=high --prefix frontend` passes.
- The `audit` job and the other CI checks are unchanged and green.

## Dependencies
- None.

## Log
- 2026-11-18 (orchestrator): created (Tech Lead decision 2026-11-18, option a)
- 2026-11-18: re-keyed from AIAD-247 (AIAD-247 is taken on PR #53)
