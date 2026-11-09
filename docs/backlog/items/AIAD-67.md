---
key: AIAD-67
type: story
title: REQ-055 Record all AI activity in the audit log
status: backlog
parent: AIAD-10
labels:
  - backend
  - ai
  - risk:high
---
As an Admin, I want every AI question, tool call and query in the audit log with tokens, cost and duration per step, so that we can explain and control what the AI did.

## Acceptance criteria
- Given an AI question, when the agent answers, then the audit log has one entry for the question and one per tool call and query, each with user, tenant, time, tokens, cost and duration.
- Given a failed or stopped answer, when it ends, then the audit log records it too.
- Given the app and AI database roles, when they try to change or delete audit entries, then the database rejects it.

## Notes
- Requirement: REQ-055 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.10, 5, 10 SC10.

## Definition of done
Tests tagged [REQ-055], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
