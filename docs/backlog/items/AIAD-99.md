---
key: AIAD-99
type: task
title: "External: create the GitHub bot account for agent PRs (OQ-31)"
status: backlog
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 10
---
## Goal
A dedicated GitHub bot account opens the agent PRs, so that the Tech Lead (`orges-ci`) can approve `risk:high` PRs. Due before Gate 3 / Sprint 1.

Brief: [docs/tasks/AIAD-99.md](../../tasks/AIAD-99.md) · Requirements: REQ-064 · Sprint: 0 (before Sprint 1) · Owner: Tech Lead (external)

## Areas likely touched
- GitHub organisation `code-invention` settings (no repository file)

## Acceptance checks
- The bot account exists, has write access to `code-invention/ai-analytical-dashboard` only, and has a token without the `workflows` scope (ADR-010).
- Agents open PRs as the bot; the Tech Lead can approve them.
- Repository write access is limited to the Tech Lead and the bot (Gate 2 decision 1).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
