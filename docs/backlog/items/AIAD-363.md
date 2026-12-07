---
key: AIAD-363
type: epic
title: "Data sources: connector setup by the Admin in the app"
status: backlog
labels:
  - backend
  - frontend
---
## Goal
A non-technical Admin sets up the sources of the tenant in the app, on a "Data sources" page: one card per source, a guided connect dialog (access, test, what to sync, first import), the import result, "Review clients", automatic standard dashboards and "Manage". No step needs the browser console or IT Operations (Tech Lead decision, 2026-12-07). Access methods in stages: API keys first, Notion OAuth next, Jira and HubSpot OAuth later.

PRD reference: features 4.1 and 4.11, Appendix A.2. Priority: Must.

## Stories
Child items are listed on the board. Requirements: REQ-087 to REQ-097 in docs/requirements.md (stories AIAD-355 to AIAD-362 and AIAD-364 to AIAD-366). Changed with this epic: REQ-002, REQ-030 and REQ-085; notes on REQ-005, REQ-007, REQ-010, REQ-017, REQ-029 and REQ-058. Open questions: OQ-51 to OQ-57.

## Dependencies
- An amendment of ADR-009 (OAuth token storage and refresh) by the solution-architect, before REQ-096 and REQ-097.
- AIAD-349 (TeamOS config validation) before REQ-091.
- AIAD-291 (registry API, done) for REQ-093.

## Log
- 2026-12-07 (product-analyst): created
- 2026-12-07 (planner): re-keyed from AIAD-363
