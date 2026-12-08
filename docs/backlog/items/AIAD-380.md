---
key: AIAD-380
type: task
title: "External: register the Notion public integration with one redirect URI
  per environment (Tech Lead and IT Operations)"
status: ready
parent: AIAD-361
labels:
  - devops
  - external
  - risk:high
  - sprint-2
estimate: S
rank: 328
---
## Goal
One Notion public integration of Code Invention exists with the redirect URIs of Dev, Staging and Production, and its client ID and client secret are in the environment file of each environment.

Brief: [docs/tasks/AIAD-380.md](../../tasks/AIAD-380.md) · Requirements: REQ-096 · Risk: risk:high · Estimate: S · Sprint: 2 (rank 328) · Approx. lines: 0 · Tokens: ≈0M

## Areas likely touched
- See the brief.

## Acceptance checks
- The Tech Lead comments on this item: "registered; secrets set on Dev, Staging, Production" (names only). Then the item moves to `done`.

## Dependencies
- AIAD-379

## Log
- 2026-12-07 (planner): created
- 2026-12-08 (orchestrator): backlog -> ready (dependencies done)
