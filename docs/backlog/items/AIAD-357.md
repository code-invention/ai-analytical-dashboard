---
key: AIAD-357
type: story
title: REQ-092 Schedule the first import in quiet hours or start it now
status: backlog
parent: AIAD-363
labels:
  - backend
  - frontend
  - risk:medium
---
As an Admin, I want to see when the first import starts and to start it at once when I need the data today, so that the import does not slow other tools in business hours unless I decide so.

## Acceptance criteria
- Given step 4 inside the business-hours window, when it opens, then it says that the first import starts today at 18:00 (Europe/Berlin), after business hours, and it offers "Start now" and "Finish".
- Given step 4 outside the business-hours window, when it opens, then it says that the first import starts now, and it offers no "Start now".
- Given "Start now", when the Admin selects it, then the dialog first says that the import uses part of the request limit of the source in business hours and that other tools that use the source can become slower. AIAD starts the import only after the Admin confirms.
- Given a confirmed "Start now", when the worker takes jobs, then the import starts within 5 minutes (proposed), stays inside the quota share of REQ-011 and runs after the queued incremental jobs (REQ-012).
- Given a first import that is already scheduled or running for the source, when step 4 opens, then it shows that state and AIAD queues no second import.
- Given "Start now" or "Finish", when the dialog closes, then the card shows the planned start time or "First import running" (REQ-088).
- Given a confirmed "Start now", when AIAD queues the import, then the audit log records it (REQ-002).

## Notes
- Requirement: REQ-092 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, A.2.
- **Rule (against OQ-14):** The Gate 2 default of OQ-14 says that backfills run outside 08:00–18:00 Europe/Berlin "when possible". This requirement defines "when possible". When the Admin finishes the dialog inside the business-hours window (`BACKFILL_QUIET_HOURS`, default 08:00–18:00 Europe/Berlin), AIAD plans the first import for the end of the window. Outside the window, AIAD starts it at once. A "Start now" by an Admin is the only way to start a first import inside business hours. The quota share of REQ-011 (at most 50% of the remaining quota per window, OQ-14) and the job priority of REQ-012 (incremental syncs first, tenants in turn) apply also then. The Tech Lead confirms the rule (OQ-51); until then it is the proposed default.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-092], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
