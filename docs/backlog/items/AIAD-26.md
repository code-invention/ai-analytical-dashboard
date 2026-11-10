---
key: AIAD-26
type: story
title: REQ-014 Receive verified webhooks and fetch the current record
status: backlog
parent: AIAD-2
labels:
  - backend
  - risk:high
---
As a Management user, I want source changes to reach AIAD through webhooks within minutes, so that I see changes faster than with hourly polling.

## Acceptance criteria
- Given a webhook request with a missing or wrong signature or secret, when AIAD receives it, then AIAD rejects it with HTTP 401 and creates no job.
- Given a verified webhook, when AIAD receives it, then AIAD writes a job to the Postgres job table and the job fetches the current record from the source instead of trusting the payload.
- Given the same webhook delivered twice, when AIAD processes both, then the stored data is the same as after one delivery.
- Given the Dev environment, when someone calls a webhook path from the internet, then the path is not reachable (public in Staging and Production only).

## Notes
- Requirement: REQ-014 in docs/requirements.md (user story).
- Priority: Could. PRD reference: 4.2, 5.

## Definition of done
Tests tagged [REQ-014], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
