---
key: AIAD-37
type: story
title: REQ-025 Sort, filter, group, page and export table widgets
status: backlog
parent: AIAD-5
labels:
  - frontend
---
As a Management user, I want to sort, filter, group and page table widgets and export them as CSV, so that I can analyse and share the detail behind a KPI.

## Acceptance criteria
- Given a table widget, when I sort, filter, group or change the page, then the table updates and keeps the global filters.
- Given a filtered table, when I select "Export CSV", then the file contains exactly the rows and columns that I am allowed to see with the current filters.
- Given a cell value that starts with "=", "+", "-" or "@", when I export it, then the CSV escapes the value so that spreadsheet programs do not run it as a formula.

## Notes
- Requirement: REQ-025 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5.

## Definition of done
Tests tagged [REQ-025], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
