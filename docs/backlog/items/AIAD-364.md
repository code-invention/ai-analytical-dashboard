---
key: AIAD-364
type: story
title: REQ-087 Open the Data sources page from the sidebar
status: backlog
parent: AIAD-363
labels:
  - frontend
  - backend
  - risk:medium
---
As an Admin, I want a "Data sources" entry in the sidebar, so that I find the setup of all sources in one place without help.

## Acceptance criteria
- Given a user with the Admin role, when the user opens any page, then the sidebar shows the entry "Data sources", and the entry opens the Data sources page.
- Given a user without the Admin role (for example Management only), when the user opens any page, then the sidebar shows no "Data sources" entry.
- Given a user without the Admin role, when the user opens the address of the Data sources page or calls its API, then AIAD shows the "no access" page and the API returns HTTP 403.
- Given an Admin without the Management role, when the Admin uses the Data sources page, then the page shows no business record. The only exception is the names of the source client records in the "Review clients" step (REQ-093): the PRD gives client mapping to the Admin (section 2, REQ-053).
- Given the Data sources page and its dialogs, when the automated accessibility check and the keyboard check of REQ-076 run, then they pass.

## Notes
- Requirement: REQ-087 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 2, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-087], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
- 2026-12-07 (planner): re-keyed from AIAD-364
