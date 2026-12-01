# AIAD-277: Create Jira person identities so people.match can link Jira people

**Story:** AIAD-20 · **Requirement IDs:** REQ-018, REQ-004, REQ-077 · **Labels:** backend · **Estimate:** M · **Sprint:** not planned (backlog; low priority)
**Risk:** risk:high — Stores personal data (Jira account ID, company email, display name) and changes which person owns Jira records. The PR merges only after the Tech Lead approves it on the code host (on GitHub Free, ADR-014: the Tech Lead's merge is the approval).
**Priority note:** Jira is optional and not in use now (Tech Lead 2026-11-26). Plan this task only when a tenant turns the Jira connector on.
**Depends on:** AIAD-274 Part B (Jira `after_page` / `after_run` hooks and `core.issue` mapping in `connectors/jira/core_mapping.py`)
**Branch:** `feat/AIAD-277-jira-person-identities` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Why
Gap found in the AIAD-270 reviews and in the AIAD-274 brief (Part B). No task creates `core.person_identity` rows with `source = 'jira'`. The Jira allowlist (`connectors/jira/mapping.py`, `ALLOWLISTS`) keeps only the assignee's account ID, and no email. So `core.issue.assignee_id` stays `NULL`, and `people.match` (`model/people_matching.py`) cannot link Jira people to Entra ID and MOCO people by company email (REQ-018). AIAD-270 already queues `people.match` after a Jira run.

## Goal
The Jira sync stores the assignees of in-scope issues as a raw `user` entity, taken from the issue payload with no extra request. The Jira core mapping creates `core.person` and `core.person_identity` rows with `source = 'jira'` and sets `core.issue.assignee_id`. After the run, `people.match` links Jira identities by email.

## Context
- Files to change or add:
  - `backend/src/aiad/connectors/jira/mapping.py`: `USER_FIELDS` and `"user"` in `ALLOWLISTS`; `map_user(assignee)`. Update the module docstring: the `user` entity holds a display name and an email; no other entity does.
  - `backend/src/aiad/connectors/jira/connector.py`: user records in each issue page (Design 1); `reconcile()` returns `"user"` (Design 4).
  - `backend/src/aiad/connectors/jira/core_mapping.py` (added by AIAD-274 Part B): map `user` records before `issue` records of the same page; resolve `NULL` assignees in `after_run` (Design 2, 3).
  - Tests: `backend/tests/connectors/jira/test_mapping.py`, `test_connector.py`, `test_core_mapping.py`; one test that runs `match_people` after a Jira page.
- Existing interfaces to use (do not rebuild them):
  - The issue search already asks for `assignee` (`_fields()` in `connector.py`). In Jira Cloud the assignee object holds `accountId`, `accountType`, `displayName`, `active` and `emailAddress`. Jira returns `emailAddress` only when the user's profile visibility allows it; treat it as optional.
  - Pattern for person and identity upsert: `_upsert_user` in `backend/src/aiad/connectors/moco/mapping.py` (create `core.person` and `core.person_identity`, handle the concurrent insert, update the email on a known identity). Do not copy the team membership part.
  - `PersonIdentity(tenant_id, person_id, source, external_id, email, manual_override)` and `Person(name, email, active)` (`backend/src/aiad/model/core.py`); unique `(tenant_id, source, external_id)`.
  - `match_people(session)` (`model/people_matching.py`): groups identities by `lower(btrim(email))`, never moves a `manual_override` identity, and moves the records of the identity's source with `core.move_source_records` (it already moves `core.issue.assignee_id`).
  - `RawRecord(entity, source_id, fields)` and `SyncPage` (`sync/contract.py`); the raw writer filters fields through `ALLOWLISTS`.
- Requirement text: `docs/requirements.md` (`### REQ-018`, `### REQ-004`, `### REQ-077`). PII inventory: `docs/architecture.md` §9 (row "Person name, company email, team, active flag" already lists Jira as a source).
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Design
1. **Raw `user` records.** For each issue page, collect the distinct assignees with `accountType == "atlassian"` (skip app and customer accounts) and add one `RawRecord("user", account_id, {"email", "display_name", "active"})` per assignee to the same page, before the issues. No new request and no budget change. Issues of TAL never reach the page, so their assignees are not stored (REQ-004). Status change authors are not stored (`core` does not keep them).
2. **Core mapping (`after_page`).** For each `user` record, upsert the person and the `jira` identity like `_upsert_user`: `name` = display name, `email` = the email or `NULL`. On a known identity, update the email and the person's name and active flag. Then the issue mapper of AIAD-274 resolves `assignee_id` through the identity in the same page.
3. **Run end (`after_run`).** Set `core.issue.assignee_id` where it is `NULL` and the raw issue's `assignee_id` now has a `jira` identity (a resumed run or an earlier page). Use a limit per run, like `map_deferred_time_entries`.
4. **Reconcile.** `reconcile()` also returns `"user"`: the account IDs of the assignees of in-scope issues (add `assignee` to the fields it requests). AIAD-154 then removes users who no longer have an in-scope issue (REQ-077: store only what cross-tool links need).
5. An identity without an email stays unmatched and shows in the "unmatched" list of the people mapping; the Admin can link it by hand (REQ-018).

## Constraints
- No migration: `core.person`, `core.person_identity` and `raw.record` exist. If a column is missing, stop and tell the Orchestrator.
- Only the allowlisted fields reach `raw` and `core`. No email, name or account ID in logs (REQ-070, REQ-077): counts and error classes only.
- A `manual_override` identity never changes its person (REQ-018).
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078); tests use the fake Jira server or the call recorder.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new dependency.

## Out of scope
- The core mapping of issues, sprints and status changes (AIAD-274 Part B).
- A separate Jira user sync of the whole site, or a call to `/rest/api/3/user/email` (needs special app access).
- Deleting users at night (AIAD-154 uses the `reconcile()` output).
- The people-mapping screen and manual overrides (exist).

## Done when
- [ ] Given a synthetic issue page whose assignee has an email, when the page is written, then `raw.record` has a `user` record with only `email`, `display_name` and `active`, `core.person_identity` has a `jira` row with the account ID and the email, and the issue's `assignee_id` is that person (REQ-018).
- [ ] Given a MOCO identity with the same email in other case, when `match_people` runs after the Jira page, then both identities belong to one person and the issue follows it (REQ-018).
- [ ] Given an assignee without `emailAddress`, when the page is mapped, then the identity has no email and stays unmatched (REQ-018).
- [ ] Given an assignee with `accountType = "app"`, when the page is mapped, then no `user` record and no identity exist for it (REQ-077).
- [ ] Given a `jira` identity with `manual_override`, when a later page changes the email, then the identity keeps its person (REQ-018).
- [ ] Given an issue mapped before its assignee's identity existed, when the run ends, then its `assignee_id` is set.
- [ ] Given the same page twice, when it is mapped, then the row counts do not change.
- [ ] Tests: integration tests on the tenant session (RLS); marks carry the requirement IDs (`@pytest.mark.req("REQ-018")`), so `node scripts/trace.mjs` links them. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/connectors/jira tests/admin/test_people.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead approval on the code host (risk:high).
- [ ] Item AIAD-277 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
