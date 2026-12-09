# AIAD-226: Index Jira issue summaries and descriptions for selected projects, never TAL (Could)

**Story:** AIAD-35 · **Requirement IDs:** REQ-023, REQ-004 · **Labels:** backend · **Estimate:** S · **Sprint:** none (left sprint 3 on 2026-12-09, Tech Lead)
**Risk:** risk:high — Free text with personal data sent to the AI provider. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** AIAD-145, AIAD-134
**Branch:** `feat/AIAD-226-jira-text-index` off `development`
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
The index pipeline adds Jira issue summaries and descriptions of selected projects with client, project, source and date tags; TAL is never indexed; comments stay live-only (OQ-08).

## Context
- Files to change or add:
  - `backend/src/aiad/knowledge/index_job.py` (Jira source)
  - `backend/tests/knowledge/test_jira_index.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-023`, `### REQ-004`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.

## Out of scope
- Anything not named in the Goal; note it as a comment on the item instead.

## Done when
- [ ] Given selected projects, when the index runs, then their issue text is searchable with tags (REQ-023).
- [ ] Given TAL, when the index runs, then nothing from it is indexed.
- [ ] Tests: Integration tests; names contain REQ-023. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-023")`, or `REQ-023` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/knowledge/test_jira_index.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-226 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
