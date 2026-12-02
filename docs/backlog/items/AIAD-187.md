---
key: AIAD-187
type: task
title: Run axe-core on every page and the E2E suite on Chromium and Firefox in CI
status: ready
parent: AIAD-88
labels:
  - qa
  - risk:high
  - sprint-2
estimate: M
rank: 2370
---
## Goal
CI runs the Playwright suite against a local Compose stack with synthetic data in the Chromium and Firefox projects, and an axe-core check on every route (0 serious or critical); an English-only check fails on untranslated keys.

Brief: [docs/tasks/AIAD-187.md](../../tasks/AIAD-187.md) · Requirements: REQ-076, REQ-083 · Sprint: 2 · Branch: `test/AIAD-187-axe-and-browser-matrix`

## Areas likely touched
- `frontend/e2e/a11y.spec.ts` (iterates the route list)
- `.github/workflows/ci.yml` (e2e job)

## Acceptance checks
- Given every route, when axe runs, then 0 serious or critical violations (REQ-076).
- Given both browsers, when the suite runs, then all tests pass (REQ-083).

## Dependencies
- AIAD-170
- AIAD-179

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
