# AIAD-99: External: set up agent credentials for PRs (OQ-31, scope per ADR-014)

**Story:** AIAD-76 · **Requirement IDs:** REQ-064 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (started; due before any Production secret is added, Tech Lead 2026-12-15)
**Risk:** risk:high — Production protection on GitHub Free depends on what the agent credentials can do (ADR-010, ADR-014).
**Depends on:** none
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-014 (`project/decisions/adr-014-tech-lead-approval-on-github-free.md`, in force from the Tech Lead's merge of PR #8)

## Goal
There is no bot account (Tech Lead, 2026-11-10). ADR-014, in its own risk:high PR after Gate 3, sets the scope of the agent credentials: they cannot start workflows through `workflow_dispatch` or edit workflow YAML, so the ADR-010 guard separates agents from the Tech Lead. Until ADR-014 is accepted, agents open PRs with the Tech Lead's account, and the Tech Lead's merge is the approval (Gate 3 decision 8). Due before any Production secret is added (Tech Lead, 2026-12-15, ADR-014: an organisation owner must allow and approve the token; until then agents use the full `orges-ci` login).

## Context
- Files to change or add:
  - GitHub settings and the agent environment (no repository file)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-064`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] The Tech Lead accepts ADR-014 by merging PR #8 (Gate 3 decision 8). The follow-up PR that applies the rule edits sets `status: accepted`.
- [ ] The `code-invention` organisation policy allows fine-grained tokens, and an organisation owner approved the agent token if the policy requires it.
- [ ] The agent credentials match ADR-014: no Actions write and no Workflows permission. They are not in the repository.
- [ ] Repository write access follows ADR-010 as amended by ADR-014.
- [ ] On every host and dev container where agents run, the restricted token is the only `orges-ci` credential: `gh auth status`, `git config --get credential.helper` and `ssh-add -l` show no other `orges-ci` credential, and VS Code git-credential and SSH-agent forwarding are off (ADR-014 precondition).
- [ ] The Claude GitHub App installation on the repository has no Workflows, no Actions write and no Administration permission (ADR-014, `claude.yml` jobs).
- [ ] Confirmation: Tech Lead records "agent credentials ready" as a comment on this item.
