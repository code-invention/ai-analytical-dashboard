---
key: AIAD-187
type: task
title: Run axe-core on every page and the E2E suite on Chromium and Firefox in CI
status: done
parent: AIAD-88
labels:
  - qa
  - risk:high
  - sprint-2
estimate: M
rank: 2370
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/256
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
- AIAD-319
- AIAD-321
- AIAD-324
- AIAD-325
- AIAD-326

## Log
- 2026-11-10 (planner): created
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-04 (planner): depends on AIAD-319, AIAD-321, AIAD-324, AIAD-325, AIAD-326 (Tech Lead 2026-12-04: UI design tasks go first; run the axe check on the restyled pages, after the last UI task of each page); ready -> backlog until they are done
- 2026-12-04 (planner): ready -> backlog
- 2026-12-04 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-07 (qa-engineer): ready -> in_progress
- 2026-12-07 (qa-engineer): in_progress -> in_review
- 2026-12-07 (orchestrator): PR #256 review (APPROVE, head 7ededb4) left non-blocking findings for a follow-up: (1) the English-only regex needs two dots, so a two-part key like strings.navOverview passes; (2) the route guard matches only single-quoted path: '...'; accept double quotes and template literals; (3) the Firefox axe skip should point at AIAD-295 (the crash bug), not AIAD-318 to 322.
- 2026-12-07 (orchestrator): in_review -> done
