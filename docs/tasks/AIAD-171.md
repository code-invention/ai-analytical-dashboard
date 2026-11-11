# AIAD-171: Show metric, definition version, freshness and queries under every answer

**Story:** AIAD-48 · **Requirement IDs:** REQ-036, REQ-049 · **Labels:** frontend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:low — No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-170
**Branch:** `feat/AIAD-171-answer-sources-panel` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)

## Goal
Each answer has an expandable "Sources" section from the `sources` event: metrics with definition version and draft label, last sync time per source (or dataset name and upload date), and the queries and tool calls.

## Context
- Files to change or add:
  - `frontend/src/features/chat/AnswerSources.tsx`, `AnswerSources.test.tsx`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-036`, `### REQ-049`).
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
- [ ] Given an answer from data, when shown, then the sources list metrics with version, freshness and queries (REQ-036).
- [ ] Given a draft metric, when listed, then it says "draft definition".
- [ ] Tests: Vitest; names contain REQ-036. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-036")`, or `REQ-036` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd frontend && npm test -- AnswerSources`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-171 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
