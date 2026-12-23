# AIAD-532: Map Asana tasks into core as work items

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-016, REQ-009, REQ-066, REQ-077 · **Labels:** backend, data · **Estimate:** M
**Risk:** risk:high — A migration adds two `core` tables with row-level security, and the nightly reconcile deletes from them. The tables hold no personal data: a work item has no name, no text and no person. No auth change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-531 (migration order only: 0068 follows 0067)
**Branch:** `feat/AIAD-532-asana-work-items` off `development` · **Approx. changed lines:** 350 of code and tests, plus docs
**Planned:** 2026-12-23 (main session, on the Tech Lead's word: build it directly, no orchestrator; the scope decision is in OQ-58 D1 of `docs/open-questions.md`).

## Goal
Asana tasks are in `core`, in the same model for all tenants, so that views and widgets can count them. Before this task, only the Asana projects reach `core`, and the tasks stop in `raw.record`. A user who syncs Asana then sees the projects in the mapping screens and no figure from the tasks.

## Context
- Migration 0068 adds `core.work_item` (the subtype, the completed flag and time, the created time and the due date of a task) and `core.work_item_project` (one row for each project of a work item). Both have the policies of the other `core` tables: the worker of the tenant reads and writes, and Management reads through the curated views.
- `map_asana` (`connectors/asana/core_mapping.py`) writes the projects and the tasks of a page in the transaction of the raw write. It writes the links of each task of the page again, so a task that left a project loses that link.
- A run reads one project after the other: the project record, then its tasks. A task of two projects comes once under each project. So the link to a project that the run did not read yet is written when the run reaches that project.
- Migration 0068 also fills both tables from the Asana tasks that are already in `raw.record`, with the rules of the mapper. The incremental sync reads a task again only when the task changes, so without this step a task of an earlier sync has no work item (review of PR #455).
- The reconcile knows `("asana", "task")` as `core.work_item`. `delete_core_rows` deletes the links of a work item or of a project that goes, as it does for each table that refers to a deleted row.

## Constraints
- An Asana task does not go to `core.issue`: the Jira figures read every row of that table without a source filter (REQ-098). The Jira figures must not change.
- A work item holds no name, no text and no person (REQ-077). The assignee ID stays in `raw.record`.
- The state of a task is its completed flag, not its section. A task of two projects counts in each of them. Both rules are a proposal of the main session until the Tech Lead confirms them (OQ-58 D1, changed 2026-12-23).
- Synthetic data only in code and tests (ADR-008, REQ-078).
- No Tech Lead merge path changes.

## Out of scope
- A view, a metric and widgets on the work items (AIAD-533).
- Asana people in `core`, and an Asana section in Client 360.

## Done when
- [x] Given an Asana page with a project and its tasks, when the page is written to `raw`, then each task is in `core.work_item` and linked to its projects in the same transaction (REQ-016, REQ-098).
- [x] Given the same page twice, then the row counts do not change (REQ-016).
- [x] Given a task that left a project, when a page holds the task again, then the link to that project is gone (REQ-098).
- [x] Given a task of two projects, when the run reaches the second project, then the task has both links (REQ-098).
- [x] Given tasks that are in `raw.record` before migration 0068, when the migration runs, then each task has the work item and the links that the mapper gives. A second run adds nothing (REQ-098, REQ-016).
- [x] Given a task that Asana deleted, or a task of a project that is no longer selected, then the nightly reconcile removes it from `core`, and a task that stays loses the link to a project that left (REQ-009).
- [x] Given the delete guard stops the reconcile, then no work item goes (REQ-009).
- [x] Given a user of another tenant, or a role that is not Management, then no row is visible. The worker of one tenant cannot write a row of another tenant (REQ-016, REQ-066).
- [x] Given an Asana import, then `core.issue` has no Asana row, and the Jira figures stay as they were (REQ-098).
- [x] A work item has no column for a name, a text or a person (REQ-077).
- [x] End-to-end check: `cd backend && uv run pytest -q tests/connectors/asana tests/sync/test_reconcile.py tests/db tests/isolation tests/compliance tests/metrics/test_asana_isolation.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-532 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
