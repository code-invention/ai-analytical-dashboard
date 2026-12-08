---
key: AIAD-17
type: story
title: REQ-005 Sync TeamOS project and client page properties
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want the TeamOS projects database and client page properties in AIAD, so that AIAD can link client context to projects and clients.

## Acceptance criteria
- Given the pages shared with the Notion integration, when the TeamOS sync runs, then AIAD stores the projects database (name, client, status, start date, team and roles, and the link properties PRD, Figma Design, GitHub Backend, GitHub Frontend, Project Board, Project Shared Folder and Teams Channel) and the client page properties.
- Given a link property whose value is not an absolute http or https URL, when the TeamOS sync runs, then AIAD stores no value for that link.
- Given a project page with a "Project Overview" section and a "Team" table, when the TeamOS sync runs, then AIAD stores the overview text (at most 2,000 characters) and the role, name and responsibilities of each team row (at most 100 rows, each cell at most 200 characters), and it stores no contact email.
- Given a project page with a "Success Criteria" section and a "Business Value / Why This Project Exists" section, when the TeamOS sync runs, then AIAD stores the text of each section (at most 2,000 characters each).
- Given a "Team" table that lists client staff, when the TeamOS sync runs, then AIAD stores these rows like every other row.
- Given a page on the excluded-pages list (REQ-057), when the TeamOS sync runs, then AIAD stores and indexes nothing from that page.
- Given a page that is not shared with the integration, when the TeamOS sync runs, then AIAD has no data from that page.

## Notes
- Requirement: REQ-005 in docs/requirements.md (user story). `docs/requirements.md` is the source. Synced 2026-12-08 for AIAD-397 to AIAD-399 (limits 2,000 characters per section, Tech Lead 2026-12-08, main session).
- Priority: Must. PRD reference: 4.1, 6.
- TeamOS gives context and knowledge, not metrics. Text indexing is REQ-021. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-005], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
