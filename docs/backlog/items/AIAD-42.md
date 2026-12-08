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
- Given a client with confirmed links, when I open Client 360, then it shows revenue and forecast, margin, budget burn per project, hours per person, open deals, Jira delivery health, the TeamOS projects of the client and links to the source records.
- Given a client that the Client property of two or more TeamOS project rows names, when I open Client 360, then the Projects section below the hours chart shows one card per project with its name, status, last-edited date and a link to the project page in TeamOS, and the TeamOS card shows the project count and the count per status.
- Given a client linked to TeamOS that no project row names, when I open Client 360, then the TeamOS card says that no TeamOS project names this client yet, and the page shows no Projects section.
- Given a TeamOS project with a start date and link properties, when I open Client 360, then the project card shows the start date and one link for each http or https URL (PRD, Figma, GitHub backend, GitHub frontend, board, shared folder, Teams channel), and no other link.
- Given a TeamOS project page with an overview and a team table, when I open Client 360, then the project card shows the overview, the success criteria, the business value (each shortened to a few lines, with a "Show more" button that shows the full text) and the team (role, name, responsibilities; every stored row, at most 100 rows), and no contact email.
- Given a client without a linked record in a source, when I open Client 360, then the section for that source says "no linked record".

## Notes
- Requirement: REQ-030 in docs/requirements.md (user story). `docs/requirements.md` is the source; it also has the Clients empty-state criteria (AIAD-348). Synced 2026-12-08 for AIAD-396 to AIAD-399 and AIAD-408 ("Show more", Projects section, Tech Lead 2026-12-08, main session).
- Priority: Must. PRD reference: 4.5, App. B Q3.

## Definition of done
Tests tagged [REQ-030], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
