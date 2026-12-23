---
key: AIAD-99
type: task
title: "External: set up agent credentials for PRs (OQ-31, scope per ADR-014)"
status: ready
parent: AIAD-76
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 10
---
## Goal
There is no bot account (Tech Lead, 2026-11-10). ADR-014, in its own risk:high PR after Gate 3, sets the scope of the agent credentials: they cannot start workflows through `workflow_dispatch` or edit workflow YAML (see the ADR for the residual risks). Until ADR-014 is accepted, the Tech Lead's merge is the approval (Gate 3 decision 8). Due before any Production secret is added (Tech Lead, 2026-12-15, ADR-014: an organisation owner must allow and approve the token; until then agents use the full `orges-ci` login).

Brief: [docs/tasks/AIAD-99.md](../../tasks/AIAD-99.md) · ADR: [ADR-014](../../../project/decisions/adr-014-tech-lead-approval-on-github-free.md) (in force from the Tech Lead's merge of PR #8) · Requirements: REQ-064 · Sprint: 0 (started; due before any Production secret is added, Tech Lead 2026-12-15) · Owner: Tech Lead (external)

## Areas likely touched
- GitHub settings and the agent environment (no repository file)

## Acceptance checks
- The Tech Lead accepts ADR-014 by merging PR #8 (Gate 3 decision 8). The follow-up PR that applies the rule edits sets `status: accepted`.
- The `code-invention` organisation policy allows fine-grained tokens, and an organisation owner approved the agent token if the policy requires it.
- The agent credentials match ADR-014: no Actions write and no Workflows permission. They are not in the repository.
- Repository write access follows ADR-010 as amended by ADR-014.
- On every host and dev container where agents run, the restricted token is the only `orges-ci` credential: `gh auth status`, `git config --get credential.helper` and `ssh-add -l` show no other `orges-ci` credential, and VS Code git-credential and SSH-agent forwarding are off (ADR-014 precondition).
- The Claude GitHub App installation on the repository has no Workflows, no Actions write and no Administration permission (ADR-014, `claude.yml` jobs).
- Confirmation: Tech Lead records "agent credentials ready" as a comment on this item.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): Rewritten for the no-bot decision; scope per ADR-014 (PR #6 review round 3)
- 2026-11-11 (orchestrator): ADR-014 (proposed) added on branch docs/AIAD-99-adr-014-approval-v2: no bot account, restricted fine-grained token of orges-ci, approval = Tech Lead's merge (procedural control). PR #6 review finding 5.
- 2026-11-11 (orchestrator): residual risks listed with named controls (PR #8 review round 1)
- 2026-11-11 (orchestrator): ADR-014 stays `proposed`; the Tech Lead accepts it by merging PR #8, and the follow-up rule-edit PR sets `status: accepted`. Registry overwrite path and organisation token policy added (PR #8 review round 2)
- 2026-11-11: ADR-014: precondition that the restricted token is the only orges-ci credential, Claude App installation check, acceptance field (PR #8 review round 3)
- 2026-11-11: ADR-014 accepted: the Tech Lead merged PR #8 on 2026-11-11 (status recorded in AIAD-231)
- 2026-11-11: Tech Lead 2026-11-11: agents keep the full orges-ci login for now (Gate 3 decision 8); the restricted token waits for an organisation owner. AIAD-99 must be done before AIAD-214 merges (Sprint 3)
- 2026-11-12 (orchestrator): Deadline note added to gate-3.md decision 4 (PR #15 review round 6). The whole item is deferred, including the Claude GitHub App permission check. Interim residual risk: agents use the full orges-ci login with Workflows, Actions write and Administration access; procedural controls only (no agent merge of risk:high PRs, a Tech Lead approval for each push, agents never start the Production workflow).
- 2026-12-15: Tech Lead 2026-12-15 (main session): the deadline moves from 'before AIAD-214 merges' to 'before any Production secret is added' (gate-3.md note, ADR-014 amendment 2026-12-15). AIAD-214 no longer depends on this item.
- 2026-12-23 (main-session): backlog -> ready (dependencies done)
