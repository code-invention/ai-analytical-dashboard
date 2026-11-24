---
key: AIAD-249
type: task
title: Remove the CI audit exception for picomatch GHSA-fc5q-39xc-vjpf when a
  fix ships, or by 2026-12-18
status: done
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-1
estimate: S
rank: 1480
---
## Goal
AIAD-248 adds a time-limited exception for picomatch GHSA-fc5q-39xc-vjpf to the frontend `npm audit` step in CI. The exception expires on 2026-12-18 and then fails the job. Remove the exception when picomatch ships a fixed version (bump or override to it), or by 2026-12-18 at the latest. Tech Lead decision, 2026-11-18.

Brief: [docs/tasks/AIAD-249.md](../../tasks/AIAD-249.md) · Sprint: 1 · Branch: `ci/AIAD-249-remove-picomatch-audit-exception` · Workflow change: the Tech Lead pushes (ADR-014)

## Areas likely touched
- `scripts/audit-gate.mjs` and `scripts/audit-gate.test.mjs` (the exception logic and its tests; delete both)
- `.github/workflows/ci.yml` (`audit` job: the frontend audit step, its name and comment; workflow change: the Tech Lead pushes it, ADR-014)
- `frontend/package.json` (`overrides`, only if needed), `frontend/package-lock.json`

## Acceptance checks
- The CI `audit` job has no exception for GHSA-fc5q-39xc-vjpf and is green, or the Tech Lead decides again before 2026-12-18.

## Dependencies
- AIAD-248

## Log
- 2026-11-18 (orchestrator): created
- 2026-11-19 (planner): Brief written (docs/tasks/AIAD-249.md). The exception lives in scripts/audit-gate.mjs (logic, expiry) and its tests, plus the audit step in ci.yml; Areas corrected. Raised to risk:high: the task changes .github/workflows/ci.yml (ADR-014 workflow handoff), as AIAD-242 and AIAD-250 do. Check on 2026-11-19: latest picomatch is 4.0.7, no fix yet.
- 2026-11-19 (planner): Tech Lead 2026-11-19: moved to Sprint 1, ranked last (rank 1480; highest other Sprint 1 rank is 1470); risk:high confirmed. Hard stop unchanged: the audit job fails again from 2026-12-19. promote --dry-run lists this item (AIAD-248 done, brief exists, no branch), so the next /sprint promote moves it to ready; Step 1 of the brief then stops it with a comment until picomatch ships a fix.
- 2026-11-23 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-24 (devops-engineer): ready -> in_progress
- 2026-11-24 (orchestrator): GHSA-fc5q-39xc-vjpf was withdrawn by GitHub on 2026-11-18 (no patched version; picomatch stays 4.0.7), so npm audit no longer reports it. The brief's Step 2 (bump or override) is skipped for that reason. If the advisory is published again, the audit job fails at once (fails closed). Pre-push review: code-reviewer APPROVE on c24ff1c.
- 2026-11-24 (orchestrator): in_progress -> done
