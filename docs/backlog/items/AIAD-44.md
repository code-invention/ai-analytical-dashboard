---
key: AIAD-44
type: story
title: REQ-032 Flag projects at risk with configurable thresholds
status: backlog
parent: AIAD-5
labels:
  - backend
  - frontend
  - data
---
As a Management user, I want AIAD to flag projects at risk, so that I can act on projects before they lose money or slip.

## Acceptance criteria
- Given the default thresholds, when any one is true (budget burn >= 90%; burn more than 15 percentage points ahead of elapsed time; margin below target; more than 20% of issues overdue; sprint completion below 70%), then AIAD flags the project as "at risk".
- Given a flagged project, when I look at the flag, then it names the rules that triggered it in text.
- Given a project without a margin target, when AIAD evaluates the rules, then the margin rule does not apply to that project.
- Given an authorized user changes a threshold, when the next evaluation runs, then AIAD uses the new value.

## Notes
- Requirement: REQ-032 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.5, App. B Q3.
- Who sets thresholds and margin targets is open (OQ-19). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-032], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-12-04 (planner): Tech Lead decision 2026-12-04, relayed by the Orchestrator: Client 360 (AIAD-318) shows an "at risk" word with the fixed REQ-032 Jira thresholds (more than 20% of issues overdue, or sprint completion below 70%). The fixed values are accepted for now. Follow-up in this story: make the Client 360 thresholds configurable and move them server side (AIAD-227 thresholds API, AIAD-228 replaces the fixed values in the frontend). docs/plan.md §13
