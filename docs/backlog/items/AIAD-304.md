---
key: AIAD-304
type: task
title: Release one source credential to the agent and wire the live lookups
status: done
parent: AIAD-47
labels:
  - backend
  - risk:high
  - sprint-2
estimate: M
rank: 1306
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/198
---
## Goal
Management chat turns can call the live-lookup tools (Jira, TeamOS, MOCO, HubSpot). The API reads only the one source credential that a turn needs through the SECURITY DEFINER function `app.agent_source_credential` (migration `0033_agent_credential_function.py`, `down_revision = "0032"`), without the worker database password. `make_agent_open_connector`, a small source adapter, and the wiring at the AIAD-301 marker complete it.

Brief: [docs/tasks/AIAD-304.md](../../tasks/AIAD-304.md) · Requirements: REQ-039, REQ-040, REQ-070 · Sprint: 2 · Branch: `feat/AIAD-301-agent-source-credential` (name kept from before the split)

## Areas likely touched
- `backend/migrations/versions/0033_agent_credential_function.py` (Tech Lead check), `backend/src/aiad/sync/factories.py`, `backend/src/aiad/agent/compose.py`
- `backend/tests/db/test_agent_credential.py`, `backend/tests/api/test_chat_live_lookup.py`, `backend/tests/api/test_chat_wiring.py`

## Acceptance checks
- Given a Management session of tenant A, when `app.agent_source_credential('jira')` runs, then it returns tenant A's `jira` ciphertext; a source stored only in tenant B gives NULL, an unknown source gives 22023, no `management` role or no tenant gives 42501 (REQ-039, REQ-070).
- The function is SECURITY DEFINER with `search_path=pg_catalog, pg_temp`, owned by `aiad_owner`, with EXECUTE for `aiad_app` only (none for PUBLIC, `aiad_worker` or `aiad_ai`) (REQ-070).
- Given the fake model asks for a live lookup, when the turn ends, then the answer used the result and the checkpoint has none; a failed lookup gives "The source is not available." and the turn ends with `done` (REQ-039, REQ-040).
- Merge order: AIAD-301, then AIAD-304, then #194 (renumbers to 0034). If AIAD-304 is ready first, it may merge before AIAD-301 without the wiring step, which then moves to the AIAD-301 PR.

## Dependencies
- AIAD-301

## Log
- 2026-12-03 (planner): created
- 2026-12-03 (planner): Tech Lead decision 2026-12-03: part B of AIAD-301 split into this task. Work already started on branch feat/AIAD-301-agent-source-credential; keep that branch name.
- 2026-12-03 (planner): backlog -> in_progress
- 2026-12-03 (planner): in_progress -> in_review
- 2026-12-03 (planner): PR #198 is open on the off-key branch feat/AIAD-301-agent-source-credential. The branch name is intentional (Tech Lead 2026-12-03): the work started under AIAD-301 before the split. Status moved to in_review so promote does not start a second AIAD-304 branch.
- 2026-12-03 (backend-engineer): live lookups wired into agent/compose.py in PR #198, with the success and failure chat tests
- 2026-12-03 (orchestrator): in_review -> done
- 2026-12-03 (orchestrator): PR #198 APPROVE on 956a8fb, CI green. Tech Lead check accepted under the Tech Lead's standing rule (2026-12-03, AIAD-306).
- 2026-12-03 (orchestrator): The done-when clause '`Tech Lead: approve` on the `Tech Lead check:` line' (docs/tasks/AIAD-304.md:90) no longer applies after AIAD-306 (PR #199): a Tech Lead check is information and does not hold the merge. PR #198 is merged.
