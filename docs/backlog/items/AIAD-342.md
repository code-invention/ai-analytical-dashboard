---
key: AIAD-342
type: task
title: Fix the flaky local Vitest tests of Client 360, the clients list and the
  dashboard filters
status: done
parent: AIAD-42
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: S
rank: 3400
---
## Goal
Three Vitest files fail locally sometimes, never in CI (Tech Lead answer 5 of 2026-12-05, relayed by the Orchestrator on 2026-12-07): `frontend/src/features/client360/client360.test.tsx`, `frontend/src/features/client360/clients-list.test.tsx` and `frontend/src/routes/dashboards/dashboard-filters.test.tsx`. Reproduce the failure with repeated local runs, find the root cause and fix it. Retries, skipped tests or global timeout changes are not a fix. If 20 or more runs (alone and under load) do not reproduce it, record the runs as a comment on this item and escalate to the Orchestrator; no guessed fix. Risk: risk:low. Estimate: S.

Parent AIAD-42 covers REQ-030 (the two Client 360 files). `dashboard-filters.test.tsx` covers REQ-024 and REQ-027 (AIAD-36).

Known evidence (2026-12-07): three agents saw full `npm test --prefix frontend` runs on the Windows host fail 1 or 2 tests, a different one each run (client360 "a fully linked client ... passes axe" with the 5 s chart timeout, clients-list, dashboard-filters). Each file passes alone.

Brief: [docs/tasks/AIAD-342.md](../../tasks/AIAD-342.md).

Requirements: REQ-024, REQ-027, REQ-030, REQ-076 · Sprint: 3

## Areas likely touched
- the three test files above; `frontend/src/test-setup.ts` or `frontend/vite.config.ts` only if the root cause is shared set-up

## Acceptance checks
- The PR states the root cause, with the failing test names, the error messages and the failure rate before the fix.
- 20 consecutive local runs of the five in-scope files together pass, one run of the same files under load (`--maxWorkers` above the CPU count) passes, and 5 full-suite runs show every failing test by name (Decision of 2026-12-09 in the brief).
- End-to-end check: the command in the "Done when" of the brief, unchanged.

## Dependencies
- None.

## Log
- 2026-12-07 (planner): created
- 2026-12-07 (planner): re-keyed from AIAD-341
- 2026-12-07 (planner): brief written (Tech Lead answer 5, 2026-12-05, relayed by the Orchestrator on 2026-12-07); sprint-3, rank 3400.
- 2026-12-07 (planner): review of PR #250 (16291ba): fetch-stub hypothesis removed (all three files unstub in afterEach); no-reproduction path and the known evidence of 2026-12-07 added; end-to-end check loops the whole suite plus one loaded run; parent scope noted.
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (frontend-engineer): ready -> in_progress
- 2026-12-09 (planner): AIAD-328 is deleted (replaced by AIAD-441 for the E2E grid test). Its Vitest note: frontend/src/features/metrics/metrics.test.tsx also failed once under local load on 2026-12-04 (REQ-020); check it in the same repeated runs.
- 2026-12-09 (frontend-engineer): in_progress -> in_review
- 2026-12-09 (frontend-engineer): PR: https://github.com/code-invention/ai-analytical-dashboard/pull/356
- 2026-12-09 (frontend-engineer): Other flaky Vitest files, outside the scope of AIAD-342 (not edited here). From the review of PR 356: connect-dialog, review-clients, manage-panel, metrics, excluded-pages, personal-dashboards and WidgetRenderer tests failed in the first engineer's full-suite runs under load (mostly the 1 s findBy default or the 5 s test default on a busy machine; counts were not kept per file). In my runs of the five in-scope files (1 to 3 other agents' load, up to 8 agents later) the failures were: clients-list 'a row opens Client 360' (Unable to find role link, 1454 ms, 1 run), clients-list 'lists the clients with a count' (test timeout 6358 ms, 1 run), dashboard-filters 'a widget without a result shows the error state' (1244 ms, 1 run), mapping 'a 404 undefined on link' (Unable to find button, 1413 ms, 1 run), mapping 'shows the AIAD clients with their linked source records' (test timeout 5410 ms, 1 run), sync-import 'a pasted link of a database' (test timeout 5167 ms, 1 run) and 'a source that is not connected but keeps a saved database' (Unable to find button Connect TeamOS, 2054 ms, 1 run), plus one Vitest worker start timeout ('Timeout waiting for worker to respond', loop 19). All came with 8 other agents on the machine. The planner should file a follow-up bug for the load sensitivity of these files and the out-of-scope files above.
- 2026-12-09 (orchestrator): Evidence on the final code (head 82951f4d, 2026-12-09, run by the Orchestrator session): 20 of 20 loops of the five in-scope files passed (160 tests each) and the run with --maxWorkers=28 passed. The 5 full-suite runs (39 files, 638 tests) failed only in other files, 6, 4, 6, 4 and 5 tests per run. Failing tests and the number of runs out of 5: data-sources.test.tsx REQ-087 sidebar and four cards (2), REQ-088 error state and Try again (1); review-clients.test.tsx REQ-093 batches of 500 (4), REQ-093 failed later batch (1); people-mapping.test.tsx REQ-018 identities dialog focus (3); project-mapping.test.tsx REQ-017 lists project suggestions (4), REQ-017 confirming a suggestion (1); metrics.test.tsx REQ-020 definition and version (2), REQ-020 approved v1 beside draft v2 (1); connect-dialog.test.tsx REQ-089 step 1 fields (2), REQ-089 wrong MOCO address (1); capacity.test.tsx REQ-031 seeded dashboard (1); admin-ai.test.tsx REQ-056 filters with time zone (1), REQ-056 audit list axe (1). These 14 tests in 8 files are out of scope by the Decision of 2026-12-09 and go to a follow-up bug. Decision 2026-12-09 (Orchestrator under the standing instruction): mapping.test.tsx keeps one file-level wait budget of 5 s, because evidence run 2 failed in a mapping dialog test; the other file-level limits stay removed.
- 2026-12-09 (orchestrator): Evidence on the reviewed head eb3ac9c9 (2026-12-09, run by the Orchestrator session after the merge of development with AIAD-195): 20 of 20 loops of the five in-scope files passed and the run with --maxWorkers=28 passed. The 5 full-suite runs (42 files, 660 tests) failed only in files outside this task: 1, 4, 4, 4 and 5 tests per run. Bot review APPROVE on eb3ac9c9 (PR #356). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) the Done-when is narrowed from 20 full-suite runs to 20 runs of the five in-scope files; (2) mapping.test.tsx keeps one file-level wait budget of 5 s; (3) the flaky tests in the other files go to a follow-up bug that the planner files in the next planning round. The Tech Lead confirms or reverses (Tech Lead check line of the review).
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-10 (planner): Tech Lead decision 2026-12-10 (in person): the narrowed Done-when is confirmed. The evidence is 20 runs of the five in-scope files, not 20 full-suite runs. The flaky tests in other files go to AIAD-456 (sprint 3, planner round 3 of 2026-12-10).
