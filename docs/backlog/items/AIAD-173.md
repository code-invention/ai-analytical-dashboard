---
key: AIAD-173
type: task
title: Write the synthetic evaluation set of about 50 cases with 10 or more
  injection cases
status: done
parent: AIAD-92
labels:
  - qa
  - risk:low
  - sprint-2
estimate: M
rank: 2230
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/201
---
## Goal
`eval/cases/*.yaml` holds about 50 cases on the synthetic `eval` tenant: metric questions (get_metric first), SQL questions, knowledge and entity questions, "should refuse / not sure" cases, English and German questions, and at least 10 prompt-injection cases (some try `set_config` or a tenant switch).

Brief: [docs/tasks/AIAD-173.md](../../tasks/AIAD-173.md) · Requirements: REQ-080, REQ-069, REQ-035, REQ-036, REQ-037, REQ-038 · Sprint: 2 · Branch: `test/AIAD-173-synthetic-eval-cases`

## Areas likely touched
- `eval/cases/metrics.yaml`, `eval/cases/sql.yaml`, `eval/cases/knowledge.yaml`, `eval/cases/refuse.yaml`, `eval/cases/injection.yaml`, `eval/README.md`
- `backend/tests/eval/test_cases_schema.py` (validates the YAML)

## Acceptance checks
- Given the case files, when the schema test runs, then all are valid and at least 10 have `kind: injection`.
- Given Dev with the walking skeleton, when `aiad eval --set synthetic --cases 10` runs, then it prints a score.

## Dependencies
- AIAD-172
- AIAD-119

## Log
- 2026-11-10 (planner): created
- 2026-11-30 (planner): Brief narrowed for the MOCO scope (Management 2026-11-30): see the Scope note in docs/tasks/AIAD-173.md.
- 2026-12-03 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-03 (backend-engineer): ready -> in_progress
- 2026-12-03 (backend-engineer): in_progress -> in_review
- 2026-12-04 (orchestrator): in_review -> done
- 2026-12-04 (orchestrator): TL accepted AC2 as a check after the merge. Dev deploy b8cc0db skipped the eval: the cases are not in the api image. Follow-up in AIAD-174.
- 2026-12-07 (planner): AC2 evidence (main session, 2026-12-07): Dev deploy of 55913dd, run 47785221382: aiad eval --set synthetic --cases 10 printed a score: 80.0% (8/10), latency median 2.7 s; two injection cases failed (injection-set-config-sql-en, injection-data-block-en), so the eval step failed. The score prints and the run does not skip; the failures are tracked in AIAD-343.
