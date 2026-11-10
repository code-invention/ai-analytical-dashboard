---
key: AIAD-79
type: story
title: REQ-067 Enforce least privilege for the AI and service accounts
status: backlog
parent: AIAD-12
labels:
  - backend
  - ai
  - risk:high
---
As a Management user, I want the AI and the connectors to have only the access they need, so that a fault or an attack cannot change data.

**Requirement:** The AI database role reads only the curated views and the knowledge index. It writes to the `app` schema only through the approved apply path. Source service accounts are dedicated, read-only and limited to in-scope data. AIAD never writes to MOCO, Jira or Notion.

**Target:** 0 write privileges of the AI role outside the approved apply path (checked by a test of the role grants). 0 write calls to any source in the connector test suite.

## Acceptance criteria
- Given the AI database role, when a test lists its grants, then it has SELECT only on `curated` and the index, and no other privilege outside the apply path.
- Given the connector test suite, when it records all source calls, then none of them writes to a source.

## Notes
- Requirement: REQ-067 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.

## Definition of done
Tests tagged [REQ-067], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
