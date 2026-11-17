---
key: AIAD-102
type: task
title: "External: read-only service accounts for MOCO, Jira and Notion (Code
  Invention); HubSpot when access exists"
status: ready
parent: AIAD-14
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 40
---
## Goal
IT Operations creates dedicated read-only AIAD users or tokens per source for Code Invention, so that the first real sync in Sprint 1 can run.

Brief: [docs/tasks/AIAD-102.md](../../tasks/AIAD-102.md) · Requirements: REQ-002, REQ-003, REQ-004, REQ-005, REQ-006 · Sprint: 0 (before Sprint 1) · Owner: IT Operations (external)

## Areas likely touched
- Source admin consoles (MOCO, Jira Cloud, Notion integration, HubSpot private app)

## Acceptance checks
- MOCO: a new dedicated AIAD user with read access to in-scope data only (not the n8n admin key).
- Jira: a service account that can read the selected projects and not TAL.
- Notion: an integration shared only with the TeamOS projects database and the in-scope pages (OQ-21).
- HubSpot: a private app token with read scopes only, when access exists (OQ-04).
- The Admin enters the credentials through the AIAD admin screen or API; nobody puts them in a ticket, chat or the repository (REQ-070).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-17 (claude-code): backlog -> ready (dependencies done)
