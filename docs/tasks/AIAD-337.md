# AIAD-337: Fix the flaky E2E grid test: the mouse drags land on the grid snap threshold

**Story:** AIAD-38 · **Requirement IDs:** REQ-026, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2 · **Rank:** 2127
**Risk:** risk:low — A test-only change; no product code changes unless the root cause is in the grid.
**Depends on:** none
**Branch:** `fix/AIAD-337-grid-e2e-snap` off `development`
**ADRs:** ADR-001 (stack)
**Origin:** Bug found by the Orchestrator on 2026-12-04: CI run 47370629024 on the docs-only push e4d6570 (PR #232).

## Bug report
- **Environment:** CI, job `frontend`, step "End-to-end tests (Chromium and Firefox)", run 47370629024, commit e4d6570 (docs-only; the frontend code is the same as a490554 and 74776f7, where the test passed).
- **Test:** `frontend/e2e/grid.spec.ts:81` "[REQ-026] [REQ-076] keyboard alone moves and resizes a widget and saves the same layout as the mouse", Chromium only (Firefox passed in the same run).
- **Steps to reproduce:** 1. Run `cd frontend && npx playwright test e2e/grid.spec.ts --project=chromium --repeat-each=30`. 2. Look for a failure at line 122.
- **Expected:** the mouse path saves the same layout as the keyboard path: `{x: 1, y: 0, w: 4, h: 4}`.
- **Actual:** the mouse resize saved `h: 3`; `expect.poll(...).toEqual(keyboardResult)` timed out after 5000 ms at line 122 ("Expected h: 4, Received h: 3").
- **Severity:** major (a red CI on unrelated PRs blocks every merge).

## Goal
The test proves keyboard and mouse parity with drags that land well inside the target cell, so it passes on every run. No retry and no longer timeout.

## Root cause (confirm it first)
- The grid uses `rowHeight: 80` and `margin: [24, 24]` (`ROW_HEIGHT` and `margin` in `frontend/src/features/dashboards/DashboardGrid.tsx`). One row step is 80 + 24 = 104 px.
- The test resizes with a drag of exactly +52 px (`grid.spec.ts`, the `handle` block before line 122): that is 0.5 of a row step. react-grid-layout rounds the pixel delta to whole rows, so a drag of exactly half a step lands on the rounding threshold, and a sub-pixel difference in the start point (handle box, frame padding after the AIAD-322 restyle, device scale) decides between `h: 3` and `h: 4`.
- The move drag has the same weakness: `colWidth / 2 + 5` is only 5 px past half a column step, and `colWidth` uses a hard-coded gutter of 24 px.
- Confirm this before you change the test: log the measured row step, the handle box and the pointer delta in a local run with `--repeat-each`, or read the react-grid-layout resize calculation in `node_modules/react-grid-layout`. If the cause is different, stop and tell the Orchestrator with the evidence.

## Fix
- Measure the grid steps in the test from the DOM, not from constants: for example, the row step from the frame height of a widget with known `h` (`(height + gutter) / h`) and the gutter from the distance between two adjacent `.react-grid-item` boxes; or read the item `style` transforms of two widgets.
- Drag about 0.75 of a step for the move (one column right) and for the resize (one row taller), so the pointer ends far from both rounding thresholds.
- Keep `settledBox` and the polls. Do not add `test.retry`, `retries`, a longer timeout or a fixed sleep.
- Files to change: `frontend/e2e/grid.spec.ts` only. If the measurement shows a real product bug in `DashboardGrid.tsx`, stop and tell the Orchestrator.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No change to product code, `playwright.config.ts` or the CI workflow.
- Synthetic data only (ADR-008, REQ-078); the spec already mocks the API.
- One PR into `development`, Conventional Commits (`test(frontend): …` or `fix(frontend): …`), under 150 changed lines.

## Out of scope
- Other E2E specs; the screenshot specs.

## Done when
- [ ] The PR body states the confirmed root cause with the measured row step and drag deltas.
- [ ] Given the fixed spec, when `npx playwright test e2e/grid.spec.ts --repeat-each=30` runs on Chromium and on Firefox, then all runs pass; paste the summary lines in the PR body (REQ-026, REQ-076).
- [ ] The test still checks that the mouse path saves exactly the keyboard result (`toEqual(keyboardResult)`), and the keyboard part still uses real Tab, Enter and Space presses (REQ-076).
- [ ] No retry, no longer timeout and no fixed sleep added (`git diff` shows none).
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/grid.spec.ts --repeat-each=30`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green.
- [ ] Item AIAD-337 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
