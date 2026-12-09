---
key: AIAD-456
type: bug
title: Flaky local Vitest files outside the AIAD-342 scope (data sources,
  metrics, excluded pages, personal dashboards, WidgetRenderer)
status: backlog
parent: AIAD-358
labels:
  - frontend
  - risk:low
estimate: M
---
Environment: local `npm test --prefix frontend` on a loaded Windows host (other agents run test suites at the same time); `development` after PR #368. CI does not show these failures.

## Steps to reproduce
1. Run the full Vitest suite while other test suites run on the machine.
2. Run `npx vitest run src/features/data-sources/review-clients.test.tsx` alone on the same loaded machine.

## Expected / Actual
Expected: each test passes under load with the default limits (no global timeout change; the AIAD-342 brief forbids it).
Actual:
- Full runs before the AIAD-342 fix failed in `connect-dialog.test.tsx`, `review-clients.test.tsx`, `manage-panel.test.tsx` (all in `frontend/src/features/data-sources/`), `frontend/src/features/metrics/metrics.test.tsx`, `frontend/src/routes/admin/excluded-pages.test.tsx`, `frontend/src/features/dashboards/personal-dashboards.test.tsx` and `frontend/src/widgets/WidgetRenderer.test.tsx`, with "Unable to find ..." after 1 s or "Test timed out in 5000ms" (PR #356 body and review finding 1).
- `review-clients.test.tsx`, test "[REQ-093] a selection of more than 500 records goes in batches of 500 or fewer and the summary adds them up", times out at 5000 ms also when the file runs alone (PR #368 evidence).

Suggested fix: find the cause per file, as AIAD-342 does for its files (for example a cold first render, or `userEvent.type` of a long text where `userEvent.paste` renders once). Give only a wait that is slow by design its own limit, with evidence. No retry, no skipped test, no global timeout change.

Severity: minor (local developer runs only; CI is green)

Linked story: AIAD-358, requirements: REQ-093, REQ-089, REQ-095, REQ-020, REQ-057, REQ-033, REQ-024, REQ-076

Source: PR #356 (AIAD-342) body and review finding 1; PR #368 (AIAD-418) evidence. The Orchestrator moved these files out of the AIAD-342 scope (decision of 2026-12-09). Not planned in a sprint (no brief; the Tech Lead plans it).

## Areas likely touched
- The seven test files above

## Dependencies
- AIAD-342

## Log
- 2026-12-09 (planner): created from PR #356 and PR #368
