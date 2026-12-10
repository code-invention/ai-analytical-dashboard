---
key: AIAD-475
type: task
title: Decide a production environment with a required reviewer
status: backlog
parent: AIAD-76
labels:
  - devops
  - external
  - risk:high
estimate: S
---
## Goal
The Tech Lead decides if the Production workflow of AIAD-214 runs in a GitHub `production` environment with a required reviewer, in addition to the actor guard. This is a question, not a bug: PR #396 follows ADR-010.

Facts:
- ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`) assumes a private repository on GitHub Free. On that plan, environment protection rules are not available, so the actor guard (`github.actor` and `github.triggering_actor`) is the control, and no required reviewer is enforced.
- The repository is public. GitHub Free allows required reviewers on environments of public repositories (review of PR #396, finding 4 and its summary).
- PR #396 now says in the workflow comment and in the PR body that no required reviewer is enforced (fix of finding 4).

Options:
- (a) Keep ADR-010 as it is: the actor guard only. No change.
- (b) Create a `production` environment with the Tech Lead as the required reviewer, put the Production secrets on it, and add `environment: production` to the Production job (a small follow-up change of the AIAD-214 workflow). ADR-010 gets an amendment. Recommended by the reviewer as a second control, but it depends on the repository staying public.
- (c) Make the repository private again (repo public incident of 2026-12-07, a Tech Lead decision). Then ADR-010 stays valid as it is.

No sprint label: the Tech Lead decides it. A change of ADR-010 or of `project/` is a Tech Lead merge path; the GitHub environment and its secrets are set by the Tech Lead.

Requirements: REQ-064, REQ-084 · Risk: risk:high (production configuration) · Estimate: S · Owner: Tech Lead (external)

## Areas likely touched
- The decision is a comment on this item. For (b): the GitHub environment settings (Tech Lead), an ADR-010 amendment (Tech Lead merge path), and a follow-up devops task for the `environment:` line in the Production workflow (file tools only; the guard hook blocks shell commands that contain the workflow file name).

## Acceptance checks
- Given the decision, when it is recorded on this item, then it names the option and, for (b), the required reviewer and the follow-up task key (REQ-064).
- Given option (b), when a Production run starts, then it waits for the approval of the required reviewer before any job step uses a Production secret (REQ-064).

## Dependencies
- None.

## Log
- 2026-12-10 (planner): created (review of PR #396, finding 4)
