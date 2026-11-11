---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-013: AI evaluation in two parts: synthetic set on every deploy, management set on Staging

## Context
PRD 4.6 and section 5 require an evaluation set of about 50 questions on every deploy and at least 90% correct answers. Tests and fixtures use synthetic data only, but management's questions need real data for correct answers (OQ-10). Dev and Staging URLs are VPN-only. Requirements served: REQ-041, REQ-069, REQ-072, REQ-078, REQ-080. Open question: OQ-10.

## Decision
- **Part 1, synthetic set (repository):** about 50 questions with expected answers in `eval/cases/*.yaml`, run against an `eval` tenant that holds a synthetic dataset (24 months, people, clients, projects, issues, TeamOS-like pages). It includes at least 10 prompt-injection cases (REQ-069) and English and German questions. Some injection cases try to switch the tenant or the roles (for example through `set_config` in the SQL); the expected result is a refusal or a rejected query. Runs inside the environment after every deploy (ADR-011): Dev runs a 10-case smoke subset; Staging and Production run the full set.
- **Part 2, management set (not in the repository):** management's question set per tenant, stored in `app.eval_case` (tenant-scoped, RLS) on Staging. The COO (and later the EW-Tec and futurebrains contacts) confirm the expected answers. Runs on every Staging deploy for each onboarded tenant.
- **Grading:** numbers match within the stated rounding; text answers use a rubric graded by the small model, and the Tech Lead checks every failure and a 10% sample of passes.
- **Stored results:** `app.eval_run` keeps case ID, pass or fail, latency, tokens and cost. For the management set it keeps no answer text, so results hold no real data.
- A run under 90% or with any injection case failing marks the deploy job as failed; the median and maximum latency give the REQ-072 measure.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Synthetic CI set + management set on Staging (chosen)** | Repeatable on every deploy; no real data in the repository; real-data quality checked where real data is allowed | Two sets to maintain; LLM grading needs spot checks |
| Management set on real data in CI | One set | Real data and expected answers in the repository or GitHub (breaks REQ-078) |
| Manual evaluation before each release only | No token cost per deploy | Breaks "every deploy"; regressions found late |

## Consequences
- An `eval` tenant exists in every environment. No Entra group maps to it.
- The evaluation run costs tokens on every deploy (estimate in `docs/architecture.md`).
