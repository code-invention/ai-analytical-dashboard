---
key: AIAD-73
type: story
title: REQ-061 Back up production daily and test restores
status: backlog
parent: AIAD-11
labels:
  - devops
  - risk:high
---
As an IT Operations admin, I want nightly encrypted backups of the production database and upload volume and regular restore tests, so that we meet RPO 24 hours and RTO 1 business day.

## Acceptance criteria
- Given Production, when the nightly backup runs, then it creates an encrypted dump of the database and the upload volume and copies it to off-site backup storage in the EU.
- Given the backup store, when retention runs, then it keeps 14 daily and 8 weekly copies.
- Given the go-live and then each month, when the restore test runs, then the team restores a backup to a separate environment, checks it, and records the result and duration.
- Given a failed backup, when the job ends, then IT Operations gets an alert.

## Notes
- Requirement: REQ-061 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.11, 5, 7.
- Dev and Staging have no database backups. They re-sync from the sources. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-061], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
