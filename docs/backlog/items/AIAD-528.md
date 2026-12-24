---
key: AIAD-528
type: bug
title: "Asana card: the sign-in gets token advice on access_rejected, and
  architecture 5.3 still names the smallest access-test read"
status: done
parent: AIAD-489
labels:
  - backend
  - risk:low
estimate: XS
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/468
---
Environment: dev; found in the review of PR #451 (AIAD-527), 2026-12-23.

Requirements: REQ-088, REQ-090, REQ-099 · Risk: risk:low

## Steps to reproduce
1. Connect Asana with "Connect with Asana" (a sign-in, not a token).
2. Let a sync run fail with a 401 or 403 from Asana (`SourceAccessRejected`).
3. Open the Asana card or the Manage panel.

## Expected / Actual
- Expected: the cause sentence fits a sign-in connection, for example "Asana refused a request. Connect Asana again. If it fails again, contact IT Operations."
- Actual: `run_failure` gives the API key sentence: "Asana did not accept the token. Copy the whole token again from Asana." A sign-in has no token to copy. The same applies to every OAuth source (Notion, Jira, HubSpot).
- Also: `docs/architecture.md` §5.3 says that the Asana access test makes "the smallest read of each entity type". Since AIAD-527 it reads the project and the task with the opt_fields of the sync.

## Acceptance checks
- Given a stored OAuth access and a failed run with `SourceAccessRejected`, then the card and the run list give the sign-in sentence (REQ-088, REQ-099).
- Given a stored API key, then the sentence does not change.
- The §5.3 line names the opt_fields of the sync.

Severity: minor

## Log
- 2026-12-23 (main-session): created
- 2026-12-24 (main-session): AIAD-539 corrected the access-test line of architecture 5.3 (the test reads with the opt_fields of the sync, and the task read is the task request of the first import). The message for a sign-in connection stays open here.
- 2026-12-24 (main-session): backlog -> in_progress
- 2026-12-24 (main-session): in_progress -> in_review
- 2026-12-24 (main-session): Review of PR 468 (APPROVE, 2 nits): a Notion sign-in test guards the two source names. The run sentence sends the Admin to "Test again" and not to a new connection, because a new connection does not repair a missing permission (AIAD-540). Tech Lead check: confirm the wording of the new REQ-088 criterion.
- 2026-12-24 (main-session): in_review -> done
