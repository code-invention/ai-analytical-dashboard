---
key: AIAD-234
type: task
title: "Tech Lead: settle the policy section 5 contract clause, the PRD
  Production VM line and the Claude Code data exception"
status: done
parent: AIAD-91
labels:
  - docs
  - risk:high
  - sprint-1
  - external
estimate: S
rank: 1449
---
## Goal
Four points for the Tech Lead, three from AIAD-107 and one from the PR #14 review: (1) `docs/ai-usage-policy.md` §5, the contract clause template, still asks for written client consent and a DPA before AI tools are used, while ADR-008 and REQ-078 say none is needed; it is a legal template. (2) `docs/prd.md` §7 Hosting says Production moves to its own VM before the first external client, while ADR-010 and Gate 2 decision 1 keep it on the shared VM unless memory is tight (architecture §14 item 7). (3) Real data that an agent may see under the per-task permission also goes to Anthropic through Claude Code; no ADR names this EU-residency exception (PR #15 review). (4) REQ-076 (WCAG 1.4.10 Reflow) against the 1280 px minimum width (PR #14 review; ADR-015).

Brief: [docs/tasks/AIAD-234.md](../../tasks/AIAD-234.md) · Sprint: 1 · Owner: Tech Lead (external)

## Areas likely touched
- `docs/ai-usage-policy.md` §5
- `docs/prd.md` §7 Hosting
- `docs/ai-usage-policy.md` §2

## Acceptance checks
- The Tech Lead decides each point and records it as a comment on this item.
- A docs PR applies the decisions.

## Dependencies
- AIAD-107

## Log
- 2026-11-11: created
- 2026-11-12 (orchestrator): Tech Lead decisions 2026-11-12: (1) no written client consent is needed for AI tools; the policy section 5 clause is changed. (2) Production stays on the shared VM (ADR-010); the PRD section 7 line is changed. (3) Claude Code (Anthropic) is named as the second EU-residency exception, next to the OpenAI API (policy section 2, ADR-008 amendment). REQ-076: the Tech Lead delegated the zoom choice; ADR-015 keeps 1280 px and records WCAG 1.4.10 Reflow as an exception.
- 2026-11-12 (orchestrator): backlog -> done
- 2026-11-12 (orchestrator, recording the Tech Lead's words in the delivery session): Tech Lead decisions: (1) no written client consent is needed for AI tools; (2) keep Production on the shared VM; (3) name Claude Code as an EU-residency exception too; (4) the zoom question is left to the orchestrator (ADR-015). The item moves to done in PR #18; the Tech Lead's merge of PR #18 confirms these decisions.
- 2026-11-12 (orchestrator): Decision 5 (Tech Lead, 2026-11-12, given in the delivery session; recorded by the orchestrator): Code Invention uses the Claude Team plan, so commercial terms apply and Anthropic does not train on inputs. Policy section 1 and the PII inventory name it (AIAD-235).
- 2026-11-12 (orchestrator): Tech Lead, 2026-11-12 (confirmed again in the delivery session; recorded by the orchestrator): no client consent of any kind is needed, not only no written consent. Policy, ADR-008 and REQ-078 use this wording (AIAD-236 PR).
