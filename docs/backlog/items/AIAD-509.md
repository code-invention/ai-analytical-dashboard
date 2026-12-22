---
key: AIAD-509
type: task
title: "MOCO guided key: account name, three steps and a button that opens MOCO"
status: done
parent: AIAD-490
labels:
  - frontend
  - risk:low
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/430
---
## Goal
Step 1 for MOCO asks for the account name only, shows three numbered steps with the menu names of MOCO, and has a button that opens the MOCO account in a new tab.

Brief: [docs/tasks/AIAD-509.md](../../tasks/AIAD-509.md) · Requirements: REQ-100, REQ-089, REQ-076 · Risk: risk:low · Estimate: S · Branch: `feat/AIAD-509-moco-guided-key` · Approx. lines: 150

## Areas likely touched
- `frontend/src/features/data-sources/` (`ConnectDialog.tsx`, `connect.ts`, `connect-strings.ts`, `connect-dialog.test.tsx`).

## Acceptance checks
- Given step 1 for MOCO, then it shows the account name field with `.mocoapp.com` after it, the three steps and the key field, and no field for a full address (REQ-100).
- Given a pasted full address, when the Admin leaves the field, then the field holds the account name only (REQ-100).
- Given a valid account name, then "Open MOCO" opens the account in a new tab; given an empty or wrong name, then the button is not available (REQ-100).
- Given an account name of the wrong form or an empty key, when the Admin selects "Next", then a message shows next to the field and the dialog stays on step 1 (REQ-089).
- Given valid values, when the Admin selects "Next", then the request body is `{baseUrl: "<name>.mocoapp.com", secret}` as today, and steps 2 to 4 do not change (REQ-100).
- Given a keyboard user and a screen reader, then the steps are a numbered list, the suffix belongs to the field description, and the button says that a new tab opens (REQ-076).
- End-to-end check: `cd frontend && npm test -- src/features/data-sources`

## Dependencies
- AIAD-511

## Log
- 2026-12-17 (main-session): created
- 2026-12-17 (main-session): backlog -> in_progress
- 2026-12-17 (main-session): in_progress -> in_review
- 2026-12-17 (main-session): in_review -> done
