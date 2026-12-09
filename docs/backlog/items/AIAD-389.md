---
key: AIAD-389
type: task
title: "E2E: connect a source, choose what to sync, start the first import and
  review clients (Chromium and Firefox)"
status: done
parent: AIAD-366
labels:
  - qa
  - risk:low
  - sprint-3
estimate: M
rank: 2908
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/323
---
## Goal
One Playwright spec proves the critical path of the Data sources page end to end, with keyboard only and axe (axe in Chromium; end-to-end tests in Chromium and Firefox).

Brief: [docs/tasks/AIAD-389.md](../../tasks/AIAD-389.md) · Requirements: REQ-087, REQ-088, REQ-089, REQ-090, REQ-091, REQ-092, REQ-093, REQ-094, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 3 (rank 2908) · Branch: `feat/AIAD-389-data-sources-e2e` · Approx. lines: 300 · Tokens: ≈1M

## Areas likely touched
- `frontend/e2e/*.spec.ts`

## Acceptance checks
- The spec passes on Chromium and Firefox in CI, and axe in Chromium reports 0 serious or critical violations on each step (REQ-076).
- End-to-end check: `cd frontend && npx playwright test e2e/data-sources.spec.ts`

## Dependencies
- AIAD-374
- AIAD-376
- AIAD-378

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (qa-engineer): backlog -> in_progress
- 2026-12-09 (qa-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
