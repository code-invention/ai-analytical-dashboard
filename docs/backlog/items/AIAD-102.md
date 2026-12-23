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
- MOCO: an Account API key (Settings > Extensions > API & Webhooks) with read-only access, not the n8n admin key (Tech Lead 2026-11-26). It reads all endpoints, so the connector reads only the in-scope areas and drops never-store fields.
- Jira: not needed now. Jira is an optional connector that Code Invention does not use yet (Tech Lead 2026-11-26). When it is turned on: a service account that can read the selected projects and not TAL.
- Notion: an integration shared only with the TeamOS projects database and the in-scope pages (OQ-21).
- Notion setup rules (connect the integration at a workspace-root page; the worker sends `Notion-Version: 2022-06-28`): see [TeamOS integration setup](../../runbook.md#teamos-notion-integration-setup).
- HubSpot: a private app token with read scopes only, when access exists (OQ-04).
- The Admin enters the credentials through the AIAD admin screen or API; nobody puts them in a ticket, chat or the repository (REQ-070).

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-26 (orchestrator): Tech Lead 2026-11-26: MOCO uses a read-only Account API key; Jira is optional and not used now. The Tech Lead enters the MOCO and Notion credentials on Dev. AIAD-132, AIAD-134 and AIAD-136 no longer wait for this item; the first real sync does.
- 2026-11-30 (planner): MOCO scope (Management 2026-11-30): the read-only MOCO API key is ready. The Tech Lead enters it only after AIAD-266 is merged, so the first real MOCO run reads only users, absences and time entries.
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
