---
key: AIAD-212
type: task
title: Build the onboarding checklist screen
status: backlog
parent: AIAD-97
labels:
  - frontend
  - risk:medium
  - sprint-3
estimate: S
rank: 3220
---
## Goal
Admins see and complete the checklist per tenant; incomplete items show in text and block the connector screen with an explanation.

Brief: [docs/tasks/AIAD-212.md](../../tasks/AIAD-212.md) · Requirements: REQ-085 · Sprint: 3 · Branch: `feat/AIAD-212-onboarding-checklist-screen`

## Areas likely touched
- `frontend/src/routes/admin/onboarding.tsx`, test file

## Acceptance checks
- Given an incomplete checklist, when the connector screen opens, then it explains the block (REQ-085).

## Dependencies
- AIAD-211

## Log
- 2026-11-10 (planner): created
