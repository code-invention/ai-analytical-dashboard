---
key: AIAD-208
type: task
title: Add daily retention jobs for the audit log and chat sessions (12 months)
status: done
parent: AIAD-94
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 3180
pr: "404"
---
## Goal
`app.purge_audit()` (SECURITY DEFINER, owner `aiad_owner`, EXECUTE for `aiad_worker` only) deletes audit entries older than `AUDIT_RETENTION_DAYS` (365); a daily job also deletes chat sessions and their checkpoints older than `CHAT_RETENTION_DAYS`.

Brief: [docs/tasks/AIAD-208.md](../../tasks/AIAD-208.md) · Requirements: REQ-082, REQ-040, REQ-055 · Sprint: 3 · Branch: `feat/AIAD-208-audit-chat-retention`

## Areas likely touched
- `backend/migrations/versions/<NNNN>_purge_audit.py` (new; `<NNNN>` is the next free revision; `/sprint` gives the number in the delegation message)
- `backend/src/aiad/audit/retention.py`
- `backend/tests/audit/test_retention.py`

## Acceptance checks
- Given back-dated rows of 366 and 364 days, when the job runs, then only the 366-day rows are gone (REQ-082).
- Given `aiad_app`, when it calls `app.purge_audit()`, then permission is denied.

## Dependencies
- AIAD-160
- AIAD-162

## Log
- 2026-11-10 (planner): created
- 2026-12-09 (planner): fixed migration number replaced with the next free revision; approval wording updated to the code-host merge checklist (ADR-014 as amended) (sprint-3 planning)
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): Decisions (Orchestrator under the standing instruction of the Tech Lead, 2026-12-09): migration 0054 adds app.purge_audit(days) and app.purge_chat_sessions(days), both SECURITY DEFINER, EXECUTE for aiad_worker only; limits AUDIT_RETENTION_DAYS and CHAT_RETENTION_DAYS (365, validated >= 1); chat age is the last activity (updated_at); the daily job also calls app.purge_oauth_state() (AIAD-384 left the call open). Stacked on AIAD-197, AIAD-384 and AIAD-198.
- 2026-12-10 (orchestrator): in_progress -> in_review
- 2026-12-10 (orchestrator): Orchestrator: PR #404 opened by the main session (Tech Lead signal 2026-12-10: new batch after the open PRs merged). The branch merged the final AIAD-198 head (82c23af7) before development, as the migration-chain rule says; docs/architecture.md aiad_worker row keeps the purge functions of this task. Migration 0054, down_revision 0053.
- 2026-12-10 (backend-engineer): Fix round 1 (PR #404): this PR also wires the daily app.purge_oauth_state() call (AIAD-384 left it open). That is outside the brief; recorded here as the brief asks. docs/architecture.md no longer lists it under Not built yet.
- 2026-12-10 (backend-engineer): Decisions: misfire_grace_time=3600 (not None): a run up to 1 hour late still deletes the same day; a later run is skipped, the next day catches up. A failed retention step returns None (was 0) and logs retention_failed with step and error_type only. Chat purge locks candidates FOR UPDATE SKIP LOCKED, one cutoff, age re-checked in the DELETE. PR size (~450 lines, about 300 tests) accepted by the Orchestrator.
- 2026-12-10 (orchestrator): Bot review APPROVE on 6dcd4dca (PR #404, review 2). Orchestrator decisions under the standing instruction of the Tech Lead (2026-12-09, docs/plan.md), not taken by the Tech Lead in person: (1) all six findings of review 1 fixed before the merge although review 1 was APPROVE, because the job deletes data; (2) misfire_grace_time 3600 s; (3) a failed purge step returns None and logs retention_failed with step and error_type only; (4) the PR also wires the daily app.purge_oauth_state() call; (5) about 450+ lines (about 300 tests) accepted. Tech Lead check line: migration 0054 adds two SECURITY DEFINER functions that delete across all tenants; only aiad_worker can call them; a deletion cannot be undone.
- 2026-12-10 (orchestrator): in_review -> done
