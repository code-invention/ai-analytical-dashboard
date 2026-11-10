---
key: AIAD-42
type: story
title: REQ-030 View the Client 360 page
status: backlog
parent: AIAD-5
labels:
  - frontend
  - backend
  - risk:high
---
As a Management user, I want one page that links a client's MOCO, Jira, TeamOS and HubSpot data, so that I see the whole client relationship in one place.

## Acceptance criteria
- Given a client with confirmed links, when I open Client 360, then it shows revenue and forecast, margin, budget burn per project, hours per person, open deals, Jira delivery health, a TeamOS client page summary and links to the source records.
- Given a client without a linked record in a source, when I open Client 360, then the section for that source says "no linked record".

## Notes
- Requirement: REQ-030 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5, App. B Q3.

## Definition of done
Tests tagged [REQ-030], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
