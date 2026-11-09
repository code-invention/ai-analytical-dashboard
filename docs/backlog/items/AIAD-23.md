---
key: AIAD-23
type: story
title: REQ-011 Respect source rate limits per tenant and source
status: backlog
parent: AIAD-1
labels:
  - backend
---
As an Admin, I want connectors to stay inside each source's rate limits, so that AIAD does not break the n8n workflows and other tools that share the same API quota.

## Acceptance criteria
- Given the remaining-request headers of a source, when the remaining budget falls below the configured reserve, then the connector slows down instead of failing.
- Given an HTTP 429 response, when the connector receives it, then it waits (using Retry-After if present) and continues the run without marking it as failed.
- Given MOCO (about 120 requests per 2 minutes), when backfill and incremental sync run together, then AIAD stays under its configured share of the limit for that tenant.
- Given any source, when connectors run, then AIAD tracks the request budget per tenant and source and logs it per run.

## Notes
- Requirement: REQ-011 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.1, A.2.
- The share of the quota that AIAD may use is not defined (OQ-14). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-011], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
