---
key: AIAD-532
type: task
title: Map Asana tasks into core as work items
status: done
parent: AIAD-488
labels:
  - backend
  - data
  - risk:high
estimate: M
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/455
---
## Goal
Asana tasks are in `core`, in the same model for all tenants, so that views and widgets can count them. Today only Asana projects reach `core`; tasks stop in `raw.record`. The task goes to a new table `core.work_item` with a link table to its projects. The Jira figures do not change, because Jira issues stay in `core.issue`. AIAD stores no task name in `core` and no assignee name (REQ-098).

## Areas likely touched
- A migration: `core.work_item` and `core.work_item_project`, with row-level security
- `backend/src/aiad/connectors/asana/core_mapping.py`, `backend/src/aiad/sync/reconcile.py`
- `docs/requirements.md` (REQ-098), `docs/architecture.md` section 5.3 and section 9, `docs/technical/data-model.md`

## Acceptance checks
- Given an Asana page with a project and its tasks, when the page is written to `raw`, then each task is in `core.work_item` and linked to its project in the same transaction (REQ-016, REQ-098).
- Given the same page twice, then the row counts do not change.
- Given a task that Asana deleted, or a task of a project that is no longer selected, then the nightly reconcile removes it from `core` (REQ-009).
- Given a user of another tenant, then no row is visible (REQ-016).

## Dependencies
- None.

## Log
- 2026-12-23 (main-session): created
- 2026-12-23 (main-session): backlog -> in_progress
- 2026-12-23 (main-session): in_progress -> in_review
- 2026-12-23 (main-session): The scope decision of 2026-12-23 is in OQ-58 D1 (docs/open-questions.md). The state rule (completed flag) and the counting rule (a task of two projects counts in each) are a proposal of the main session until the Tech Lead confirms them.
- 2026-12-23 (main-session): in_review -> done
