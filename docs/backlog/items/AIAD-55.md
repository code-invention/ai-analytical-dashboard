---
key: AIAD-55
type: story
title: REQ-043 Apply AI widgets only after user approval
status: backlog
parent: AIAD-7
labels:
  - ai
  - backend
  - risk:high
---
As a Management user, I want AIAD to apply an AI widget only after I approve it, so that nothing changes on my dashboard without my OK.

## Acceptance criteria
- Given a preview, when I approve it, then `apply_widget` writes the widget to the `app` schema and it appears on the dashboard.
- Given a preview, when I reject it, then nothing changes.
- Given a call to `apply_widget` without a matching approval by the user, when the server receives it, then the server rejects it.
- Given an approval or a rejection, when it happens, then the audit log records it.

## Notes
- Requirement: REQ-043 in docs/requirements.md (user story).
- Priority: Should. PRD reference: 4.7, 5.

## Definition of done
Tests tagged [REQ-043], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-12-18 (orchestrator): The acceptance criteria of this requirement changed in docs/requirements.md (Tech Lead, 2026-12-18, AIAD-521, PR #445). That file is the source; the criteria above are the text of 2026-11-09.
