---
key: AIAD-494
type: task
title: Show "Connect with <provider>" in step 1 for every source with OAuth
status: done
parent: AIAD-362
labels:
  - frontend
  - risk:high
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/434
---
## Goal
Step 1 of the connect dialog offers "Connect with <provider>" first and "Use an API key instead" second, for each source that the overview marks with `oauthAvailable`. The link, the texts and the return states come from the source.

Brief: [docs/tasks/AIAD-494.md](../../tasks/AIAD-494.md) · Requirements: REQ-089, REQ-096, REQ-097, REQ-099, REQ-076 · Risk: risk:high · Estimate: S · Branch: `feat/AIAD-494-connect-with-provider` · Approx. lines: 150

## Areas likely touched
- `frontend/src/features/data-sources/ConnectDialog.tsx`, `connect-strings.ts`, `api.ts`, `connect-notion.test.tsx`, `connect-dialog.test.tsx`.

## Acceptance checks
- Given TeamOS step 1, then it looks and works as before: the tests of `connect-notion.test.tsx` pass with no change in their expectations (REQ-096).
- Given a source with `oauthAvailable` true, then "Connect with <provider>" shows first, "Use an API key instead" shows the key fields, and the button goes to the start route of that source (REQ-089, REQ-097, REQ-099).
- Given a source with `oauthAvailable` false, then step 1 shows the key fields only (REQ-089).
- Given the return `oauth=stopped` or `oauth=failed`, then step 1 shows the text of that state with the name of the provider, and the focus goes to that text (REQ-096, REQ-076).
- Given Jira or HubSpot with `oauthAvailable` true, then the help text is the text of decision D2 (REQ-097).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-492

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (orchestrator): in_progress -> in_review
- 2026-12-17 (orchestrator): Review of PR 434: APPROVE with four non-blocking findings. Finding 2: after a return with oauth=stopped or oauth=failed the focus goes to the dialog heading, not to the return text (Done-when item 4). The message has the role alert. The fix (focus on the return text) and findings 1, 3 and 4 (the tab stop of the shared Dialog follows content changes, a Playwright check for it, an encoded workspace ID) are in the next frontend pull request (branch feat/AIAD-508-connect-with-jira). AIAD-494 stays in review until that pull request merges.
- 2026-12-17 (orchestrator): The focus fix is in the pull request of AIAD-508: after a stopped or failed return the focus goes to the message.
- 2026-12-17 (orchestrator): in_review -> done
