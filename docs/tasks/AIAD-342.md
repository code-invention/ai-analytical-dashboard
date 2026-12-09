# AIAD-342: Fix the flaky local Vitest tests of Client 360, the clients list and the dashboard filters

**Story:** AIAD-42 (REQ-030; `dashboard-filters.test.tsx` covers REQ-024 and REQ-027 of AIAD-36) · **Requirement IDs:** REQ-024, REQ-027, REQ-030, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — Test code only, no runtime behaviour, no personal data, no infrastructure. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-342-flaky-local-vitest` off `development`

## Goal
The three Vitest files below pass on every local run, as they do in CI. The root cause of the local failures is known, written in the PR, and fixed.

## Context
The Tech Lead reported on 2026-12-05 (answer 5, relayed by the Orchestrator on 2026-12-07) that these tests fail locally sometimes. CI has never shown the failure.

Known evidence (Orchestrator, 2026-12-07): three agents ran the full suite (`npm test --prefix frontend`) on the Windows host. Each run failed 1 or 2 tests, and a different test failed in each run:
- `client360.test.tsx`, "a fully linked client ... passes axe": the 5 s timeout of the chart wait ran out;
- a test in `clients-list.test.tsx`;
- a test in `dashboard-filters.test.tsx`.
Each file passes when it runs alone. So the failure appears only when the whole suite runs in parallel on a busy machine. No full error output was kept, so the first step is to reproduce it and record the output.

### Files
- `frontend/src/features/client360/client360.test.tsx` (REQ-030, REQ-076)
- `frontend/src/features/client360/clients-list.test.tsx` (REQ-030, REQ-076)
- `frontend/src/routes/dashboards/dashboard-filters.test.tsx` (REQ-024, REQ-027)
- Shared test set-up: `frontend/vite.config.ts` (`test`: jsdom, `setupFiles: ['./src/test-setup.ts']`, coverage thresholds 80%), `frontend/src/test-setup.ts`.
- The code under test is next to each test file (`frontend/src/features/client360/`, `frontend/src/routes/dashboards/`). Change it only if the root cause is in that code.

### How to reproduce
1. `cd frontend && npm ci`.
2. Run the whole suite 20 times, as a developer does: `for i in $(seq 1 20); do npx vitest run || break; done`. Then run it under load: `npx vitest run --maxWorkers=<more than the CPU count>`, and with another heavy process running. A local machine is often slower or busier than the CI runner. Run the three files alone too, for comparison.
3. Record the failing test names, the error messages and how often each fails (for example 3 of 20 runs).
4. If 20 or more runs of the whole suite, alone and under load, do not reproduce a failure: stop. Record the commands, the run count and the machine (OS, CPU count) as a comment on the item (`node scripts/backlog.mjs comment AIAD-342 "..." --by frontend-engineer`), and escalate to the Orchestrator. Do not commit a guessed fix.

### Where to look first (hypotheses, not a fix)
- Timing: `findBy*` and `waitFor` use the 1000 ms default except where a test sets `{ timeout: 5000 }` (`client360.test.tsx`, line 101). A slow chart render or lazy import can pass that limit on a busy machine.
- Shared state between tests: module-level caches, a query client shared by tests, or timers that an earlier test leaves. The `fetch` stubs are not the cause: all three files call `vi.unstubAllGlobals()` in `afterEach` (`client360.test.tsx`, line 12; `clients-list.test.tsx`, line 9; `dashboard-filters.test.tsx`, line 36).
- Parallel load: the failures appear only in full-suite runs. Compare the per-test duration in a full run with the duration when the file runs alone (`npx vitest run --reporter=verbose`).
- Order: a failure that depends on which tests run before it in the same worker.

## Constraints
- Decision 2026-12-09 (a decision of the Orchestrator under the standing instruction of the Tech Lead of 2026-12-09, `docs/plan.md`, section "Standing instruction"; the Tech Lead did not take it in person): (a) `frontend/src/features/data-sources/sync-import.test.tsx` and the long-name test of `frontend/src/features/mapping/mapping.test.tsx` are in scope, because each breaks the full-suite streak for the same reason (`userEvent.type` of a long text re-renders a large form on each key). (b) This machine runs several other agents, so files outside the scope can fail under that load. The evidence is: 20 consecutive passes of the in-scope files run together (`npx vitest run <the five files>` in a loop of 20), one passing run of the same files with `--maxWorkers` above the CPU count, and 5 full-suite runs (`npx vitest run`) with every failing test named. (c) Failures in files outside the scope go to a comment on the item and to a follow-up bug that the planner files.
- Fix the root cause. Do not add retries (`retry`, `--retry`, a retry loop), do not raise every timeout globally, and do not skip or delete a test. A longer timeout on one specific wait is acceptable only when the PR shows that the wait is slow by design and not hiding a race.
- Keep each test's assertions and requirement ID tags; the behaviour under test must not change.
- No new dependency. Synthetic data only.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- Other flaky tests (E2E, backend, and frontend files other than the five in scope). Note any that you see as a comment on the item.
- Changes to CI configuration.

## Done when
- [ ] The PR states the root cause with the evidence: the failing test names, the error messages and the failure rate before the fix. If no failure reproduced in 20 or more runs, the item has the comment of step 4 and the Orchestrator has the escalation, and there is no PR.
- [ ] After the fix, 20 consecutive local runs of the five in-scope files together pass, one run of the same files under load (`--maxWorkers` above the CPU count) passes, and 5 full-suite runs show every failing test by name (see the Decision of 2026-12-09). The PR shows the commands and the results.
- [ ] No retry, no skipped or deleted test, no global timeout change.
- [ ] End-to-end check: `cd frontend && F="src/features/client360/client360.test.tsx src/features/client360/clients-list.test.tsx src/routes/dashboards/dashboard-filters.test.tsx src/features/data-sources/sync-import.test.tsx src/features/mapping/mapping.test.tsx" && for i in $(seq 1 20); do npx vitest run $F || exit 1; done && npx vitest run $F --maxWorkers=$(( $(node -p "require('os').availableParallelism()") * 2 )) && for i in $(seq 1 5); do npx vitest run; done`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-342 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
