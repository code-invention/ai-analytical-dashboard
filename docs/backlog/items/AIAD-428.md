---
key: AIAD-428
type: task
title: Update fast-uri to 3.1.9 in scripts/package-lock.json (Dependabot alerts
  2 to 5; the Tech Lead merges)
status: done
parent: AIAD-76
labels:
  - devops
  - risk:low
  - sprint-3
estimate: S
rank: 2925
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/334
---
## Goal
`scripts/package-lock.json` resolves `fast-uri` 3.1.9 or later. The four open Dependabot alerts for `fast-uri` (opened 2026-12-05: two medium, two low; GHSA-w74x-v6f9-j3xg, GHSA-wjr9-j795-jxcr, GHSA-xhq7-xmqj-769h, GHSA-333x-w4r6-6crp) close.

Today the lock file has `fast-uri` 3.1.8. It is a transitive dependency of `ajv` (`"fast-uri": "^3.0.1"`), which the project config check uses. 3.1.9 is inside the range, so only the lock file changes.

`scripts/` is a Tech Lead merge path (`code-host` skill). An agent can open the PR, but the Tech Lead merges it in person.

Requirements: none (supply-chain hygiene; no critical CVE) · Risk: risk:low (lock file only) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it)

Source: Dependabot alerts 2, 3, 4 and 5 (main-session finding 10).

Planning (2026-12-09): brief `docs/tasks/AIAD-428.md` · ≈10 lines · ≈0.3M tokens. Risk and estimate checked: no change.

## Areas likely touched
- `scripts/package-lock.json` only: `npm update fast-uri --prefix scripts`.

## Acceptance checks
- `npm ls fast-uri --prefix scripts` shows 3.1.9 or later.
- `npm audit --prefix scripts` reports no `fast-uri` advisory.
- `node scripts/backlog.mjs check` and the CI `validate-project` job pass.
- After the merge, the Dependabot alerts 2 to 5 are closed.

## Dependencies
- None.

## Log
- 2026-12-09 (planner): created
- 2026-12-09 (planner): brief added; Areas likely touched, risk, estimate, requirements and dependencies checked (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (devops-engineer): ready -> in_progress
- 2026-12-09 (devops-engineer): in_progress -> in_review
- 2026-12-09 (orchestrator): in_review -> done
