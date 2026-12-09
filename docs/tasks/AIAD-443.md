# AIAD-443: Share the standard dashboards at a tenant switch too, and delete only own rows in the share test teardown

**Story:** AIAD-359 · **Requirement IDs:** REQ-094, REQ-052, REQ-051 · **Labels:** backend · **Estimate:** S · **Sprint:** 3 (rank 2908.7)
**Risk:** risk:high — the tenant switch is part of the session (auth), and the share depends on the role. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none (AIAD-386 is done)
**Branch:** `fix/AIAD-443-share-at-tenant-switch` off `development` · **Approx. changed lines:** 150 (tests included) · **Tokens:** ≈0.6M
**Planned:** 2026-12-09 (planner, sprint-3 follow-ups). Bug details: `docs/backlog/items/AIAD-443.md`. Source: PR #332 review (APPROVE on 4bbb43dd), findings 1 and 2.

## Goal
A Management user who switches to another of the own tenants gets the standard dashboards of that tenant as shared, once. The share test cleans up only the rows that it made.

## Context
- Files to change:
  - `backend/src/aiad/auth/session.py`: move the share block of `create_login_session` (lines 159-176: savepoint, `set_config` of `app.tenant_id`, `app.user_id`, `app.roles`, then `SELECT app.share_prebuilt_dashboards()`, and the `prebuilt_share_failed` log with the error class only) into one helper, for example `async def share_prebuilt(conn, tenant_id, user_id, roles) -> None`.
  - `backend/src/aiad/auth/roles.py`: `switch_tenant` (lines 76-91) calls the helper in the same transaction, after `app.switch_tenant(...)` returns a row, with `row.out_tenant_id`, `row.out_user_id` and `row.out_roles`. `roles.py` imports from `session.py` inside the function today (`session` imports `tenancy`); keep that pattern or put the helper in a module that both can import without a cycle.
  - `backend/tests/auth/test_share_prebuilt.py`: new tests and the teardown fix.
- The SQL function `app.share_prebuilt_dashboards()` (migration `0047_share_prebuilt_dashboards.py`) stays as it is. It reads the tenant, the user and the roles from the session settings and checks the stored `management` role again, so a forged `app.roles` shares nothing. No migration.
- Tests (`@pytest.mark.req("REQ-094")`, and `REQ-052` for the role cases, `REQ-051` for the switch):
  - a user with `management` in tenant A and B signs in to A, switches to B, and then has the two standard dashboards of B shared; a second switch adds no row;
  - a user without `management` in B gets no share in B;
  - a share that fails (for example the function raises) does not fail the switch: the new session exists, and the log has only the error class;
  - no share row of tenant A changes at the switch (tenant isolation).
- Teardown fix (line 92): delete only the users that the fixture inserted. Keep their `entra_object_id` values (or IDs) in the fixture and delete those, not `LIKE 'system:%'`.
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill; the AIAD-386 brief (`docs/tasks/AIAD-386.md`). Requirement text: `docs/requirements.md`, `### REQ-094`, `### REQ-052`, `### REQ-051`. Run a local PostgreSQL 16 and set `AIAD_TEST_DATABASE_URL` for the database tests (see `backend/README.md`).

## Constraints
- The switch never fails because of the share (savepoint, as at the sign-in).
- No new SQL function, grant or migration.
- Synthetic data only (ADR-008, REQ-078). The repository is public: no real tenant, client or person name, no ID and no secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines.
- Do not change a Tech Lead merge path (the list in the `code-host` skill).

## Out of scope
- Tenants that imported before the standard dashboards existed (AIAD-433).
- A share in every tenant at the sign-in. The switch covers it: a user sees one tenant at a time.

## Done when
- [ ] Given a Management user of tenant B, when the user switches from tenant A to tenant B, then the standard dashboards of B are shared with the user once (REQ-094, REQ-051).
- [ ] Given a user without `management` in B, when the user switches to B, then no share is added (REQ-052).
- [ ] Given a failed share, when the user switches, then the switch succeeds and the log has only the error class (REQ-094).
- [ ] The fixture teardown deletes only its own rows; the auth and dashboards test modules pass in any order (`uv run pytest -q tests/auth tests/dashboards tests/admin/test_prebuilt_dashboards.py`, and again with the module order reversed).
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth/test_share_prebuilt.py tests/auth/test_roles.py`
- [ ] Lint, type check and tests green (verification hook); coverage >= 80% on changed lines; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-443 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
