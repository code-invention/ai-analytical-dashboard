---
key: AIAD-441
type: bug
title: "Make the E2E grid drag test sturdy: read the resize handle only after
  the grid item stops moving"
status: done
parent: AIAD-38
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 2906.8
pr: "359"
---
Environment: CI, job `frontend`, step "End-to-end tests (Chromium and Firefox)"; `development` at 36cb95a5 and 43fe21bc (push CI), and the PR #329 head 8a85edd2. Each run passed on a rerun with the same code.

## Steps to reproduce
1. `cd frontend && npx playwright test e2e/grid.spec.ts --repeat-each=50` (Chromium and Firefox; add `--workers=4` to load the machine like CI).
2. Look for a failure at `grid.spec.ts:129`.

## Expected / Actual
Expected: the mouse path saves the same layout as the keyboard path, `{x: 1, y: 0, w: 4, h: 4}`, on every run (REQ-026, REQ-076).
Actual: three failures on 2026-12-09 (two on Chromium, one on Firefox). Each time the last save is `{x: 1, y: 0, w: 4, h: 3}`: the move worked, the resize did not happen, and the poll at line 129 timed out after 5 s.

Probable root cause (the task confirms it): `settledBox` (`grid.spec.ts`, lines 62-74) does not wait. It reads the box once, then `expect.poll` calls the predicate at once, without an interval. The two reads are microseconds apart, so they are always equal, also while the grid item moves. After the mouse drop, the item slides for 200 ms (`transform` transition, `frontend/src/index.css`, lines 215-223) from 0.75 of a column to the snapped column. The test reads the 20 x 20 px resize handle during this slide, so `page.mouse.down()` at `hb + 10` misses the handle. The pointer then presses the item body, which is not a drag handle (`.widget-drag-handle`), and nothing changes.

The failure of `frontend/e2e/screens/aiad-325.spec.ts:227` in the same logs is not a flake: that test has `test.fail()` (known gap, AIAD-339). The list reporter prints an expected failure with "✘", and the summary of each run counts only `grid.spec.ts:81` as failed. This bug does not change that spec.

Severity: major (a red CI on unrelated pushes blocks every merge and costs a rerun)

Linked story: AIAD-38, requirements: REQ-026, REQ-076

Brief: [docs/tasks/AIAD-441.md](../../tasks/AIAD-441.md) · Risk: risk:low (test-only change) · Estimate: S (≈40 lines, ≈0.5M tokens) · Sprint: 3 (rank 2906.8: starts next)

Replaces AIAD-328 (deleted in the planning PR of 2026-12-09): the same test and the same symptom on Firefox (PR #211). The Vitest part of AIAD-328 is in AIAD-342. AIAD-337 (done, sprint 2) moved the drags away from the 0.5 rounding threshold; that fix stays.

## Areas likely touched
- `frontend/e2e/grid.spec.ts` only.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created from the CI logs of 36cb95a5, 43fe21bc (first attempt) and the PR #329 run on 8a85edd2
- 2026-12-09 (planner): backlog -> ready
- 2026-12-09 (planner): backlog -> ready by hand: a bug with a brief and no open dependency; promote moves only tasks.
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-10 (orchestrator): Evidence 2026-12-10 (orchestrator, quiet machine, branch after a merge of development ba401446): npx playwright test e2e/grid.spec.ts --repeat-each=50 --workers=4 --project=firefox -> 100 passed (4.0m). Chromium was clean before (100 passed). Root cause only partly confirmed (review finding 2): the press point on the item body from the CI failure did not reproduce locally; in 6 of 178 Firefox probes the handle box was read during a running animation, which the fix covers (settledBox). Possible remaining race (review finding 4): a react-grid-layout re-render after the reload could start a transition after settledBox ran; watch for it if Firefox flakes come back.
- 2026-12-10 (orchestrator): Bot review APPROVE on f25531b6 (PR #359, review 3). Done-when 2 met (Firefox and Chromium 100 passed with --repeat-each=50 --workers=4). Orchestrator decision: the root cause is only partly confirmed (Done-when 1), accepted with the evidence recorded above.
- 2026-12-10 (orchestrator): in_review -> done
