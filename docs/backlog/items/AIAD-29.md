---
key: AIAD-29
type: story
title: REQ-017 Link clients and projects across sources on a mapping screen
status: backlog
parent: AIAD-3
labels:
  - data
  - backend
  - frontend
  - ai
---
As an Admin, I want to confirm AI-suggested links between the MOCO, Jira, TeamOS and HubSpot records of each client and project, so that Client 360 and metrics combine the right records.

## Acceptance criteria
- Given unlinked source records, when the AI suggests a link, then the mapping screen shows the suggestion with its reason and confidence.
- Given a suggestion, when the Admin confirms or rejects it, then AIAD saves the decision and does not suggest a rejected link again.
- Given one AIAD client record, when the Admin links several records of the same source, then AIAD stores all links (many-to-many).
- Given an unconfirmed suggestion, when a dashboard or answer uses the client, then AIAD uses only confirmed links.

## Notes
- Requirement: REQ-017 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.3, 4.11.
- No master system: each source stays authoritative for its own data. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-017], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
