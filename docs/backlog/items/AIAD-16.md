---
key: AIAD-16
type: story
title: REQ-004 Sync Jira issues and sprints for selected projects
status: backlog
parent: AIAD-1
labels:
  - backend
  - data
  - risk:high
---
As a Management user, I want issues and sprints from the selected Jira projects in AIAD, so that AIAD can show delivery health per project and client.

## Acceptance criteria
- Given the selected Jira projects, when the Jira sync runs, then AIAD stores issues (key, type, status, priority, assignee, dates, sprint, epic), sprints, status-change timestamps and user IDs for people matching.
- Given the TAL project, when the Jira sync runs, then AIAD stores no TAL data, even if someone selected TAL.
- Given Jira worklogs, comments, attachments, full history or linked issues, when the Jira sync runs, then AIAD does not store them.

## Notes
- Requirement: REQ-004 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.

## Definition of done
Tests tagged [REQ-004], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
