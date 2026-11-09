---
key: AIAD-75
type: story
title: REQ-063 Alert IT Operations on disk, restart and sync failures
status: backlog
parent: AIAD-11
labels:
  - devops
  - risk:high
---
As an IT Operations admin, I want alerts for low disk space, container restarts and failed syncs, so that I can fix problems before users notice them.

## Acceptance criteria
- Given disk usage above the agreed threshold, when the check runs, then IT Operations gets an alert.
- Given a container that restarts, when the restart happens, then IT Operations gets an alert.
- Given a failed sync, when the run ends, then IT Operations gets an alert with tenant, source and error.

## Notes
- Requirement: REQ-063 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 7.
- Alert channel and thresholds are open (OQ-27). No on-call. Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-063], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
