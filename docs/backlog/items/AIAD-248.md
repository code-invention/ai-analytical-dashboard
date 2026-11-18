---
key: AIAD-248
type: task
title: "Fix the red CI audit job: update frontend dev dependencies for the
  picomatch and minimatch advisories"
status: in_progress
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

Update 2026-11-18: picomatch GHSA-fc5q-39xc-vjpf has no patched version. The Tech Lead chose option (c): a time-limited CI exception for that advisory only (expiry 2026-12-18, the job fails after expiry), plus the minimatch fix. Removal of the exception: AIAD-249.

Brief: [docs/tasks/AIAD-248.md](../../tasks/AIAD-248.md) · Sprint: 1 · Branch: `chore/AIAD-248-frontend-audit-advisories`

## Areas likely touched
- `frontend/package.json`, `frontend/package-lock.json`
- `.github/workflows/ci.yml` (frontend audit step only); ends with a local commit (ADR-014)

## Acceptance checks
- The frontend audit step passes with only GHSA-fc5q-39xc-vjpf excepted. It fails for any other high or critical advisory, and for GHSA-fc5q-39xc-vjpf after 2026-12-18.
- minimatch is >= 11.0.1 in the frontend lockfile, if the build and tests pass.
- The `audit` job and the other CI checks are unchanged and green.

## Dependencies
- None.

## Log
- 2026-11-18 (orchestrator): created (Tech Lead decision 2026-11-18, option a)
- 2026-11-18: re-keyed from AIAD-247 (AIAD-247 is taken on PR #53)
- 2026-11-18 (orchestrator): picomatch has no fix; Tech Lead chose option (c) plus the minimatch fix; removal follow-up AIAD-249
- 2026-11-18 (devops-engineer): moved to in_progress
