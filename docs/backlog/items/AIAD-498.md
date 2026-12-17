---
key: AIAD-498
type: task
title: Asana projects in core.project, link suggestions, reconciliation and
  synthetic data
status: done
parent: AIAD-488
labels:
  - backend
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/432
---
## Goal
Asana projects are in `core.project`, so an Admin links them to clients on the mapping screen. The nightly reconciliation removes Asana records that left the selection. The synthetic data set has Asana data.

Brief: [docs/tasks/AIAD-498.md](../../tasks/AIAD-498.md) · Requirements: REQ-098, REQ-009, REQ-016, REQ-017, REQ-078 · Risk: risk:high · Estimate: M · Branch: `feat/AIAD-498-asana-core-projects-reconcile` · Approx. lines: 380

## Areas likely touched
- `backend/src/aiad/connectors/asana/core_mapping.py` (new), `backend/src/aiad/connectors/asana/connector.py`, `backend/src/aiad/sync/hooks.py`, `backend/src/aiad/sync/reconcile.py`, `backend/src/aiad/synthetic/generator.py`, `backend/tests/connectors/asana/`, `backend/tests/sync/test_reconcile.py`.

## Acceptance checks
- Given an imported Asana project, then `core.project` has it with `source = 'asana'`, its name, its status and its dates (REQ-098, REQ-016).
- Given a tenant with Jira issues, when an Asana import with tasks runs, then `core.issue`, the issue aggregate and `curated.v_project_risk` hold the same rows and figures as before the import (REQ-098).
- Given Asana projects in `core.project`, when the link suggestion run starts, then it includes them, and the mapping API returns them with the source `asana` (REQ-017).
- Given a task that left all selected projects or that Asana deleted, when the reconciliation runs, then AIAD removes its record (REQ-009).
- Given a project that the Admin deselected, when the reconciliation runs, then AIAD removes the project from `raw` and `core` and the tasks that are in no other selected project (REQ-009).
- Given a reconciliation that removes more records than the limit of the mass-delete guard, then the guard stops it and "Manage" can show the counts (REQ-009).
- Given the synthetic generator, then it creates Asana projects and tasks without a real name, and the never-store test passes (REQ-078).
- End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana tests/sync/test_reconcile.py tests/metrics`

## Dependencies
- AIAD-496

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): Review of PR 429 (finding 4, GDPR): the PII inventory in docs/architecture.md section 9 does not list the Asana section names, which are free text. Add the row in the pull request of the Asana backend.
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
- 2026-12-17 (main-session): Batch approval: on 2026-12-17 the Tech Lead approved one batch pull request for AIAD-495, 496, 497 and 498 (one commit for each task, PR 432), so the 400-line aim and the one-branch-per-task rule do not apply to this pull request.
- 2026-12-17 (main-session): Review of PR 432 (finding 1), open for the Tech Lead: Asana projects in core.project are extra rows in curated.v_project_risk. The figures on the pages do not change (api/risk.py reads flagged rows only), but aiad_ai can read the view. Decision needed: accept the deviation, or a follow-up migration adds a source filter to the view.
