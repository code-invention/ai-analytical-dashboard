---
key: AIAD-480
type: task
title: Allow the four orjson 3.13.0 advisories in pip-audit until 2027-01-15
  (time-limited exception)
status: done
parent: AIAD-91
labels:
  - devops
  - risk:high
  - sprint-3
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/412
---
## Goal
Unblock CI. pip-audit reports four advisories for orjson 3.13.0 (PYSEC-2026-4403, -4404, -4405, -4406; memory-safety bugs in `loads()` and `dumps()`), with no fixed version. orjson comes in transitively through langgraph-checkpoint-postgres, langgraph-sdk and langsmith, so AIAD cannot remove it. The CI `audit` job failed on every PR (first seen on #409, 2026-12-11).

Tech Lead decision 2026-12-11: a time-limited exception. The pip-audit step ignores exactly these four IDs and fails on its own after 2027-01-15. When orjson ships a fix (Dependabot proposes it), upgrade and remove the exception.

## Areas likely touched
- `.github/workflows/ci.yml` (audit job, pip-audit step)

## Acceptance checks
- Given the four orjson advisories, when CI runs, then the audit job passes and every other advisory still fails it.
- Given a date after 2027-01-15, when CI runs, then the step fails with a message that names AIAD-480.
- Given a fixed orjson version, when it is in `backend/uv.lock`, then the `--ignore-vuln` flags and the expiry check are removed.

## Dependencies

## Log
- 2026-12-11 (orchestrator): created
- 2026-12-11 (orchestrator): backlog -> in_progress
- 2026-12-11 (orchestrator): in_progress -> in_review
- 2026-12-11 (orchestrator): Close (#412): APPROVE on a1dea8e6. Follow-up: add the exception (PYSEC-2026-4403..4406, until 2027-01-15, TL decision 2026-12-11) to the A06 row of docs/security/review-pack.md; put the renew-or-upgrade decision on the sprint status before 2027-01-15.
- 2026-12-11 (orchestrator): in_review -> done
