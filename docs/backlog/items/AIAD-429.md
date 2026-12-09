---
key: AIAD-429
type: task
title: Update minimatch to 11.0.10 in frontend/package-lock.json (Dependabot alert 1)
status: done
parent: AIAD-76
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 2926
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/330
---
## Goal
`frontend/package-lock.json` resolves `minimatch` 11.0.10 or later under `@typescript-eslint/typescript-estree`. The open Dependabot alert 1 (low, GHSA-3924-r96c-gp9w, opened 2026-12-05) closes.

Today the lock file has `node_modules/@typescript-eslint/typescript-estree/node_modules/minimatch` 11.0.9. `frontend/package.json` has the override `"@typescript-eslint/typescript-estree": { "minimatch": "^11.0.1" }`, so 11.0.10 is inside the range. It is a dev dependency (lint only); it is not in the runtime bundle.

Requirements: none (supply-chain hygiene; no critical CVE) · Risk: risk:low (dev dependency, lock file only) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: Dependabot alert 1 (main-session finding 10).

Planning (2026-12-09): brief `docs/tasks/AIAD-429.md` · ≈10 lines · ≈0.3M tokens. Risk and estimate checked: no change.

## Areas likely touched
- `frontend/package-lock.json` only: `cd frontend && npm update minimatch`. If npm keeps 11.0.9, raise the override to `^11.0.10` in `frontend/package.json`.

## Acceptance checks
- `cd frontend && npm ls minimatch` shows 11.0.10 or later under `@typescript-eslint/typescript-estree`.
- `cd frontend && npm audit` reports no `minimatch` advisory, and `npm run lint` passes.
- After the merge, Dependabot alert 1 is closed and the CI `sbom` and `audit` jobs pass.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
