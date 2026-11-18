# AIAD-247: Store the request ID on audit entries

**Story:** AIAD-82 · **Requirement IDs:** REQ-070, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:high — Writes to `app.audit_event`, the audit trail of personal data access. Only the Tech Lead merges the PR (ADR-014).
**Depends on:** AIAD-121, AIAD-160, AIAD-244
**Branch:** `feat/AIAD-247-request-id-audit` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`)

## Goal
Every audit entry stores the request ID of the request that caused it. An entry that a worker job writes stores the request ID of the request that created the job. Split from AIAD-244 (PR #53 review). Follow-up of AIAD-121 (REQ-070, REQ-077).

## Context
- Prerequisites, not in this repository yet when this brief was written (2026-11-18):
  - AIAD-160 builds `app.audit_event` (it has a request ID column) and the writer `backend/src/aiad/audit/writer.py`.
  - AIAD-244 makes the worker bind the stored request ID of a job with `bind_request_id` while the job runs.
- Files to change or add:
  - `backend/src/aiad/audit/writer.py`: fill the request ID column from `get_request_id()`. If AIAD-160 already does it, change no code and add only the tests.
  - Tests: `backend/tests/audit/test_audit_request_id.py`.
- Interfaces to use (`backend/src/aiad/logging.py`, use only, do not change):
  - `get_request_id() -> str | None`: the request ID bound for the current request or job.
  - The filter keeps `request_id` only if it matches `[A-Za-z0-9._-]{1,64}`.
- Requirement text: `docs/requirements.md` (`### REQ-070`, `### REQ-077`). Design: `docs/architecture.md` §10 ("`X-Request-ID` from `web`, passed to jobs and audit entries"; this task covers the audit entries).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Store only a value that matches `[A-Za-z0-9._-]{1,64}`. If `get_request_id()` returns `None` or another value, store `NULL`.
- Do not change the append-only rules of `app.audit_event` (INSERT and SELECT only for `aiad_app`).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Stack per ADR-001; no new runtime dependency; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- The request ID in the worker log lines and on `app.job` (AIAD-244).
- Changes to the redaction filter (AIAD-245) and to `frontend/nginx.conf` (AIAD-243).

## Done when
- [ ] Given an API request with request ID `0123456789abcdef0123456789abcdef` that writes an audit entry, then the row stores that request ID.
- [ ] Given a job that an API request created, when the worker runs it and the job writes an audit entry, then the row stores the request ID of that API request.
- [ ] Given no bound request ID, then the row stores `NULL`.
- [ ] The tests fail when the writer does not fill the request ID column. If AIAD-160 already fills it, show this in the PR description: remove the fill line in a scratch change, run the tests, and paste the failure. Do not commit the scratch change.
- [ ] Tests: Integration tests against `AIAD_TEST_DATABASE_URL`; every new test carries `@pytest.mark.req("REQ-070")` or `@pytest.mark.req("REQ-077")`, so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/audit/test_audit_request_id.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; Tech Lead merge on the code host (risk:high, ADR-014).
- [ ] Item AIAD-247 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
