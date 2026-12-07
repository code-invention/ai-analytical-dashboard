# AIAD-386: Share the standard dashboards with a Management user at the first sign-in

**Story:** AIAD-359 · **Requirement IDs:** REQ-094, REQ-052 · **Labels:** backend · **Estimate:** S · **Sprint:** 3 (rank 2905)
**Risk:** risk:high — Sign-in path and sharing (auth, roles). The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-377
**Branch:** `feat/AIAD-386-share-prebuilt-at-sign-in` off `development` · **Approx. changed lines:** 180
**Planned:** 2026-12-07 (planner), Data sources page epic AIAD-363. No build task starts before the Tech Lead approves the planning PR.

## Goal
A Management user who signs in for the first time after the standard dashboards exist sees them as shared.

## Context
- Today `_seed` (`backend/src/aiad/dashboards/prebuilt/__init__.py`) shares only with the Management users that exist at that time; the runbook calls automatic sharing for new users a follow-up.
- After the sign-in upserts `app.user_account` (find the upsert in `backend/src/aiad/auth/`), call a new SECURITY DEFINER function `app.share_prebuilt_dashboards()` when the user has the `management` role.
- The function does not trust its caller. It reads the tenant, the user and the roles from the session context (`app.tenant_id`, `app.user_id`, `app.roles`), as migrations 0027 and 0030 do (`_TENANT`, `_ROLE` and the `_REQUIRE_ADMIN` pattern in `backend/migrations/versions/0027_link_suggestion_admin.py`). When the tenant or the user is missing, or `management` is not in `app.roles`, it shares nothing and returns 0 (no error, so the sign-in does not fail). It shares only with the session user, never with another user.
- `aiad_owner` owns the function, with a fixed `search_path`. `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, then `GRANT EXECUTE` to `aiad_app` only.
- Requirement text and full acceptance criteria: `docs/requirements.md`, `### REQ-094`, `### REQ-052`, and the section "Data sources page" before `### REQ-087`.
- Tech Lead decisions 2026-12-07 (relayed by the main session): OQ-51 to OQ-57 are answered with option (a); see `docs/open-questions.md`.
- Repository layout: `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/`, `docs/api/openapi.yaml`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Idempotent: a second sign-in adds no second share.
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret in the code, the tests, this PR or a log.
- One PR into `development`, Conventional Commits, under 400 changed lines. If it grows past 400 lines, stop and tell the Orchestrator.
- Stack per ADR-001; no new runtime dependency without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not change a Tech Lead merge path (`CLAUDE.md`, `.claude/`, `project/decisions/`, `project/project.yaml`, `scripts/`, `docs/ai-usage-policy.md`, `docs/prd.md`, `.github/workflows/`).

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given existing prebuilt dashboards and a new Management user, when the user signs in, then both dashboards are shared with the user once (REQ-094).
- [ ] Given a user without the Management role, then no share is added (REQ-052).
- [ ] Given a direct call of `app.share_prebuilt_dashboards()` by `aiad_app` with a session that has the `admin` role only, then the function shares nothing and returns 0 (REQ-052).
- [ ] Given a role other than `aiad_app` (for example `aiad_worker`), when it calls the function, then PostgreSQL denies EXECUTE (REQ-052).
- [ ] Tests: every new test carries its requirement ID (for example `@pytest.mark.req("REQ-094")`, or `REQ-094` in the Vitest or Playwright title), so `node scripts/trace.mjs` links it. Coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/auth tests/dashboards`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-386 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
