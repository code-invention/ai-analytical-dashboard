---
key: AIAD-14
type: story
title: REQ-002 Connect tenant source accounts with read-only service accounts
status: backlog
parent: AIAD-1
labels:
  - backend
  - risk:high
---
As an Admin, I want to connect my tenant's MOCO, Jira, TeamOS and HubSpot accounts with dedicated read-only credentials, so that AIAD reads only in-scope data and never uses the admin-level keys of other tools.

## Acceptance criteria
- Given an Admin of tenant A, when the Admin saves credentials for a source, then AIAD stores them for tenant A only and never shows the secret value again.
- Given saved credentials, when the Admin selects "Test connection", then AIAD shows success or a clear error message without the secret value.
- Given an Admin of tenant A, when the Admin opens the connector settings, then the Admin sees no connector or credential of tenant B.
- Given any connector, when it calls the source API, then it sends no request that creates, changes or deletes source data.

## Notes
- Requirement: REQ-002 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, 6.
- Where app credentials are stored is a Gate 2 decision (open questions OQ-02). Service users come from IT Operations (PRD section 7, Dependencies). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-002], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
