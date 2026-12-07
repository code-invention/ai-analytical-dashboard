---
key: AIAD-365
type: story
title: REQ-088 Show one card per data source with status and counts
status: backlog
parent: AIAD-363
labels:
  - frontend
  - backend
  - risk:high
---
As an Admin, I want one card per source with its status, its last sync and its record counts, so that I see at once which sources work and what I must do next.

## Acceptance criteria
- Given the Data sources page, when an Admin opens it, then it shows one card each for MOCO, TeamOS, Jira and HubSpot.
- Given a source without saved access, when its card shows, then the status is "Not connected" and the card offers "Connect".
- Given a source with saved access whose last finished run did not fail, when its card shows, then the status is "Connected" and the card offers "Manage".
- Given a source whose last finished run (import, sync or reconciliation) failed, when its card shows, then the status is "Sync failed", the card shows the plain-language cause (REQ-090) and offers "Manage".
- Given a connected source, when its card shows, then it shows the date and time of the last successful sync (Europe/Berlin) or "Not synced yet", and the number of records that AIAD holds per entity type (for example "1,234 time entries · 56 people · 78 absences").
- Given a connected source whose first import is scheduled or running, when its card shows, then it says "First import scheduled for <time>" or "First import running".
- Given a source whose sync an Admin paused (REQ-095), when its card shows, then the status stays "Connected" and the card adds the text "Sync paused".
- Given any status, when the card shows it, then the status has a text label and an icon, not only a color (REQ-076).
- Given a tenant whose onboarding checklist is not complete (REQ-085), when an Admin opens the page, then "Connect" is not available on any card, and the page says in text which checklist items are open, with a link to the checklist.

## Notes
- Requirement: REQ-088 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-088], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
- 2026-12-07 (planner): re-keyed from AIAD-365
