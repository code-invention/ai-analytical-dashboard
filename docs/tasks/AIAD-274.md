# AIAD-274: Map Jira and TeamOS records from raw into core after each sync page

**Story:** AIAD-20 · **Requirement IDs:** REQ-016, REQ-005, REQ-004, REQ-017, REQ-021 · **Labels:** backend · **Estimate:** L = two PRs of M each (Part A TeamOS, Part B Jira; see "Split") · **Sprint:** 2 (first data-side tasks, before AIAD-152, AIAD-157, AIAD-154 and AIAD-182 need real core rows)
**Risk:** risk:high — Writes personal data (Jira assignees; TeamOS project and client names that can name people) into `core`. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Depends on:** AIAD-270 (adds `sync/hooks.py` with `SourceHooks`, `HOOKS` and `finish_run`; PR #129)
**Blocks:** AIAD-152 (delivery health reads `core.issue`, `core.sprint`, `core.issue_status_change`), AIAD-157 (link suggestions need TeamOS and Jira rows in `core.project` and `core.client`), AIAD-182 (Client 360), AIAD-154 (reconcile deletes from `core`), and the TeamOS index (AIAD-145 reads `core.document`). Real data only; those tasks can build on synthetic `core` rows in parallel.
**Branch:** Part A `feat/AIAD-274-teamos-raw-to-core`, Part B `feat/AIAD-274-jira-raw-to-core`, both off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
Gap found in AIAD-270 and listed in `docs/plan.md` §12 (risks of the re-plan): only MOCO pages are mapped from `raw.record` into `core` (`HOOKS` in `backend/src/aiad/sync/hooks.py` has only `"moco"`). The Jira connector (AIAD-134) and the TeamOS connector (AIAD-136) write `raw.record` only; their `mapping.py` modules build raw payloads, not `core` rows. The AIAD-136 Goal named "`core.document` metadata for the index", but nothing writes `core.document`. So Jira issues, sprints and status changes and TeamOS projects, clients and documents stop in `raw`, and the curated views, link suggestions, Client 360 and the index that read `core` get no real data. No existing backlog item covers this mapping (checked: AIAD-134, AIAD-136, AIAD-145, AIAD-152, AIAD-154, AIAD-157, AIAD-227).

## Goal
After each Jira or TeamOS sync page is written to `raw`, the mapped `core` rows are upserted in the same transaction. Links that point to a record of a later page are resolved at run end. A re-run creates no duplicate.

## Split
L: two PRs on this item, each M and under 400 changed lines. Part A first (Code Invention uses TeamOS; Jira is optional and not used now, Tech Lead 2026-11-26). If the Orchestrator prefers one item per PR, it creates a second item for Part B with this brief's Part B section; this brief stays valid.

## Context (both parts)
- Pattern to follow: `backend/src/aiad/connectors/moco/mapping.py` (`map_moco`, `map_deferred_time_entries`, `_upsert_named`, `_resolve`): upsert keyed on `(tenant_id, source, source_id)` with `on_conflict_do_update`, the input filtered through the connector allowlist again, run in the worker session that carries the tenant context (RLS).
- Hook interface (AIAD-270, `backend/src/aiad/sync/hooks.py`):
  `SourceHooks(after_page: Callable[[AsyncSession, str, Sequence[RawRecord]], Awaitable[object]] | None, after_run: Callable[[AsyncSession, str], Awaitable[object]] | None)`.
  `after_page` runs in the transaction of the page's raw write; an error rolls the page back and fails the run with its cursor unchanged. `after_run` runs in `finish_run`, in the transaction of the last page. Register `"notion"` (Part A) and `"jira"` (Part B) in `HOOKS`. Update the module docstring ("Only MOCO maps into `core` today").
- Models: `backend/src/aiad/model/core.py` (`Client`, `Project`, `Document`, `Sprint`, `Issue`, `IssueStatusChange`, `PersonIdentity`). Raw: `backend/src/aiad/model/raw.py` (`Record`: `source`, `source_id`, `entity`, `payload`).
- Run-end resolution: a record can reference a record of a later page (TeamOS returns projects and clients in any order; a resumed Jira run skips the sprint page). The `after_page` mapper leaves such a foreign key `NULL`. The `after_run` hook selects the `core` rows of this source with a `NULL` link whose raw payload names a target that now exists, and sets the link (like `map_deferred_time_entries`, with a limit per run).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill. Requirement text: `docs/requirements.md` (`### REQ-016`, `### REQ-005`, `### REQ-004`, `### REQ-017`, `### REQ-021`). Design: `docs/architecture.md` §3.1 (core tables), §5, §9 (PII inventory).

## Part A: TeamOS (internal source `notion`)
- Files: `backend/src/aiad/connectors/teamos/core_mapping.py` (new), `backend/src/aiad/sync/hooks.py`, `backend/tests/connectors/teamos/test_core_mapping.py` (new).
- Raw entities (`backend/src/aiad/connectors/teamos/mapping.py`, `ALLOWLISTS`): `project` (`name`, `client_ids`, `status`, `team_ids`, `roles`, `last_edited`), `client` (`name`, `status`, `website`, `industry`, `last_edited`), `document` (`title`, `url`, `last_edited`, `kind`, `parent_type`, `parent_id`). Source ID = the normalised Notion page ID. Source constant: `SOURCE = "notion"` (`connectors/teamos/connector.py`; the index uses the same value from `aiad.admin.excluded_pages.SOURCE`).
- Mapping:
  - `client` → `core.client` (`name`; `active` stays default). `website`, `industry` and `status` stay in `raw` (REQ-077: no KPI needs them in `core`).
  - `project` → `core.project` (`name`, `status`; `client_id` = the `core.client` row of the first entry of `client_ids` that exists, else `NULL` and resolved at run end). Other client IDs stay in `raw`; cross-source links are AIAD-157.
  - `document` → `core.document` (`title`, `url`, `last_edited_at`; `client_id` for `kind = "client"`, `project_id` for `kind = "project"`, pointing at the row of the same page).
  - A record without a `name` / `title` is skipped and counted (the columns are `NOT NULL`); log the count, never the content.
- `team_ids` and `roles` stay in `raw` (architecture §9: "later `core.team_member`"); not in this task.

## Part B: Jira (source `jira`)
- Files: `backend/src/aiad/connectors/jira/core_mapping.py` (new), `backend/src/aiad/sync/hooks.py`, `backend/tests/connectors/jira/test_core_mapping.py` (new).
- Raw entities (`backend/src/aiad/connectors/jira/mapping.py`, `ALLOWLISTS`): `sprint` (`name`, `state`, `start`, `end`, `complete`, `board_id`), `issue` (`key`, `project`, `type`, `status`, `priority`, `assignee_id`, `created`, `updated`, `resolved`, `sprint_id`, `epic_key`), `issue_status_change` (`issue_key`, `from`, `to`, `changed_at`, `author_id`). Source ID: Jira's numeric ID (status change: `<issue id>-<history id>`).
- A fresh run yields the sprint page first, then issue pages; each issue page holds the issues and then their status changes.
- Mapping:
  - `issue.project` → `core.project` (`source = 'jira'`, `source_id` = project key, `name` = project key, because the project name is not in the allowlist). Upsert on conflict updates nothing. Reject TAL again here (`mapping.is_excluded`): skip the record (REQ-004 defence in depth).
  - `sprint` → `core.sprint` (`name`, `state`, `start_date`, `end_date` as dates). `project_id` is set at run end from the issues of that sprint when it is `NULL`.
  - `issue` → `core.issue` (`issue_key`, `issue_type`, `status`, `created_at`, `resolved_at`, `project_id`, `sprint_id` via `core.sprint` source ID, else `NULL`). `assignee_id`: the `core.person` of the `core.person_identity` with `source = 'jira'` and `external_id` = the account ID, else `NULL`. `priority`, `epic_key` and `updated` stay in `raw`; `story_points` stays `NULL` (not synced).
  - `issue_status_change` → `core.issue_status_change` (`issue_id` via the issue key of the same tenant, `from_status`, `to_status`, `changed_at`). `author_id` is not stored in `core`.
  - Parse Jira timestamps such as `2026-11-30T10:15:00.000+0100` to timezone-aware datetimes; add a unit test for that format.
- Jira identities: no task creates `core.person_identity` rows for Jira yet, and the Jira email is not in the allowlist, so `assignee_id` stays `NULL` until such rows exist. Do not create identities or persons here; the planner reported this gap to the Orchestrator.

## Constraints
- No migration: every target table exists (migrations `0003_core_people_time.py`, `0004_core_crm_issues_docs.py`). If a column is missing, stop and tell the Orchestrator.
- Only allowlisted fields reach `core`; filter the payload through the connector's `ALLOWLISTS` again (REQ-077). Nothing from TAL or from an excluded TeamOS page reaches `core` (REQ-004, REQ-057).
- Idempotent: the same page mapped twice gives the same rows.
- No record content, name or e-mail in logs (REQ-070, REQ-077): counts and exception classes only.
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078).
- Each PR into `development` under 400 changed lines, Conventional Commits.
- Stack per ADR-001; no new dependency.

