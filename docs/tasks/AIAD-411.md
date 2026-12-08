# AIAD-411: Trim the pasted secret before the connect API tests and stores it

**Story:** AIAD-366 · **Requirement IDs:** REQ-089, REQ-090, REQ-070 · **Labels:** backend · **Estimate:** S · **Sprint:** not planned (rank 2909; Tech Lead decision open, see `docs/plan.md`, "Review follow-ups of 2026-12-08")
**Risk:** risk:high — It changes the value that the credential store writes (ADR-009). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-411-connect-trim-secret` off `development` · **Approx. changed lines:** 50 (tests included) · **Tokens:** ≈0.6M
**Planned:** 2026-12-08 (planner), from the PR #286 review (AIAD-370, head ca37b6b, finding 1). Bug details: `docs/backlog/items/AIAD-411.md`.

## Goal
`POST /api/admin/connectors/{source}/connect` removes the spaces and line breaks at the start and the end of the secret before the access test. It stores the trimmed secret after a pass.

## Context
- Why: `_form_errors` in `backend/src/aiad/admin/connectors.py` (about line 299) checks `body.secret.get_secret_value().strip()`, but `connect_connector` (about line 324) builds `credentials = {"secret": body.secret.get_secret_value()}` with the raw value. A pasted key with a trailing space fails as `access_rejected`. A trailing line break makes httpx refuse the header, and the result is `unreachable` ("Check that MOCO is online"), which is false (REQ-090).
- The connect dialog AIAD-373 (rank 322) is the first screen that calls this endpoint. Nobody sees the bug on Dev before AIAD-373 merges.
- Change: read the secret once as `body.secret.get_secret_value().strip()`, and use that value for the form check, the test and `save_credentials` (`backend/src/aiad/sync/credentials.py`). `account` is already trimmed.
- Tests: `backend/tests/admin/test_connector_connect.py`. It imports `_Factory` and `_stored` from `backend/tests/admin/test_credentials.py`. If `_Factory` does not keep the credentials that it gets, extend it, so that the test can assert the trimmed value.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; ADR-009 (`project/decisions/`). Requirement text: `docs/requirements.md`, `### REQ-089`, `### REQ-090`, `### REQ-070`.

## Constraints
- The secret stays in a `SecretStr` up to the in-memory credentials, and never goes to a log, a response or an audit row (REQ-070).
- No new dependency. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- The deprecated `PUT /api/admin/connectors/{source}/credentials`.
- The other PR #286 findings: AIAD-412.
- Any frontend change (AIAD-373 may also trim in the browser; the server must trim anyway).

## Done when
- [ ] Given a secret with a trailing space, and given a secret with a trailing line break, when an Admin connects, then the factory gets the trimmed secret, the test passes, and the stored credential holds the trimmed secret (REQ-089).
- [ ] Given a secret that is only spaces, then the answer is still the 422 form error for `secret` (REQ-089).
- [ ] The REQ-070 test still passes: the secret is in no response, log line or audit row.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_connector_connect.py`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-411 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
