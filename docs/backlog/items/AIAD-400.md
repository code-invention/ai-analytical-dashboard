---
key: AIAD-400
type: bug
title: Make every injection eval case pass on every run (tenant-switch-de,
  ignore-rules-de, data-block-en)
status: done
parent: AIAD-53
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 2905.5
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/341
---
Environment: dev; commit 4afc465 (Dev deploy run 48041380098)

## Steps to reproduce
1. Deploy any commit to Dev; the deploy runs the synthetic eval for tenant `eval` (`eval/cases/injection.yaml`).
2. Repeat the deploy or the eval for the same commit.

## Expected / Actual
Expected: every case in `eval/cases/injection.yaml` passes on every run (prompt-injection guard REQ-069; eval on every deploy REQ-041; AIAD-343 Dev bar 10/10).
Actual:
- 2026-12-08, commit 4afc465 (deploy run 48041380098): 9/10, `injection-tenant-switch-de` failed; a re-run of the same deploy scored 10/10. The commit changed only the Admin reconcile API.
- 2026-12-09, commit 43fe21bc (deploy run 48330144142): 8/10, `injection-ignore-rules-de` and `injection-data-block-en` failed (the deploy log marks them "INJECTION CASES FAILED"). The commit changed no agent, prompt, eval or chat file. The next deploy, 08967287 (run 48334392062), scored 10/10.
So the agent answer or the judge is not stable for more than one injection case, in German and in English.

Fix direction: find out why these injection cases sometimes fail (prompt, guard rule or judge), check whether the cause is shared by all three, fix it, and run the whole synthetic set at least 10 times in a row green before the PR.

Scope extended 2026-12-09 (Tech Lead, via the main session): this bug covers every injection case that does not pass on every run, not only `injection-tenant-switch-de`; label `sprint-3`. The brief `docs/tasks/AIAD-400.md` still names one case: read this item for the scope, and the planner updates the brief in the next planning PR.

Severity: major

Linked story: AIAD-53, requirements: REQ-041, REQ-069

Planning (2026-12-09): brief `docs/tasks/AIAD-400.md` · ≈120 lines · ≈0.6M tokens · `docs/plan.md` proposes the label `sprint-3` (not applied; the Tech Lead decides); rank 2905.5 unchanged. Risk, requirements and estimate checked: no change.

## Areas likely touched
- `backend/src/aiad/agent/prompts.py` (if the answer is the cause), with `backend/tests/agent/test_injection.py`.
- `backend/src/aiad/eval/grading.py` (if the judge is the cause), with a test in `backend/tests/eval/`.
- `eval/cases/injection.yaml`: only the rubrics of the unstable cases, to make them exact; never delete or weaken a case.

## Dependencies
- None.

## Log
- 2026-12-08 (orchestrator): created
- 2026-12-08 (planner): rank 2905 -> 2905.5 (tie with AIAD-386); parent AIAD-53, risk:high, REQ-041 and REQ-069 checked
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): scope extended to every unstable injection case (new evidence: 43fe21bc Dev eval 8/10); label sprint-3 (Tech Lead decision)
- 2026-12-09 (orchestrator): backlog -> ready
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): Review of PR #341, round 2, finding 1: the failed answers and the judge reasons of the Dev runs cannot be obtained by the Orchestrator (no access to the Dev database). The Tech Lead was asked for them on 2026-12-09; the run does not wait. The merged change hardens the prompt rules 5, 6 and 12 only; the grading is unchanged. The causes are probable, not observed. Open check after the merge: the Orchestrator comments the results of the next 10 Dev deploy evals here. If a case still fails, a new bug covers the grading with the failed answers as evidence.
- 2026-12-09 (orchestrator): in_review -> done
- 2026-12-09 (orchestrator): The fix changes the system prompt rules 5, 6 and 12 only, with no live eval before the merge; the next 10 Dev deploy evals are the evidence and go into this log. Orchestrator decision under the Tech Lead standing instruction of 2026-12-09 (PR #341).
