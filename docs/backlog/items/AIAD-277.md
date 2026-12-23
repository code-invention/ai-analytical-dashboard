---
key: AIAD-277
type: task
title: Create Jira person identities so people.match can link Jira people
status: ready
parent: AIAD-20
labels:
  - backend
  - risk:high
estimate: M
---
## Goal
The Jira sync stores the assignees of in-scope issues as a raw `user` entity (account ID, company email when Jira shows it, display name, active flag) from the issue payload, with no extra request. The Jira core mapping creates `core.person` and `core.person_identity` rows with `source = 'jira'`, sets `core.issue.assignee_id`, and `people.match` links Jira people by email (REQ-018). Low priority: Jira is optional and not in use now (Tech Lead 2026-11-26).

Brief: [docs/tasks/AIAD-277.md](../../tasks/AIAD-277.md) · Requirements: REQ-018, REQ-004, REQ-077 · Sprint: not planned (backlog) · Branch: `feat/AIAD-277-jira-person-identities`

## Areas likely touched
- `backend/src/aiad/connectors/jira/mapping.py` (`user` allowlist and mapper), `connectors/jira/connector.py` (user records in the issue page; `reconcile()`)
- `backend/src/aiad/connectors/jira/core_mapping.py` (from AIAD-274 Part B)
- `backend/tests/connectors/jira/`

## Acceptance checks
- Given an issue page whose assignee has a visible email, when the page is written, then a `core.person_identity` row with `source = 'jira'`, the account ID and the email exists, and the issue's `assignee_id` is that person (REQ-018).
- Given the same email in MOCO and Jira (case ignored), when `people.match` runs after the Jira run, then both identities belong to one person (REQ-018).
- Given an assignee whose email Jira hides, when the page is mapped, then the identity has no email and the person shows as unmatched (REQ-018).
- Given a TAL issue or an app (non-`atlassian`) account, when the page is mapped, then no user record or identity is stored for it (REQ-004, REQ-077).

## Dependencies
- AIAD-274

## Log
- 2026-12-01 (orchestrator): created
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
