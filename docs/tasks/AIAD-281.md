# AIAD-281: Map Jira records from raw into core after each sync page (AIAD-274 Part B)

**Story:** AIAD-20 · **Requirement IDs:** REQ-016, REQ-004, REQ-075, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:high — Writes personal data (Jira assignee links) into `core`. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-274 (Part A, TeamOS mapping, PR #138: the pattern to copy), AIAD-270 (`sync/hooks.py`, PR #129), AIAD-152 (`aggregate.refresh` reads `core.issue`, PR #148)
**Branch:** `feat/AIAD-281-jira-raw-to-core` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)
**Migration:** no · **Workflows (`.github/workflows/`):** no
**Priority note:** Jira is optional and not used now (Tech Lead 2026-11-26). Build and test on synthetic data only.

## Why
The Jira connector (AIAD-134) writes `raw.record` only. `HOOKS` in `backend/src/aiad/sync/hooks.py` has `moco` and `notion` (Part A), not `jira`. So Jira sprints, issues and status changes stop in `raw`, and the delivery-health aggregates of AIAD-152 (`core.issue`, `core.sprint`, `core.issue_status_change`) get no Jira data. This task is Part B of the AIAD-274 brief (`docs/tasks/AIAD-274.md`, section "Part B: Jira"); this file restates it with the lessons from the PR #138 and PR #148 reviews, so you need not read that brief.

## Goal
After each Jira sync page is written to `raw`, the mapped `core` rows are upserted in the same transaction. Links that point to a record of a later page are set at run end. A re-run creates no duplicate. A Jira run ends with one `aggregate.refresh` job, so delivery health is fresh.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/jira/core_mapping.py` (new): `map_jira(session, tenant_id, records)` (after_page) and `map_deferred_jira_links(session, tenant_id, *, limit=...)` (after_run).
  - `backend/src/aiad/sync/hooks.py`: add `"jira": SourceHooks(after_page=map_jira, after_run=map_deferred_jira_links)`; queue `aggregate.refresh` for `jira` as for `moco` in `finish_run`; update the module docstring.
  - `backend/tests/connectors/jira/test_core_mapping.py` (new).
  - `backend/tests/sync/test_factories.py`: in `test_req007_only_a_moco_run_queues_one_aggregate_refresh_without_duplicates`, Jira now queues 1; rename the test (for example `..._moco_and_jira_runs_queue_one_aggregate_refresh_...`).
- Pattern to copy: `backend/src/aiad/connectors/teamos/core_mapping.py` (Part A). It shows `filter_payload` (`aiad.sync.raw_writer`), the `CoreCounts` result, `_upsert` with `insert(...).on_conflict_do_update` on `(tenant_id, source, source_id)`, `_ids` lookups, and the run-end query with `exists()`. Tests: `backend/tests/connectors/teamos/test_core_mapping.py` (tenant session, rollback test, `run_backfill` with the `opened()` helper from `sync.conftest`).
- Hook interface (`backend/src/aiad/sync/hooks.py`): `SourceHooks(after_page: Callable[[AsyncSession, str, Sequence[RawRecord]], Awaitable[object]] | None, after_run: Callable[[AsyncSession, str], Awaitable[object]] | None)`. `after_page` runs in the transaction of the page's raw write; an error rolls the page back and fails the run with its cursor unchanged. `after_run` runs in `finish_run`, in the transaction of the last page.
- Raw entities (`backend/src/aiad/connectors/jira/mapping.py`, `ALLOWLISTS`): `sprint` (`name`, `state`, `start`, `end`, `complete`, `board_id`), `issue` (`key`, `project`, `type`, `status`, `priority`, `assignee_id`, `created`, `updated`, `resolved`, `sprint_id`, `epic_key`), `issue_status_change` (`issue_key`, `from`, `to`, `changed_at`, `author_id`). Source ID: Jira's numeric ID; a status change is `<issue id>-<history id>`. Source constant: `"jira"` (`connectors/jira/connector.py`).
- Page order: a fresh run yields the sprint page first, then issue pages. Each issue page holds the issues and then their status changes. A resumed run can skip the sprint page.
- Models (`backend/src/aiad/model/core.py`): `Project` (`name` NOT NULL, `client_id`, `status`), `Sprint` (`project_id`, `name` NOT NULL, `state`, `start_date`, `end_date`), `Issue` (`project_id`, `sprint_id`, `assignee_id`, `issue_key` NOT NULL, `issue_type`, `status` NOT NULL, `story_points`, `created_at` NOT NULL, `resolved_at`), `IssueStatusChange` (`issue_id` NOT NULL, `from_status`, `to_status` NOT NULL, `changed_at` NOT NULL), `PersonIdentity` (`source`, `external_id`, `person_id`). All tables exist (migrations `0003_core_people_time.py`, `0004_core_crm_issues_docs.py`).
- Mapping:
  - `issue.project` → `core.project` (`source = 'jira'`, `source_id` = project key, `name` = project key, because the project name is not in the allowlist). On conflict, update nothing.
  - `sprint` → `core.sprint` (`name`, `state`, `start_date`, `end_date` as dates from `start` / `end`). `project_id` stays `NULL` at page time.
  - `issue` → `core.issue` (`issue_key`, `issue_type` ← `type`, `status`, `created_at` ← `created`, `resolved_at` ← `resolved`, `project_id`, `sprint_id` via the `core.sprint` row with that source ID, else `NULL`). `assignee_id` = the `person_id` of the `core.person_identity` with `source = 'jira'` and `external_id` = the account ID, else `NULL`. `priority`, `epic_key` and `updated` stay in `raw`; `story_points` stays `NULL`.
  - `issue_status_change` → `core.issue_status_change` (`issue_id` via the `core.issue` with that `issue_key` in the same tenant and source, `from_status` ← `from`, `to_status` ← `to`, `changed_at`). `author_id` is not stored in `core`.
  - Skip and count (log the count only) a record that cannot fill a NOT NULL column: an issue without `key`, `status` or a valid `created`; a sprint without `name`; a status change without `to`, a valid `changed_at`, or an existing issue.
- Run end (`map_deferred_jira_links`), with a limit per run like `map_deferred_links`:
  1. `core.issue` rows with `sprint_id IS NULL` whose raw payload `sprint_id` names a `core.sprint` that now exists: set `sprint_id`.
  2. `core.sprint` rows with `project_id IS NULL` that have at least one `core.issue` with a `project_id`: set `project_id` to the project with the most issues in that sprint (ties: the lowest `core.project.source_id`).
  Put the "target exists" condition in SQL with `exists()`, so rows that can never link do not use up the limit (PR #138 finding 1).
- Timestamps: Jira sends `2026-11-30T10:15:00.000+0100`. Parse to a timezone-aware datetime. A malformed value or a value without a zone must not raise: treat it as missing (skip the record when the column is NOT NULL; store `NULL` when it is nullable). Add unit tests for both formats and for a malformed value (PR #138 finding 3).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-016`, `### REQ-004`, `### REQ-075`, `### REQ-077`). Design: `docs/architecture.md` §3.1 (core tables), §5, §9 (PII inventory).

