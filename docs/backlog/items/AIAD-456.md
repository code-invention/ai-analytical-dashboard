---
key: AIAD-456
type: bug
title: Make the full Vitest suite stable under load
status: done
parent: AIAD-358
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 3410
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/410
---
Environment: local `npx vitest run` in `frontend/` on a loaded Windows host (other agents run test suites at the same time); `development` after PR #356 (AIAD-342, merge 7025f4fe). CI does not show these failures.

Brief: [docs/tasks/AIAD-456.md](../../tasks/AIAD-456.md) · Sprint: 3 (planner round 3, 2026-12-10) · Branch: `fix/AIAD-456-vitest-suite-under-load`

## Steps to reproduce
1. Start another heavy process on the machine (for example a second full Vitest run).
2. In `frontend/`, run `for i in $(seq 1 10); do npx vitest run; done`.
3. Count the failed tests per run.

## Expected / Actual
Expected: every full-suite run passes under load with the default limits (no global timeout change, no retry, no skipped test).
Actual: after PR #356, 17 tests in 11 files outside its scope failed in at least one of 10 full-suite runs (5 runs on 82951f4d, 5 runs on eb3ac9c9; PR #356 body and the AIAD-342 log). Each run had 1 to 6 failed tests of about 660. The errors are `Unable to find role=... / text ...` (a wait ended before the element was there) or `Test timed out in 5000ms`.
- `review-clients.test.tsx` "[REQ-093] a selection of more than 500 records goes in batches of 500 or fewer and the summary adds them up": 9 of 10 runs. It also times out when the file runs alone (PR #368 evidence).
- `drilldown-wiring.test.tsx` "[REQ-028] a KPI selection on the dashboard opens the panel and sends the current global filters": 3 of 5 runs.
- The other 15 tests and their counts are in the brief.
- Earlier runs (before PR #356) also failed in `manage-panel.test.tsx` and `WidgetRenderer.test.tsx`.

Severity: minor (local developer runs only; CI is green). It slows every agent: the verification hook runs the full suite.

Linked story: AIAD-358, requirements: REQ-093, REQ-089, REQ-087, REQ-088, REQ-028, REQ-033, REQ-056, REQ-057, REQ-020, REQ-018, REQ-017, REQ-031, REQ-076

Source: PR #356 (AIAD-342) body, its review and its `Tech Lead check:` line; PR #368 (AIAD-418) evidence. Created 2026-12-09 without a sprint; planned into sprint 3 on 2026-12-10 as the follow-up bug of AIAD-342 (one item, no duplicate).

## Areas likely touched
- The test files named in the brief (in `frontend/src/features/` and `frontend/src/routes/`)
- Shared test helpers only if the root cause is shared (for example `frontend/src/test-setup.ts`)

## Acceptance checks
- Given the fix, when the full suite runs 20 times in a row with `--maxWorkers` at twice the CPU count, then every run passes.
- Given the PR, when the reviewer reads it, then it names the root cause per file, with the failing test names and the failure rate before the fix.
- Given the PR, when the reviewer reads the diff, then it has no retry, no skipped test and no global timeout change; a wait that is slow by design has its own limit with a comment that gives the reason.

## Dependencies
- AIAD-342

## Log
- 2026-12-09 (planner): created from PR #356 and PR #368
- 2026-12-10 (planner): retitled (was "Flaky local Vitest files outside the AIAD-342 scope ..."), label `sprint-3`, rank 3410, brief written, scope widened to the 17 tests in 11 files of the PR #356 evidence (planner round 3, 2026-12-10)
- 2026-12-10 (planner): backlog -> ready
- 2026-12-10: ready -> in_progress
- 2026-12-10: in_progress -> in_review
- 2026-12-11 (orchestrator): Evidence: before the fix 6 of 6 runs on 2cf0f700 failed (1-8 tests; people-mapping, review-clients, connect-notion, project-mapping, metrics, personal-dashboards, data-sources, admin-ai, connect-dialog; clients-list in a later run). drilldown-wiring, excluded-pages, capacity, manage-panel, WidgetRenderer did not reproduce and stay unchanged. After the fix (f07c9cad): 20 of 20 runs passed, 770 tests each, --maxWorkers=28.
- 2026-12-11 (orchestrator): Final evidence (review 2): fixes kept only where a run failed; 5 s budgets removed. 20-run check on d9b2f128: 19/20 (excluded-pages add-by-URL timed out at 5262 ms, run 1) -> pasted the URL. 20-run check on ee982e30: 20/20 passed, 770 tests each, --maxWorkers=28.
- 2026-12-11 (orchestrator): in_review -> done
