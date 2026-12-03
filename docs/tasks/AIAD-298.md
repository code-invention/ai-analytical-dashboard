# AIAD-298: Emit metric, definition version and draft flag in the agent sources event

**Story:** AIAD-48 · **Requirement IDs:** REQ-036 · **Labels:** backend · **Estimate:** S · **Sprint:** 2
**Risk:** risk:medium — Changes the agent event contract that the chat UI reads. No auth, payments, personal data, data migration, infrastructure or production config.
**Depends on:** AIAD-163 (done), AIAD-171 (frontend Sources panel, PR #187)
**Branch:** `fix/AIAD-298-sources-metric-contract` off `development`
**ADRs:** ADR-006 (`project/decisions/adr-006-ai-agent-framework.md`)
**Origin:** Sprint-2 review of 2026-12-03 (AIAD-171, PR #187).

## Goal
The `sources` event of every answer that used `get_metric` lists each metric as `{"key": <metric key>, "version": <definition version or null>, "draft": <bool>}`. This is the contract in the module docstring of `backend/src/aiad/agent/stream.py`. Then the Sources panel (AIAD-171) shows the metric, its definition version and the draft label under every answer (REQ-036).

## Context
- The defect:
  - `backend/src/aiad/agent/stream.py:59` (`_Collector.finished`) adds `result["metric"]` to `sources.metrics` only if it is a dict.
  - `backend/src/aiad/agent/tools/get_metric.py:104` (`get_metric`) returns `"metric"` as a string (the metric key), with the separate keys `"definitionVersion"`, `"definitionStatus"` and `"draftDefinition"`.
  - Result: `sources.metrics` is always `[]` with the real tool. REQ-036 ("lists the metrics used (with definition version)") is not met end to end.
  - `backend/tests/agent/test_stream.py:18-27` uses a fake `get_metric` tool that returns `"metric"` as a dict. This hides the defect. The fake freshness entry also uses `lastSyncAt`, but the real tool returns `lastSuccessAt` (`get_metric.py`, `_freshness`).
  - `backend/tests/api/test_chat.py:17` imports this fake tool from `agent.test_stream`. Keep that import working, or update it in the same PR.
- Fix (choose one and keep the interface small):
  - Preferred: map the result in `_Collector.finished`. If `metric` is a string, append `{"key": metric, "version": result.get("definitionVersion"), "draft": result.get("draftDefinition") is True}`. Keep the dict branch for other tools.
  - Alternative: change `get_metric` to return the dict. If you do this, first check every reader of `"metric"` (the agent prompt, `backend/src/aiad/eval/`, `backend/tests/agent/tools/test_get_metric.py`).
- Check that the content of the real tool's `ToolMessage` parses as JSON in `_tool_result` (`stream.py:37`). `build_get_metric_tool` returns a dict, and LangChain serializes it. Prove this with a test. Do not assume it.
- Frontend reader, for reference only (do not change it): `frontend/src/features/chat/AnswerSources.tsx` on branch `feat/AIAD-171-answer-sources-panel` (PR #187). `parseMetric` reads `key`, `version` and `draft`, and accepts `definitionVersion` and `draftDefinition` as fallbacks. The freshness parser reads `source` and `lastSuccessAt`, or `dataset` and `uploadedAt`. This task does not deliver the dataset path.
- Files to change or add:
  - `backend/src/aiad/agent/stream.py`
  - `backend/tests/agent/test_stream.py` (a fake tool with the real output shape, and a new test)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-036`).
- Design: `docs/architecture.md` (§6 agent) and ADR-006.
- Repository layout (fixed in Sprint 1 scaffold tasks): `backend/` (uv project, package `backend/src/aiad/`, tests `backend/tests/`, Alembic `backend/migrations/`), `frontend/` (Vite React TS, unit tests `*.test.tsx`, E2E `frontend/e2e/*.spec.ts`), `deploy/` (Compose, VM scripts), `eval/cases/` (synthetic evaluation set).
- Read first: `CLAUDE.md`, `project/project.yaml`; standards: the `engineering-standards` skill.

## Constraints
- Synthetic data only in code, tests, fixtures and prompts (ADR-008, REQ-078). No real record, no secret, no `.env` value in the repository, logs or this PR.
- MOCO scope is reduced (Management 2026-11-30): only users, absences and time entries. Do not add other MOCO data to fixtures or examples.
- One PR into `development`, Conventional Commits, under 400 changed lines; split and tell the Orchestrator if it grows.
- Stack per ADR-001; no new runtime dependency outside the stack without a note in the PR; no GPL-3.0/AGPL-3.0/SSPL licences.
- Do not rename the `sources` keys (`metrics`, `freshness`, `queries`, `toolCalls`).

## Out of scope
- Sources for an answer that is reopened from chat history (AIAD-299).
- Dataset name and upload date in the freshness of `get_metric` (uploaded-dataset path; not delivered here). Note a gap as a comment on the item.
- Any frontend change.

## Done when
- [ ] Given an answer that used `get_metric`, when the stream ends, then `sources.metrics` holds `{"key", "version", "draft"}` for that metric (REQ-036). The test uses the exact output shape of the real `get_metric` (string `metric`, `definitionVersion`, `draftDefinition`, `freshness` with `lastSuccessAt`): a fake tool that returns `get_metric`-shaped JSON, or `build_get_metric_tool` with a test session.
- [ ] Given a metric with a draft definition, when it is in `sources`, then `draft` is `true`. For an approved definition, `draft` is `false`.
- [ ] Given a tool result without `metric`, when the stream ends, then `sources.metrics` does not change.
- [ ] Tests: pytest; names contain REQ-036. Coverage >= 80% on changed lines. Every new test carries its requirement ID (for example `@pytest.mark.req("REQ-036")`), so `node scripts/trace.mjs` links it.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/agent/test_stream.py tests/api/test_chat.py`
- [ ] Lint, type check and tests green (verification hook); CI green; reviewer APPROVE.
- [ ] Item AIAD-298 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
