# AIAD-269: Pass the high-water mark of the last successful sync run as since to the MOCO, Jira and TeamOS incremental syncs

**Story:** AIAD-20 · **Requirement IDs:** REQ-008, REQ-075, REQ-015 · **Labels:** backend · **Estimate:** M · **Sprint:** 1
**Risk:** risk:medium — Changes which source changes each incremental run reads (a wrong window can miss updates), but adds no field, credential, migration or production config.
**Depends on:** AIAD-138 (adds `sync/incremental.py`), AIAD-266 (changes `connectors/moco/connector.py`; wait for it to avoid a conflict)
**Blocks:** AIAD-270 (worker wiring)
**Branch:** `feat/AIAD-269-incremental-since-high-water-mark` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
AIAD-138 decision 2, option (b) (Tech Lead 2026-11-30). Today each connector picks its own fixed change window for an incremental run: MOCO `INCREMENTAL_DAYS = 35` (every entity updated in the last 35 days, every hour), Jira `INCREMENTAL_WINDOW = "-2h"`, TeamOS `INCREMENTAL_WINDOW = timedelta(days=2)`. If incremental runs fail for longer than the window (for example a source outage of three hours for Jira), the changes in the gap are never read until the next backfill. The AIAD-136 review asked for the same fix: "incremental since must come from the last successful run, not a fixed window". The MOCO window is also far wider than needed, which costs rate budget every hour.

## Goal
`run_incremental` computes `since` from the last successful run of the tenant and source and passes it to `Connector.incremental(cursor, since)`. All three connectors read changes from `since` on. With no successful run yet, each connector keeps its current default window.

## Context
- Files to change:
  - `backend/src/aiad/sync/contract.py`: `Connector.incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]` (timezone-aware UTC `datetime`; `None` means "use the connector's default window").
  - `backend/src/aiad/sync/incremental.py` (added by AIAD-138): compute `since` in the `start` step (same transaction that reads the cursor), pass it to `connector.incremental(cursor, since)`.
  - `backend/src/aiad/connectors/moco/connector.py`: `incremental(cursor, since)`; the window start is `since` (keep `today - INCREMENTAL_DAYS` as the fallback when `since` is `None`). Today `_fetch` sends `updated_after` as the start of the window day (`datetime.combine(window.start, time.min, UTC)`); send the exact `since` timestamp instead, so the window holds a `datetime`, not a `date`. The cursor `<entity>:<page>:<window>` stores the window, so a resumed run keeps its `since` (keep that behaviour and the old-cursor fallback in `_parse_cursor`). AIAD-266 adds area filtering to `_run`; keep it.
  - `backend/src/aiad/connectors/jira/connector.py`: `incremental(cursor, since)`. Jira JQL absolute dates use the time zone of the API user's profile, so do not send an absolute date. Send a relative clause in minutes: `updated >= -<n>m` with `n = ceil((now - since) / 60 s)`. Fallback when `since` is `None`: the current `INCREMENTAL_WINDOW` (`-2h`). Compute `n` once per run (the JQL is part of the pagination token flow; do not change it between pages).
  - `backend/src/aiad/connectors/teamos/connector.py`: `incremental(cursor, since)`; stop at pages edited before `since` (today `datetime.now(UTC) - INCREMENTAL_WINDOW`; keep that as the fallback).
  - Tests: `backend/tests/sync/test_incremental.py`, `backend/tests/connectors/moco/`, `backend/tests/connectors/jira/`, `backend/tests/connectors/teamos/` (update every fake or test connector that implements `incremental`).
- High-water mark (no migration): read `app.sync_run` (migration `0008_sync_tables.py`; columns `tenant_id`, `source`, `job_type`, `status` in `running|success|failed`, `started_at`; index `sync_run_source_started_idx`):
  `SELECT max(started_at) FROM app.sync_run WHERE tenant_id = :t AND source = :s AND status = 'success' AND job_type IN ('backfill', 'incremental')`
  `since = that value - SYNC_SINCE_SAFETY_MARGIN` (module constant, 10 minutes: covers clock skew between AIAD and the source, and records that change while a page is read). Use `started_at`, not `ended_at`: a record that changed during the run may have been read before the change. Count the backfill too, so the first incremental after a backfill starts at the backfill start.
- A failed run does not move the mark: the next run reads from the last success, so the gap is covered (REQ-075). The idempotent raw upsert absorbs the overlap.
- The orphan runs that `_CLOSE_ORPHANS` closes get the status `failed`, so they never count.
- Requirement text: `docs/requirements.md` (`### REQ-008`, `### REQ-075`, `### REQ-015`). Design: `docs/architecture.md` §5 (connectors and queue).
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- No migration; the mark comes from `app.sync_run`.
- Read under the tenant session (RLS), like the cursor read.
- `since` is always UTC and timezone-aware; reject a naive `datetime` in the connectors (fail fast).
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). No secret or real record in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows (split point: MOCO in one PR, Jira and TeamOS in a second).
- Stack per ADR-001; no new runtime dependency.

## Out of scope
- Registering the handlers in the worker `REGISTRY` and the connector factories (AIAD-270).
- The backfill window (`backfill(cursor)` does not change).
- The nightly reconciliation (AIAD-154).

## Done when
- [ ] Given a successful incremental run that started at T and a failed run after it, when the next run starts, then each connector receives `since = T - 10 min` (REQ-075).
- [ ] Given only a successful backfill that started at B, when the first incremental runs, then `since = B - 10 min` (REQ-008).
- [ ] Given no successful run, when the incremental runs, then `since` is `None` and each connector uses its current default window.
- [ ] Given `since`, when the MOCO incremental runs, then the call recorder shows `updated_after` equal to `since` (UTC, `%Y-%m-%dT%H:%M:%SZ`) on every request of the run, also after a resume from the cursor.
- [ ] Given `since` 3 h 5 min ago, when the Jira incremental runs, then the JQL holds `updated >= -185m` on every page.
- [ ] Given `since`, when the TeamOS incremental runs, then it stops at the first page edited before `since`.
- [ ] Tests: integration tests with a frozen clock and the call recorder; names contain REQ-008 or REQ-075 (`@pytest.mark.req("REQ-075")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_incremental.py tests/connectors`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-269 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
