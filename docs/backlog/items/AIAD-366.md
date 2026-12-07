---
key: AIAD-366
type: story
title: REQ-089 Connect a data source with an API key in a guided dialog
status: backlog
parent: AIAD-363
labels:
  - frontend
  - backend
  - risk:high
---
As an Admin without technical training, I want a guided dialog that asks only for the access of one source, so that I connect the source myself, without the browser console and without IT Operations.

## Acceptance criteria
- Given a "Not connected" card, when the Admin selects "Connect", then a dialog opens with four steps in this order: 1 Access, 2 Test, 3 Choose what to sync, 4 First import. The dialog shows the current step and the number of steps in text.
- Given step 1 of a source, when the dialog shows it, then it shows only the fields that the source needs (table above). Each field has a label, a short help text that tells where the value is in the source app, and an example of the correct form (for example `example.mocoapp.com`).
- Given step 1 of a source with OAuth in this release (REQ-096, REQ-097), when the dialog shows it, then it offers "Connect with <provider>" first and always offers "Use an API key instead". Given a source without OAuth in this release, when the dialog shows step 1, then it shows the API key fields only.
- Given a secret field (API key, token or secret), when the Admin pastes a value, then the field accepts it and masks it, and a "Show" control shows it in clear text on request.
- Given a field with a value of the wrong form (for example a MOCO address that is not `<name>.mocoapp.com`, or an empty field), when the Admin selects "Next", then the dialog shows a plain-language message next to the field and stays on step 1.
- Given valid values, when the Admin selects "Next", then AIAD runs the test of step 2 (REQ-090). AIAD keeps the access for the tenant only after the test passes. Until then, the card stays "Not connected".
- Given an Admin who closes the dialog after a passed test, when the Admin opens the card again, then the dialog continues at the first open step, and AIAD still has the access.
- Given a tenant whose onboarding checklist is complete, when an Admin connects a source and starts its first import, then no step needs the browser console, a hand-written API call, a command line or IT Operations (REQ-002).
- Given a keyboard user, when the user works through the steps, then the focus moves to the heading of each new step, Escape closes the dialog (after a confirmation when values are not saved), and the focus goes back to the card (REQ-076).

## Notes
- Requirement: REQ-089 in docs/requirements.md (user story). Added 2026-12-07 (Tech Lead decision: a non-technical Admin sets up the connectors in the app).
- Priority: Must. PRD reference: 4.1, 4.11.
- Tasks: the planner adds them (briefs in docs/tasks/).

## Definition of done
Tests tagged [REQ-089], docs, reviewed, deployed to Dev.

## Log
- 2026-12-07 (product-analyst): created
- 2026-12-07 (planner): re-keyed from AIAD-366
