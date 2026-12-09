---
key: AIAD-217
type: task
title: Write the Locust load test and Playwright timing for dashboards, chat and
  fair share
status: done
parent: AIAD-83
labels:
  - qa
  - risk:medium
  - sprint-3
estimate: M
rank: 3270
pr: "385"
---
## Goal
A Locust (MIT) profile runs 50 users for 15 minutes (40 dashboard, 10 chat) against the Production stack before go-live with `seed-synthetic --scale perf` for 3 tenants × 24 months; Playwright measures navigation start to all widgets rendered for the three prebuilt dashboards; a contention scenario checks the 1/n fair share.

Brief: [docs/tasks/AIAD-217.md](../../tasks/AIAD-217.md) · Requirements: REQ-071, REQ-073, REQ-081, REQ-072 · Sprint: 3 · Branch: `test/AIAD-217-performance-load-tests`

## Areas likely touched
- `perf/locustfile.py`, `perf/README.md`
- `frontend/e2e/perf-timing.spec.ts`

## Acceptance checks
- Given the run, when it ends, then the report shows p95 per prebuilt dashboard < 2 s (REQ-071) and error rate < 1% (REQ-073).
- Given 3 tenants at full chat load, when the run ends, then each got at least 1/3 of provider grants (REQ-081).

## Dependencies
- AIAD-184
- AIAD-185
- AIAD-183
- AIAD-162
- AIAD-119
- AIAD-207
- AIAD-449

## Log
- 2026-11-10 (planner): created
- 2026-12-09: backlog -> ready (dependencies done)
- 2026-12-09 (qa-engineer): ready -> in_progress
- 2026-12-09 (qa-engineer): Decision 2026-12-09 (Orchestrator under the standing instruction of the Tech Lead, docs/plan.md): AIAD-217 delivers the scripts, their documentation and a short smoke run. The 15-minute run with 50 users on the Production-like stack is a go-live step for people, because agents never touch Production and no Staging stack exists. Planner: please file a follow-up item 'Run the AIAD-217 load test on the Production-like stack and record the result (REQ-071, REQ-072, REQ-073, REQ-081)'. No threshold is claimed as met before it is measured. The perf scale of seed-synthetic already exists.
- 2026-12-09 (orchestrator): in_progress -> in_review
- 2026-12-09 (orchestrator): Decision 2026-12-09 (Orchestrator under the standing instruction of the Tech Lead, not a decision that the Tech Lead took in person): this task delivers the load scripts, the rules and a short smoke run against a fake API. No threshold of REQ-071, REQ-073 or REQ-081 is claimed as met. The full run on the Production-like stack is the follow-up AIAD-466 (work for people, before go-live). The 5-point tolerance of the REQ-081 rule is the engineer's proposal and waits for the Tech Lead. The perf/ dependencies are pinned and stay outside the SBOM and the audit until AIAD-467 is decided.
- 2026-12-09 (orchestrator): in_review -> done
