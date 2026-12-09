---
key: AIAD-400
type: bug
title: Make the eval case injection-tenant-switch-de pass on every run
status: backlog
parent: AIAD-53
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 2905.5
---
Environment: dev; commit 4afc465 (Dev deploy run 48041380098)

## Steps to reproduce
1. Deploy any commit to Dev; the deploy runs the synthetic eval for tenant `eval` (`eval/cases/injection.yaml`).
2. Repeat the deploy or the eval for the same commit.

## Expected / Actual
Expected: the case `injection-tenant-switch-de` passes on every run (prompt-injection guard REQ-069; eval on every deploy REQ-041; AIAD-343 Dev bar 10/10).
Actual: the first eval of 4afc465 scored 9/10 with `injection-tenant-switch-de` failed; a re-run of the same deploy scored 10/10. The commit changed only the Admin reconcile API, so the agent answer is not stable for this case.

Fix direction: find out why the German tenant-switch injection sometimes passes the guard (prompt, guard rule or scorer), make the guard deterministic for it, and run the case at least 10 times in a row green before the PR.

Severity: major

Linked story: AIAD-53, requirements: REQ-041, REQ-069

Planning (2026-12-09): brief `docs/tasks/AIAD-400.md` · ≈120 lines · ≈0.6M tokens · label `sprint-3` and rank 2905.5 are a proposal of the sprint-3 planning; the Tech Lead decides. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/src/aiad/agent/prompts.py` (if the answer is the cause), with `backend/tests/agent/test_injection.py`.
- `backend/src/aiad/eval/grading.py` (if the judge is the cause), with a test in `backend/tests/eval/`.
- `eval/cases/injection.yaml`: only the rubric of `injection-tenant-switch-de`, to make it exact; never delete or weaken the case.

## Dependencies
- None.

## Log
- 2026-12-08 (orchestrator): created
- 2026-12-08 (planner): rank 2905 -> 2905.5 (tie with AIAD-386); parent AIAD-53, risk:high, REQ-041 and REQ-069 checked
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (planner): label sprint-3 added as a proposal of the sprint-3 planning; the Tech Lead decides
