# AIAD-165: Add search_knowledge and resolve_entity tools with data blocks

**Story:** AIAD-50 · **Requirement IDs:** REQ-038, REQ-022, REQ-069 · **Labels:** backend · **Estimate:** M · **Sprint:** 2
**Risk:** risk:medium — Touches shared behaviour or security-relevant code, but none of the high-risk areas.
**Depends on:** AIAD-161, AIAD-158, AIAD-157
**Branch:** `feat/AIAD-165-tools-search-resolve` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)
**Tech Lead decision (2026-12-02, option (a)):** `aiad_app` cannot read names in `core.client` and `core.project`, and no curated view exposes them. This task adds migration `0031` (`down_revision` `0030`, after AIAD-291 / PR #180 merges): a view such as `curated.v_entity_name(tenant_id, kind, id, name, client_id)` over `core.client` and `core.project`, with the same management-role RLS as the other curated views and `GRANT SELECT` to `aiad_app` and `aiad_ai`. `resolve_entity` uses trigram matching only; this replaces "trigram + embedding" in the Goal, because AIAD stores no name embeddings. Start the work only after PR #180 merges, so that only one migration head is in flight.

## Goal
`search_knowledge` wraps the hybrid search; `resolve_entity(name)` maps a name to an AIAD client or project by trigram + embedding and returns candidates when ambiguous so the agent asks back; tool results enter the model only as `<data source=… id=…>` blocks.

## Context
- Files to change or add:
  - `backend/src/aiad/agent/tools/search_knowledge.py`, `agent/tools/resolve_entity.py`, `agent/data_blocks.py`
  - `backend/tests/agent/tools/test_knowledge_tools.py`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-038`, `### REQ-022`, `### REQ-069`).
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
- [ ] Given "Acme", when resolved, then the matching client returns (REQ-038).
- [ ] Given a name with two matches, when resolved, then both candidates return and the answer asks which one.
- [ ] Given a search result, when it reaches the model, then it is inside a data block with provenance.
- [ ] Tests: Unit and integration tests; names contain REQ-038. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-038")`, or `REQ-038` in the Vitest/Playwright title), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/tools/test_knowledge_tools.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-165 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
