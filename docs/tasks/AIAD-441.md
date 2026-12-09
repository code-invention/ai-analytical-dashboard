# AIAD-441: Make the E2E grid drag test sturdy: read the resize handle only after the grid item stops moving

**Story:** AIAD-38 · **Requirement IDs:** REQ-026, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3 (rank 2906.8)
**Risk:** risk:low — a test-only change in one E2E spec; no product code. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-441-grid-e2e-settle` off `development` · **Approx. changed lines:** 40 · **Tokens:** ≈0.5M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Bug details: `docs/backlog/items/AIAD-441.md`.

## Bug report
- **Environment:** CI, job `frontend`, step "End-to-end tests (Chromium and Firefox)". Failed on 2026-12-09 on the push CI of `development` 36cb95a5 (Chromium), on the first attempt of the push CI of 43fe21bc (Chromium) and on the PR #329 head 8a85edd2 (Firefox). A rerun of the same code passed each time.
- **Test:** `frontend/e2e/grid.spec.ts:81` "[REQ-026] [REQ-076] keyboard alone moves and resizes a widget and saves the same layout as the mouse".
- **Expected:** the mouse path saves `{x: 1, y: 0, w: 4, h: 4}`, the same as the keyboard path.
- **Actual:** the last save is `{x: 1, y: 0, w: 4, h: 3}`. The move worked; the resize did not happen. `expect.poll(...).toEqual(keyboardResult)` at line 129 timed out after 5000 ms.
- **Severity:** major (a red CI on unrelated pushes blocks every merge).

## Goal
The mouse part of the test starts each drag on a grid item that does not move, with the pointer on the correct element. The test passes on every run on Chromium and Firefox. It still proves that the mouse saves exactly the keyboard result.

## Root cause (confirm it first)
- `settledBox` (`grid.spec.ts`, lines 62-74) reads the box into `prev` and then calls `expect.poll`. Playwright calls the predicate of `expect.poll` once at the start, with no interval. That first read is microseconds after `prev`, so it is equal and the function returns at once, also while the item moves. The function never waits.
- The grid item has a 200 ms `transform` transition (`frontend/src/index.css`, lines 215-223, inside `@media (prefers-reduced-motion: no-preference)`). After the move drop at 0.75 of a column, the item slides a quarter of a column to the snapped position.
- The test reads the resize handle box (`hb`, line 124) during that slide. The handle is 20 x 20 px (`index.css`, lines 197-204). `page.mouse.down()` at `hb + 10` then lands outside the handle, on the item body. The body is not a drag handle (`.widget-drag-handle`), so nothing changes and no resize save follows. This matches the received layout exactly (`x: 1`, `h: 3`).
- `box` (line 107) has the same weakness: the test reads it before any wait.
- Confirm this before the fix. For example, log `document.elementFromPoint` at the press point and `el.getAnimations().length` of the grid item in a local run with `--repeat-each=50 --workers=4`. If the cause is different, write the evidence in the PR body and tell the Orchestrator before you change the approach.

## Context
- Files to change: `frontend/e2e/grid.spec.ts` only.
- Fix direction (keep it small):
  1. Replace `settledBox` with a wait that really waits. Wait until the grid item has no running animation, then read the box: `await item.evaluate((el) => Promise.all(el.getAnimations({ subtree: true }).map((a) => a.finished)))`. CSS transitions show in `getAnimations()` in Chromium and Firefox. Or compare boxes that are at least one animation frame apart (`requestAnimationFrame` twice) until two reads are equal.
  2. Before each `page.mouse.down()`, check that the press point hits the intended element: `await handle.hover()` (Playwright waits until the element is stable and receives the pointer), or assert `document.elementFromPoint(x, y)` is inside the handle. Then press and move from that point.
  3. Read `box` (the move start point) only after the same wait.
  4. Keep the 0.75-step drags of AIAD-337, the DOM-measured steps and the final `toEqual(keyboardResult)`.
- Do not change `frontend/e2e/screens/aiad-325.spec.ts`. Its test at line 227 shows "✘" in the logs, but it has `test.fail()` (known gap; AIAD-339 removes it), and the run summaries count only `grid.spec.ts:81` as failed.
- Run locally: `cd frontend && npx playwright install chromium firefox` once, then the command in "Done when". Under Windows, run it in the dev container if a browser does not start.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. AIAD-337 brief (`docs/tasks/AIAD-337.md`) for the earlier fix of the same test.

## Constraints
- Make the test sturdy. Do not skip, delete, `fixme` or weaken the test. No `retries`, no longer timeout and no fixed `waitForTimeout` sleep.
- Turning off the transition (`test.use({ reducedMotion: 'reduce' })`) is allowed only as an extra step after items 1 and 2, if 50 repeats still fail. Say so in the PR body.
- No change to product code, `playwright.config.ts` or `.github/workflows/`. If the evidence shows a product bug in `DashboardGrid.tsx`, stop and tell the Orchestrator.
- Synthetic data only (ADR-008, REQ-078); the spec mocks the API already.
- One PR into `development`, Conventional Commits (`test(frontend): …`), under 100 changed lines.

## Out of scope
- Other E2E specs, the screenshot specs and the Vitest flakes (AIAD-342).
- The `e2e-stack` apt step timeout (AIAD-430).

## Done when
- [ ] The PR body states the confirmed root cause with the evidence (press point target, running animations at the read).
- [ ] Given the fixed spec, when `npx playwright test e2e/grid.spec.ts --repeat-each=50 --workers=4` runs on Chromium and on Firefox, then all runs pass. Paste the summary lines in the PR body (REQ-026, REQ-076).
- [ ] The test still asserts that the mouse path saves exactly the keyboard result, and the keyboard part still uses real Tab, Enter and Space presses (REQ-076).
- [ ] `git diff` shows no retry, no longer timeout, no fixed sleep and no skip.
- [ ] End-to-end check: `cd frontend && npx playwright test e2e/grid.spec.ts --repeat-each=50 --workers=4`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-441 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
