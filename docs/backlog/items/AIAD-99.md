---
key: AIAD-99
type: task
title: "External: set up agent credentials for PRs (OQ-31, scope per ADR-014)"
status: backlog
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
There is no bot account (Tech Lead, 2026-11-10). ADR-014, in its own risk:high PR after Gate 3, sets the scope of the agent credentials: they cannot dispatch workflows or edit workflow YAML (see the ADR for the residual risks). Until ADR-014 is accepted, the Tech Lead's merge is the approval (Gate 3 decision 8). Due before Sprint 1.

Brief: [docs/tasks/AIAD-99.md](../../tasks/AIAD-99.md) · ADR: [ADR-014](../../../project/decisions/adr-014-tech-lead-approval-on-github-free.md) (proposed) · Requirements: REQ-064 · Sprint: 0 (before Sprint 1) · Owner: Tech Lead (external)

## Areas likely touched
- GitHub settings and the agent environment (no repository file)

## Acceptance checks
- ADR-014 has `status: accepted`, a date and `decided_by` (set by the Tech Lead in its own risk:high PR, PR #8).
- The agent credentials match ADR-014: no Actions write and no Workflows permission. They are not in the repository.
- Repository write access follows ADR-010 as amended by ADR-014.
- Confirmation: Tech Lead records "agent credentials ready" as a comment on this item.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orchestrator): Rewritten for the no-bot decision; scope per ADR-014 (PR #6 review round 3)
- 2026-11-11 (orchestrator): ADR-014 (proposed) added on branch docs/AIAD-99-adr-014-approval-v2: no bot account, restricted fine-grained token of orges-ci, approval = Tech Lead's merge (procedural control). PR #6 review finding 5.
- 2026-11-11 (orchestrator): ADR-014 accepted by the Tech Lead (decided_by Orges Avdiu, 2026-11-11) with the PR #8 merge; residual risks listed with named controls (PR #8 review round 1)
