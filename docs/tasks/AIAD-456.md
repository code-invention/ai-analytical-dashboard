# AIAD-456: Make the full Vitest suite stable under load

**Story:** AIAD-358 · **Requirement IDs:** REQ-093, REQ-089, REQ-087, REQ-088, REQ-028, REQ-033, REQ-056, REQ-057, REQ-020, REQ-018, REQ-017, REQ-031, REQ-076 · **Labels:** frontend · **Estimate:** M · **Sprint:** 3 (rank 3410)
**Risk:** risk:low — test code only (product code only if the root cause is a real race, as in AIAD-342). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-342 (done, PR #356)
**Branch:** `fix/AIAD-456-vitest-suite-under-load` off `development` · **Approx. changed lines:** 200 to 380 · **Tokens:** ≈1.0M
**Planned:** 2026-12-10 (planner round 3 of sprint 3). Bug details: `docs/backlog/items/AIAD-456.md`.

## Bug report
- **Environment:** local `npx vitest run` in `frontend/` on a loaded Windows host; `development` after PR #356 (7025f4fe). CI is green.
- **Evidence (PR #356 body; 10 full-suite runs, 5 on 82951f4d and 5 on eb3ac9c9):** 17 tests in 11 files outside the AIAD-342 scope failed in at least one run. Set A = 5 runs on 82951f4d (39 files); set B = 5 runs on eb3ac9c9 (42 files). The numbers are the runs in which the test failed.

| File | Test (start of the title) | Set A | Set B | Total |
| --- | --- | --- | --- | --- |
| `src/features/data-sources/review-clients.test.tsx` | [REQ-093] a selection of more than 500 records goes in batches of 500 or fewer ... | 4 | 5 | 9 of 10 (also fails alone, PR #368) |
| same | [REQ-093] a failed later batch stops, tells how many clients AIAD created ... | 1 | 2 | 3 of 10 |
| `src/features/data-sources/connect-dialog.test.tsx` | [REQ-089] step 1 shows only the fields of the source ... | 2 | 3 | 5 of 10 |
| same | [REQ-089] a MOCO address of the wrong form ... | 1 | 0 | 1 of 10 |
| `src/routes/dashboards/drilldown-wiring.test.tsx` | [REQ-028] a KPI selection on the dashboard opens the panel ... | (file not yet there) | 3 | 3 of 5 |
| `src/features/dashboards/personal-dashboards.test.tsx` | [REQ-033] the tabs show counts and each tab lists its dashboards ... | 0 | 1 | 1 of 10 |
| `src/features/admin/ai/admin-ai.test.tsx` | [REQ-056] the audit list shows entries with a status word and has no axe violation | 1 | 1 | 2 of 10 |
| same | [REQ-056] applying filters sends them with a time zone | 1 | 0 | 1 of 10 |
| `src/features/data-sources/data-sources.test.tsx` | [REQ-087] an Admin sees "Data sources" in the sidebar ... four cards | 2 | 1 | 3 of 10 |
| same | [REQ-088] a failed call shows the error state ... | 1 | 0 | 1 of 10 |
| `src/routes/admin/excluded-pages.test.tsx` | [REQ-057] the list shows the page, the count and the reconciliation note ... | 0 | 1 | 1 of 10 |
| `src/features/metrics/metrics.test.tsx` | [REQ-020] shows definition, version, status, approver and date ... | 2 | 1 | 3 of 10 |
| same | [REQ-020] shows approved v1 in use beside pending draft v2 ... | 1 | 0 | 1 of 10 |
| `src/features/mapping/people-mapping.test.tsx` | [REQ-018] [REQ-076] the identities dialog opens with the focus on its heading | 3 | 0 | 3 of 10 |
| `src/features/mapping/project-mapping.test.tsx` | [REQ-017] [REQ-076] lists project suggestions only ... | 4 | 0 | 4 of 10 |
| same | [REQ-017] confirming a project suggestion ... | 1 | 0 | 1 of 10 |
| `src/routes/dashboards/capacity.test.tsx` | [REQ-031] the page opens the seeded Capacity and Delivery dashboard ... | 1 | 0 | 1 of 10 |

- Before PR #356, `src/features/data-sources/manage-panel.test.tsx` and `src/widgets/WidgetRenderer.test.tsx` also failed under load. Include them in the repeated runs.
- **Severity:** minor (local runs only). The SubagentStop verification hook runs the full suite, so each flake costs an agent a rerun.

## Goal
The full Vitest suite passes 20 times in a row on a loaded machine, with no retry, no skipped test and no global timeout change.

## Context
- Files to change: the test files in the table (paths below `frontend/`). A shared helper (`frontend/src/test-setup.ts` or a test util) only if the root cause is shared.
- Read first: the AIAD-342 brief `docs/tasks/AIAD-342.md` and PR #356 (body and "Decisions"). It found these causes and fixes:
  - A cold first render of a route in the first test of a file: a warm-up `beforeAll` render with its own hook limit.
  - `userEvent.type` of a long text re-renders a large form on each key: use `click` and one `paste`.
  - A real race in product code (the search-pause timer of `routes/clients/index.tsx`): fake timers without `shouldAdvanceTime`, and `act(() => vi.advanceTimersByTimeAsync(...))`.
  - A file with many chained dialog waits: one file-level wait budget `configure({ asyncUtilTimeout: 5000 })` was accepted for `mapping.test.tsx` only, with a reason. Use it only with the same evidence, and name it in the PR body.
- `review-clients` "batches of 500" times out also alone: look first at the test data size (more than 500 rows rendered or typed) and at the number of awaited steps.

## Constraints
- No retry, no `.skip`, no global change of `testTimeout` or `asyncUtilTimeout` in `vite.config.ts` or `test-setup.ts`.
- A wait that is slow by design gets its own limit on that wait, with a comment that gives the reason and the measured time.
- Keep each test's meaning: the assertions and the requirement IDs in the titles stay.
- Under 400 changed lines. If it grows, split by folder (`features/data-sources`, the rest) and tell the Orchestrator.
- If 20 runs before the fix do not reproduce a file's failure, write the runs on this item and leave that file unchanged; no guessed fix.

## Out of scope
- The five files of AIAD-342 (`client360`, `clients-list`, `dashboard-filters`, `sync-import`, `mapping`), unless they fail in the runs of this task; then name them in the PR body.
- E2E (Playwright) specs; AIAD-441 covers the grid spec.

## Done when
- [ ] Acceptance checks: given the fix, when the full suite runs 20 times in a row with `--maxWorkers` at twice the CPU count, then every run passes. The PR names the root cause per file, with the failing test names and the failure rate before the fix.
- [ ] End-to-end check: `cd frontend && N=$(( $(node -p "require('os').availableParallelism()") * 2 )) && for i in $(seq 1 20); do npx vitest run --maxWorkers=$N || exit 1; done`
- [ ] Tests keep their requirement IDs in the titles; lint and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-456 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
