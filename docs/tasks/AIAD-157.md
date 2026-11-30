# AIAD-157: Suggest client and project links across sources and add confirm and reject APIs

**Story:** AIAD-29 · **Requirement IDs:** REQ-017 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-133, AIAD-134, AIAD-136, AIAD-144, AIAD-266
**Scope note (MOCO scope, Management 2026-11-30):** Narrowed. AIAD syncs no MOCO clients and no full MOCO projects (REQ-017 partial deferral). The MOCO side of the suggestions is the MOCO project rows that AIAD-266 creates from time entries (ID and name only, OQ-46 decided, Tech Lead 2026-11-30: the mapping may use the project ID and name from time entries). There are no MOCO client records to suggest.
**Branch:** `feat/AIAD-157-client-project-link-suggestions` off `development`
**ADRs:** ADR-003 (`project/decisions/adr-003-data-store-and-multi-tenancy.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
A worker job proposes links between MOCO, Jira, TeamOS and HubSpot clients and projects (trigram + embedding, small model for the reason text) into `core.link_suggestion` with confidence and reason; `GET /api/admin/link-suggestions`, `POST …/{id}/confirm|reject`; confirmed links go to `core.source_ref` (many-to-many); rejected pairs are never suggested again; queries use confirmed links only.

## Context
- Files to change or add:
  - `backend/src/aiad/model/link_suggestions.py`, `backend/src/aiad/admin/links.py`
  - `backend/tests/admin/test_links.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-017`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Names go to the model only inside data blocks (REQ-069).
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given unlinked records, when the job runs, then suggestions with reason and confidence exist (REQ-017).
- [ ] Given a rejected suggestion, when the job runs again, then the pair is not suggested.
- [ ] Given an unconfirmed suggestion, when a query uses the client, then only confirmed links count.
- [ ] Tests: Integration tests with a fake model; names contain REQ-017. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-017")`, or `REQ-017` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/admin/test_links.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-157 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
