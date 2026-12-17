---
key: AIAD-518
type: task
title: "Jira site step: show the server text of a refused save; two test follow-ups"
status: backlog
labels:
  - frontend
  - risk:medium
estimate: S
---
## Goal
An Admin who cannot save a Jira site reads the reason. Today each refused save says "Try again", also when a new try cannot help (the access ended, or the site is not in this access). Source: Bot review of PR 436, findings 1 to 3.

## Areas likely touched
- `frontend/src/features/data-sources/JiraSiteStep.tsx`, `jira-site.test.tsx`, `frontend/src/components/ui/overlays.test.tsx`.

## Acceptance checks
- A 409 or a 422 of the save shows the `detail` text of the server as text. Each other failure keeps the text of today.
- A test covers a stored site that is not in the list: the choice shows, and no access test starts.
- The spies on `Element.prototype` in `overlays.test.tsx` are restored also when the test fails.

## Dependencies
- AIAD-508

## Log
- 2026-12-17 (orchestrator): created
