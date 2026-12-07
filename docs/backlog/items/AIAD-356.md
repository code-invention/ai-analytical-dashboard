---
key: AIAD-356
type: story
title: REQ-091 Choose what to sync from lists in the connect dialog
status: backlog
parent: AIAD-351
labels:
  - backend
  - frontend
  - risk:medium
---
As an Admin, I want to choose what AIAD syncs from lists of what my access can see, so that I never copy or type a technical ID.

## Acceptance criteria
- Given a passed TeamOS test, when step 3 opens, then it lists the Notion databases that the access can read, by title (with the title of the parent page when there is one), and the Admin selects one as the projects database.
- Given more than 10 databases, when the list shows, then a search field filters the list by title.
- Given no database that the access can read, when step 3 opens, then it says that AIAD cannot see a database, tells the Admin to share the projects database with the AIAD integration in Notion, and offers "Refresh".
- Given a Notion link that the Admin pastes in place of a list choice, when the link points to a database that the access can read, then AIAD accepts it and shows the title of the database for confirmation.
- Given a pasted link to a page, to a database that the access cannot read, or a text that is not a Notion link, when the Admin selects "Next", then AIAD saves nothing and says what is wrong (for example "This link opens a page, not a database. Open the projects database in Notion and copy its link.") (AIAD-349).
- Given a passed Jira test, when step 3 opens, then it shows the Jira project list of REQ-010 (TAL cannot be selected), and "Next" needs at least one selected project.
- Given a passed MOCO test, when step 3 opens, then it says that there is nothing to choose and that AIAD imports users, absences and time entries. It shows no control for the MOCO areas (REQ-086).
- Given a passed HubSpot test, when step 3 opens, then it says that there is nothing to choose and that AIAD imports companies, deals and owners (REQ-006).
- Given a connected source whose selection the Admin changes later (REQ-095), when the change makes the reconciliation remove data (REQ-009), then the dialog says before it saves which data AIAD removes (for example "AIAD removes the TeamOS projects of the old database at the next reconciliation.") and saves only after the Admin confirms.

## Notes
- Requirement: REQ-091 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-091], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
