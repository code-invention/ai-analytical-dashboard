# AIAD-342: Fix the flaky local Vitest tests of Client 360, the clients list and the dashboard filters

**Story:** AIAD-42 · **Requirement IDs:** REQ-024, REQ-027, REQ-030, REQ-076 · **Labels:** frontend · **Estimate:** S · **Sprint:** 3
**Risk:** risk:low — Test code only, no runtime behaviour, no personal data, no infrastructure. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-342-flaky-local-vitest` off `development`

## Goal
The three Vitest files below pass on every local run, as they do in CI. The root cause of the local failures is known, written in the PR, and fixed.

## Context
The Tech Lead reported on 2026-12-05 (answer 5, relayed by the Orchestrator on 2026-12-07) that these tests fail locally sometimes. CI has never shown the failure. No failure output was recorded, so the first step is to reproduce it.

### Files
- `frontend/src/features/client360/client360.test.tsx` (REQ-030, REQ-076)
- `frontend/src/features/client360/clients-list.test.tsx` (REQ-030, REQ-076)
- `frontend/src/routes/dashboards/dashboard-filters.test.tsx` (REQ-024, REQ-027)
- Shared test set-up: `frontend/vite.config.ts` (`test`: jsdom, `setupFiles: ['./src/test-setup.ts']`, coverage thresholds 80%), `frontend/src/test-setup.ts`.
- The code under test is next to each test file (`frontend/src/features/client360/`, `frontend/src/routes/dashboards/`). Change it only if the root cause is in that code.

### How to reproduce
1. `cd frontend && npm ci`.
2. Run the whole suite several times, as a developer does: `for i in $(seq 1 20); do npx vitest run || break; done`. Also run the three files alone, and run them under load (for example with `--maxWorkers` higher than the CPU count, or with another heavy process running), because a local machine is often slower or busier than the CI runner.
3. Record the failing test names, the error messages and how often each fails (for example 3 of 20 runs).

### Where to look first (hypotheses, not a fix)
- Timing: `findBy*` and `waitFor` use the 1000 ms default except where a test sets `{ timeout: 5000 }` (`client360.test.tsx`, line 101). A slow chart render or lazy import can pass that limit on a busy machine.
- Shared state between tests: `vi.stubGlobal('fetch', ...)` in `client360.test.tsx` without a matching restore, module-level caches or a query client shared by tests, timers left by an earlier test.
- Order: a failure that depends on which tests run before it in the same worker.

## Constraints
- Fix the root cause. Do not add retries (`retry`, `--retry`, a retry loop), do not raise every timeout globally, and do not skip or delete a test. A longer timeout on one specific wait is acceptable only when the PR shows that the wait is slow by design and not hiding a race.
- Keep each test's assertions and requirement ID tags; the behaviour under test must not change.
- No new dependency. Synthetic data only.
- One PR into `development`, Conventional Commits, under 400 changed lines.

## Out of scope
- Other flaky tests (E2E, backend). Note any that you see as a comment on the item.
- Changes to CI configuration.

## Done when
- [ ] The PR states the root cause with the evidence: the failing test names, the error messages and the failure rate before the fix.
- [ ] After the fix, 20 consecutive local runs of the whole Vitest suite pass, and the PR shows the command and the result.
- [ ] No retry, no skipped or deleted test, no global timeout change.
- [ ] End-to-end check: `cd frontend && for i in $(seq 1 20); do npx vitest run src/features/client360 src/routes/dashboards/dashboard-filters.test.tsx || exit 1; done && npm test`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-342 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
