---
key: AIAD-458
type: task
title: Run the AIAD-217 load test on the Production-like stack before go-live
status: backlog
parent: AIAD-83
labels:
  - external
  - risk:medium
  - qa
estimate: M
---
## Goal
People run the scripts of AIAD-217 on the Production-like stack before go-live and record the result. Agents never touch Production. This is follow-up work of AIAD-217 and is not sprint-3 work.

Steps and settings (details in `perf/README.md`):
- Seed 3 synthetic tenants with 24 months of data (`--scale perf`).
- Create one manual Entra sign-in session per user and tenant. A script cannot log in.
- Profile run: 50 concurrent users for 15 minutes (40 dashboard, 10 chat).
- Contention run (fair share): 30 users for 5 minutes. Use one Locust process. Do not use `--processes` or workers.
- Run the Playwright timing spec `frontend/e2e/perf-timing.spec.ts` against the three prebuilt dashboards while the profile runs.
- Thresholds: p95 of each dashboard load below 2 s (REQ-071); error rate below 1% (REQ-073); each active tenant gets at least 1/n of the provider grants minus 5 points (REQ-081). The 5-point tolerance is the engineer's proposal. The Tech Lead must confirm it.
- Record the result in this item: date, commit SHA, stack size, p95 per dashboard, error rate, shares per tenant, PASS or FAIL. Attach `perf/out_stats.csv` and the two verdict files `perf/out-profile-verdict.json` and `perf/out-contention-verdict.json`. Do not commit them or the session files. The QA report takes the result from there.

## Areas likely touched
- `perf/README.md` (only to correct it after the run)
- no code change expected

## Acceptance checks
- Given the Production-like stack with 3 seeded synthetic tenants, when the 15-minute profile run with 50 users ends, then the verdict file shows p95 below 2000 ms for every `REQ-071 load` line and an error rate below 1%.
- Given 3 tenants that send chat messages at full speed in one Locust process, when the contention run ends, then each tenant has at least 1/3 minus 5 points of the grants, and the Tech Lead has confirmed the 5-point tolerance.
- Given the Playwright timing spec and a valid session, when it runs against the three prebuilt dashboards, then the p95 of each is below 2000 ms.
- Given the finished runs, when a person closes this item, then the item holds the result note and the verdict files, and the QA report links to it.

## Dependencies
- AIAD-217

## Log
- 2026-12-09 (qa-engineer): created
