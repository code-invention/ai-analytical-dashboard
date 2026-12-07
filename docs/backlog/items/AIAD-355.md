---
key: AIAD-355
type: story
title: REQ-090 Test the connection and explain the result in plain language
status: backlog
parent: AIAD-351
labels:
  - backend
  - frontend
  - risk:medium
---
As an Admin, I want AIAD to test the access at once and to tell me in plain words what works and what to fix, so that I can fix a problem without technical help.

## Acceptance criteria
- Given access from step 1, when the test runs, then AIAD checks that the source accepts the access, and that the access can read each entity type that AIAD syncs from that source. The test sends read requests only (REQ-002, REQ-067).
- Given a test that passes, when the result shows, then it says so in one sentence and names what AIAD can read (for example "MOCO accepted the key. AIAD can read users, absences and time entries.").
- Given a check that fails, when the result shows, then the message says what failed, the likely cause and the next action, in plain language (for example "MOCO did not accept the key. Copy the whole key again from MOCO." or "The key works, but it cannot read time entries. Use an account API key with read access.").
- Given each failure class (access rejected, read permission missing, address not found, source rate limit, source not reachable, time-out), when the test meets it, then AIAD shows the message of that class from one reviewed list of messages.
- Given any test message, when it shows, then it contains no secret, no source ID value and no stack trace, and an HTTP status code is never the only content.
- Given a test that takes longer than 20 seconds (proposed), when the time ends, then AIAD stops the test and says that the source did not answer in time and that the Admin can try again in a few minutes.
- Given a failed test, when the Admin selects "Back" and changes the access, then the Admin can run the test again.
- Given a test result, when AIAD writes a log entry, then the entry has the source and the failure class and no secret (REQ-070).

## Notes
- Requirement: REQ-090 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-090], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
