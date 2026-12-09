---
key: AIAD-427
type: task
title: "External: Tech Lead confirms the real format of the TeamOS Team table
  (Name cell with @-mentions)"
status: backlog
parent: AIAD-42
labels:
  - backend
  - risk:low
  - sprint-3
  - external
estimate: S
rank: 2924
---
## Goal
The Tech Lead confirms how the real TeamOS project pages fill the Team table, so that the AIAD-399 build matches them. The synthetic test fixtures use plain text only.

The build of AIAD-399 (PR #312) does this today:
- It uses the first table with a header row after a "Team" heading, and reads only the columns Role, Name and Responsibilities, by header name. It never reads the contact-email column.
- In the Name cell only, a Notion user @-mention gives the display name of the user, without the leading "@". The user object (and its email) is never read. Every other mention shows as `[mention]`.
- A cell with an email-like text is dropped (AIAD-424 makes this check stricter).

Questions for the Tech Lead (no names or values in the answer, only the format):
1. Does the Name column hold plain text, user @-mentions, or both?
2. Is the heading always "Team", and is the table the first table after it?
3. Do the column headers read Role, Name and Responsibilities on every page?

If the answer differs from the build, the Orchestrator files a backend task.

Requirements: REQ-005, REQ-030, REQ-077 · Risk: risk:low (a question) · Estimate: S · Sprint: 3 (main session 2026-12-09, under the Tech Lead's standing authority; the Tech Lead can move it) · Owner: Tech Lead (external)

Source: PR #312 review, round 1 finding 4 and its `Tech Lead check:` line; main-session decision of 2026-12-08 (an @-mention in the Name cell gives the display name).

## Areas likely touched
- The answer is a comment on this item.

## Acceptance checks
- The Tech Lead's answer to the three questions is recorded on this item. Then AIAD-432 can check the Team rows on Dev.

## Dependencies
- AIAD-399

## Log
- 2026-12-09 (planner): created
