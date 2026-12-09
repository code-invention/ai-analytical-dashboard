---
key: AIAD-386
type: task
title: Share the standard dashboards with a Management user at the first sign-in
status: done
parent: AIAD-359
labels:
  - backend
  - risk:high
  - sprint-3
estimate: S
rank: 2905
---
## Goal
A Management user who signs in for the first time after the standard dashboards exist sees them as shared.

Brief: [docs/tasks/AIAD-386.md](../../tasks/AIAD-386.md) · Requirements: REQ-094, REQ-052 · Risk: risk:high · Estimate: S · Sprint: 3 (rank 2905) · Branch: `feat/AIAD-386-share-prebuilt-at-sign-in` · Approx. lines: 180 · Tokens: ≈0.6M

## Areas likely touched
- `backend/src/aiad/dashboards/prebuilt/__init__.py`
- `backend/src/aiad/auth/`
- `backend/migrations/versions/` (new migration for the function)

## Acceptance checks
- Given existing prebuilt dashboards and a new Management user, when the user signs in, then both dashboards are shared with the user once (REQ-094).
- Given a user without the Management role, then no share is added (REQ-052).
- Given a direct call of the function in a session with the `admin` role only, then it shares nothing; EXECUTE is revoked from PUBLIC and granted to `aiad_app` only (REQ-052).
- End-to-end check: `cd backend && uv run pytest -q tests/auth tests/dashboards`

## Dependencies
- AIAD-377

## Log
- 2026-12-07 (planner): created
- 2026-12-09 (orchestrator): backlog -> ready (dependencies done)
- 2026-12-09 (backend-engineer): ready -> in_progress
- 2026-12-09 (backend-engineer): in_progress -> in_review (PR https://github.com/code-invention/ai-analytical-dashboard/pull/332)
- 2026-12-09 (backend-engineer): Planner follow-up (review finding 3): a Management user of a second tenant reached through switch_tenant gets no share at that switch, because the share runs only at sign-in for the signed-in tenant. Not changed in this PR.
- 2026-12-09 (orchestrator): in_review -> done
