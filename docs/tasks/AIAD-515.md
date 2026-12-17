# AIAD-515: Asana: never-store compliance test and overview counts test

**Story:** AIAD-488 · **Requirement IDs:** REQ-077, REQ-088, REQ-098 · **Labels:** backend, test · **Estimate:** S
**Risk:** risk:low — Tests only. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-496, AIAD-498 (done)
**Branch:** `fix/AIAD-514-asana-review-follow-ups` off `development` (one batch PR for AIAD-514 and AIAD-515, Tech Lead decision of 2026-12-17) · **Approx. changed lines:** 100
**Planned:** 2026-12-17 (main session), from the second review of PR 432. The Tech Lead started the task on 2026-12-17 ("build whatever is left").

## Goal
Close two test gaps of the Asana source: the never-store compliance test covers Asana, and the overview counts test checks real numbers.

## Context
- `backend/tests/compliance/test_never_store.py` runs a full backfill of each source against a fake that returns never-store values, then scans `raw`, `core`, `curated` and the logs.
- The overview counts come from `core.admin_source_counts()` (`backend/tests/admin/test_sync_overview.py`).
- Design: `docs/architecture.md` §5.3 (Asana source). Requirement text: `docs/requirements.md`, `### REQ-098`, `### REQ-077`, `### REQ-009`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret.
- Conventional Commits. Do not change a Tech Lead merge path.

## Out of scope
- Asana tasks or people in `core`, and a change of the mass-delete guard.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given the never-store test, then it covers the Asana raw payloads: no field outside the allow-list of the Asana connector is stored (REQ-077).
- [ ] Given a tenant with synthetic Asana projects and tasks, then the overview counts of Asana have the expected numbers, not only an empty object.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/compliance/test_never_store.py tests/admin/test_sync_overview.py` (needs the database; CI has it).
- [ ] Lint, type check and tests green; CI green (the database tests run in CI); reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-515 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
