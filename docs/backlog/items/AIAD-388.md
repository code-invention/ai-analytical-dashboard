---
key: AIAD-388
type: task
title: "Build the people mapping screen: unmatched people and the manual override"
status: backlog
parent: AIAD-30
labels:
  - frontend
  - risk:low
  - sprint-3
estimate: M
rank: 2907
---
## Goal
An Admin sees the unmatched people and sets their identities by hand.

Brief: [docs/tasks/AIAD-388.md](../../tasks/AIAD-388.md) · Requirements: REQ-018, REQ-076 · Risk: risk:low · Estimate: M · Sprint: 3 (rank 2907) · Branch: `feat/AIAD-388-people-mapping-screen` · Approx. lines: 330 · Tokens: ≈1.2M

## Areas likely touched
- `backend/src/aiad/admin/people.py`

## Acceptance checks
- Given an unmatched person, when the Admin sets identities, then the person leaves the unmatched list (REQ-018).
- End-to-end check: `cd frontend && npm test -- src/features/mapping`

## Dependencies
- AIAD-191

## Log
- 2026-12-07 (planner): created
