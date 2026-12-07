---
key: AIAD-358
type: story
title: REQ-093 Show the import result and create clients from a source
status: backlog
parent: AIAD-363
labels:
  - frontend
  - backend
  - risk:high
---
As an Admin, I want to see what the first import brought in and to create the AIAD clients from it with one action, so that Client 360 and the client filter work without a manual setup of each client.

## Acceptance criteria
- Given a first import that ended with success, when an Admin opens the Data sources page, then the card shows one result line with the end time and the counts per entity type (for example "Import finished on 8 Dec at 19:42: 1,234 time entries, 56 people, 78 absences.").
- Given a first import that failed, when the card shows, then it shows "Sync failed" with the plain-language cause (REQ-090) and "Try again". A new try continues from the last checkpoint (REQ-007).
- Given a finished import of a source that delivers client records, when unlinked client records of that source exist, then the card offers the step "Review clients" with the number of these records.
- Given the "Review clients" step, when it opens, then it lists the unlinked client records of the source by name, and it has one main action, "Create clients from <source>" (for example "Create clients from TeamOS").
- Given two or more records whose names are equal when AIAD ignores case, spaces, punctuation and legal-form endings (for example "Example Client GmbH" and "example client gmbh."), when the list shows them, then it groups them with a hint that the names look alike and that AIAD creates one client and suggests the other records as links. Only the first record of the group is selected (proposed rule, OQ-54).
- Given a record whose name is equal to the name of an existing AIAD client by the same rule, when the list shows it, then it shows the hint "Looks like the client <name>", and the record is not selected.
- Given the main action, when the Admin selects it, then AIAD creates one AIAD client for each selected record, with a confirmed link to that record (AIAD-291), and shows the result (for example "AIAD created 10 clients. 2 records did not change.").
- Given records that the Admin did not select, when the creation ends, then they stay unlinked, and the link suggestions of REQ-017 offer them on the mapping screen.
- Given a selected record that another Admin linked in the meantime, when the action runs, then AIAD skips that record, counts it as "did not change" and creates the other clients.

## Notes
- Requirement: REQ-093 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.3, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-093], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