## Out of scope
- Publishing outbox events for `core.document` and registering the `index.update` handler in the worker (not wired today; the planner reported it to the Orchestrator).
- Creating Jira person identities (see Part B).
- `core.team_member` from TeamOS teams; HubSpot mapping (AIAD-153); deletes and deselected projects (AIAD-154); cross-source links (AIAD-157).

## Done when
- [ ] Part A: given a synthetic TeamOS page with a project, its client and both documents, when the sync page is written to `raw`, then `core.client`, `core.project` (with `client_id`) and two `core.document` rows exist in the same transaction (REQ-005, REQ-016).
- [ ] Part A: given a project page in an earlier page than its client page, when the run ends, then the project's `client_id` is set (REQ-016).
- [ ] Part A: given a mapping error, when the page is written, then neither the `raw` rows nor the `core` rows of that page exist and the cursor is unchanged.
- [ ] Part B: given a synthetic sprint page and an issue page with status changes, when the run ends, then `core.project` (key as name), `core.sprint` (with `project_id`), `core.issue` (with `project_id`, `sprint_id`) and `core.issue_status_change` rows exist (REQ-004, REQ-016).
- [ ] Part B: given a raw issue of project TAL, when the page is mapped, then no `core` row for it exists (REQ-004).
- [ ] Part B: given an assignee with a `jira` identity, when the issue is mapped, then `assignee_id` is that person; without one, it is `NULL`.
- [ ] Both: given the same page twice, when it is mapped, then the row counts do not change.
- [ ] Tests: integration tests on the tenant session (RLS); names or marks carry REQ-005 (Part A) or REQ-004 (Part B) and REQ-016 (`@pytest.mark.req("REQ-016")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: Part A `cd backend && uv run pytest -q tests/connectors/teamos tests/sync`; Part B `cd backend && uv run pytest -q tests/connectors/jira tests/sync`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-274 moved through `in_progress` → `in_review` (with PR links) → `done` with `node scripts/backlog.mjs` after both parts merge.
