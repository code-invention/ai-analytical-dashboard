---
key: AIAD-490
type: story
title: REQ-100 Connect MOCO with a guided API key step
status: backlog
parent: AIAD-363
labels:
  - frontend
  - risk:low
---
As an Admin without technical training, I want the MOCO step to ask for my account name only and to show me where the key is, so that I connect MOCO without help.

## Acceptance criteria
- Given step 1 for MOCO, when the dialog shows it, then it asks for the account name in one field, shows `.mocoapp.com` after the field, and gives an example (`example`). The dialog shows no field for a full address.
- Given an Admin who pastes a full address (for example `example.mocoapp.com` or `https://example.mocoapp.com/`), when the Admin leaves the field, then the field keeps the account name only.
- Given step 1 for MOCO, when the dialog shows it, then it shows three numbered steps with the menu names of MOCO: open "Settings > Extensions > API & Webhooks" in MOCO, create an account API key with read-only access, and paste the key in the field below.
- Given a valid account name, when the Admin selects "Open MOCO", then the MOCO account of that name opens in a new browser tab, and the name of the button says that a new tab opens. Given an empty or wrong account name, when the dialog shows the button, then the button is not available.
- Given an account name of the wrong form or an empty key, when the Admin selects "Next", then the dialog shows a plain-language message next to the field and stays on step 1 (REQ-089).
- Given valid values, when the Admin selects "Next", then the test of REQ-090 runs, and steps 2 to 4 do not change.

## Notes
- Requirement: REQ-100 in docs/requirements.md (user story). Added 2026-12-17 (Tech Lead decision: each source connects in the easiest way; MOCO has API keys only; main session).
- Priority: Should (proposed, OQ-59). PRD reference: 4.1, 4.11.
- Tasks: AIAD-509. Brief in docs/tasks/.

## Definition of done
Tests tagged [REQ-100], docs, reviewed, deployed to Dev.

## Log
- 2026-12-17 (main-session): created
