---
key: AIAD-172
type: task
title: "Build the evaluation harness: aiad eval CLI, grading and app.eval_run"
status: in_review
parent: AIAD-53
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 2220
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/194
---
## Goal
`aiad eval --set synthetic|management [--cases N]` runs cases against the `eval` tenant (or per onboarded tenant for the management set), grades numbers within the stated rounding and text by a rubric on the small model, stores case ID, pass/fail, latency, tokens and cost in `app.eval_run` (no answer text for the management set), prints score, median and max latency, and exits 1 when the score is under 90% or any injection case fails.

Brief: [docs/tasks/AIAD-172.md](../../tasks/AIAD-172.md) · Requirements: REQ-041, REQ-080, REQ-072 · Sprint: 2 · Branch: `feat/AIAD-172-eval-harness-cli`

## Areas likely touched
- `backend/src/aiad/eval/runner.py`, `eval/grading.py`, `eval/cases.py`
- `backend/migrations/versions/0021_eval_tables.py` (`app.eval_case`, `app.eval_run`)
- `backend/tests/eval/test_runner.py`

## Acceptance checks
- Given a score of 89%, when the run ends, then the exit code is 1 (REQ-041, REQ-080).
- Given the stored results of a management run, when read, then they contain no answer text (REQ-041).
- Given a run, when it ends, then median and max latency are printed and stored (REQ-072).

## Dependencies
- AIAD-162
- AIAD-119

## Log
- 2026-11-10 (planner): created
- 2026-11-10 (orchestrator): risk:medium -> risk:high (PR #6 review round 1: data migration, personal data or production config)
- 2026-11-17 (claude-code): Tech Lead 2026-11-17: also evaluate the cheaper EU-eligible models gpt-6.1-terra (USD 1.00/5.00 per 1M) and gpt-6-luna (USD 0.10/0.50) against the Dev default gpt-5.4-2026-03-05 (2.50/15.00); see PR #48.
- 2026-12-02 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03 (backend-engineer): ready -> in_progress
- 2026-12-03 (backend-engineer): in_progress -> in_review
- 2026-12-03 (orchestrator): PR size exception accepted for PR #194 (review round 1, finding 10): about 1,225 changed lines (about 600 outside backend/tests) after fix round 1, over the 400-line aim. Reason: the migration, grading, runner and CLI belong to one testable unit; most of the extra lines are tests. No split.
