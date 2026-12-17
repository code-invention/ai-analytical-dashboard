# AIAD-514: Asana: remove the ID and the section name of a deselected project from the tasks that stay

**Story:** AIAD-488 · **Requirement IDs:** REQ-098, REQ-077, REQ-009 · **Labels:** backend · **Estimate:** S
**Risk:** risk:high — The reconcile changes stored records of a tenant. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-497 (done)
**Branch:** `fix/AIAD-514-asana-review-follow-ups` off `development` (one batch PR for AIAD-514 and AIAD-515, Tech Lead decision of 2026-12-17) · **Approx. changed lines:** 150
**Planned:** 2026-12-17 (main session), from the second review of PR 432. The Tech Lead started the task on 2026-12-17 ("build whatever is left").

## Goal
When an Admin deselects an Asana project, a task that is also in another selected project stays. Its stored record must not keep the ID and the section name of the deselected project.

## Context
- The purge of a deselected project is in `backend/src/aiad/sync/reconcile.py`. A task record lists its selected projects in `project_gids` and the section names in `section_names`, in the same order (`connectors/asana/mapping.py`).
- The hash of the record must follow the payload, so the next sync of the same task writes nothing (`sync/raw_writer.py`).
- Design: `docs/architecture.md` §5.3 (Asana source). Requirement text: `docs/requirements.md`, `### REQ-098`, `### REQ-077`, `### REQ-009`.
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests and fixtures (ADR-008, REQ-078). The repository is public: no real tenant name, host name, ID, person name or secret.
- Conventional Commits. Do not change a Tech Lead merge path.

## Out of scope
- Asana tasks or people in `core`, and a change of the mass-delete guard.
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given a task in two selected projects, when the Admin deselects one of them and the reconcile runs, then the stored payload of the task holds no ID and no section name of the deselected project (REQ-098).
- [ ] Given a task that is only in the deselected project, then it goes as before (REQ-009).
- [ ] Given a run that the mass-delete guard stops, then no task record changes.
- [ ] Given a task that a sync wrote while the listing ran, then its record does not change.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/sync/test_reconcile.py tests/connectors/asana` (the database tests need `AIAD_TEST_DATABASE_URL`; CI has it).
- [ ] Lint, type check and tests green; CI green (the database tests run in CI); reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-514 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