## Constraints
- No migration. If a column is missing, stop and tell the Orchestrator.
- Only allowlisted fields reach `core`: filter each payload through `ALLOWLISTS` again (REQ-077). An unknown entity raises (like Part A).
- TAL never reaches `core` (REQ-004): skip every issue whose `project` passes `mapping.is_excluded`, and every status change whose project part of `issue_key` (the text before the last `-`) passes `mapping.is_excluded`. Do not match on a bare text prefix: project `TALX` (`TALX-1`) is not TAL. Never create a `core.project` for TAL.
- De-duplicate by `source_id` per entity per page; the last record wins, as in `write_raw` (PR #138 finding 2). Without it, `on_conflict_do_update` fails with "cannot affect row a second time".
- Idempotent: the same page mapped twice gives the same rows.
- No record content, key, name or account ID in logs (REQ-070, REQ-077): counts and exception classes only.
- Do not create `core.person` or `core.person_identity` rows here. No task creates Jira identities yet, so `assignee_id` stays `NULL` until such rows exist.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078).
- One PR into `development`, Conventional Commits, under 400 changed lines. Stack per ADR-001; no new dependency.

## Out of scope
- Creating Jira person identities, and re-linking `assignee_id` after identities appear later.
- Outbox events or index updates for Jira (Jira text is not indexed by this task).
- Deletes and deselected projects (AIAD-154), cross-source links (AIAD-157), the cost of `refresh_issues` on 24 months of data (PR #148 review, finding 2; note a measurement on the item if you see slow tests).

## Done when
- [ ] Given a synthetic sprint page and an issue page with status changes, when the run ends, then `core.project` (key as name), `core.sprint` (with `project_id`), `core.issue` (with `project_id`, `sprint_id`) and `core.issue_status_change` rows exist (REQ-016, REQ-004).
- [ ] Given a resumed run whose issue page comes before its sprint exists in `core`, when the sprint arrives and the run ends, then the issue's `sprint_id` is set; issues that can never link do not use up the run-end limit (test with `limit=1` and the unlinkable row sorted first) (REQ-016).
- [ ] Given a raw issue of project TAL and its status change, when the page is mapped, then no `core` row for either exists and no `core.project` for TAL exists; an issue `TALX-1` of project `TALX` and its status change are mapped (REQ-004).
- [ ] Given an assignee with a `jira` identity, when the issue is mapped, then `assignee_id` is that person; without one, it is `NULL`.
- [ ] Given the same page twice, or one page with a repeated `source_id`, when it is mapped, then the row counts do not change and the last record wins.
- [ ] Given a mapping error on page 2 of a `run_backfill`, when the run fails, then the cursor stays at page 2, page 1 stays in `core`, and no `raw` or `core` row of page 2 exists.
- [ ] Given a Jira payload with an extra field outside the allowlist, when the page is mapped, then the second filter drops it before `core` (use a value that only the second filter removes, as in the Part A REQ-077 test) (REQ-077).
- [ ] Given a successful Jira run, when it ends, then exactly one `aggregate.refresh` job (dedupe key `aggregate.refresh:<tenant>`, lane `high`) is queued (REQ-075).
- [ ] Tests: integration tests on the tenant session (RLS); names or marks carry REQ-016 and REQ-004 (`@pytest.mark.req("REQ-016")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/jira tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge (risk:high).
- [ ] Item AIAD-281 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
