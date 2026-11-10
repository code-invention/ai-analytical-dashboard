---
key: AIAD-90
type: story
title: REQ-078 Control real data outside production
status: backlog
parent: AIAD-12
labels:
  - data
  - devops
  - risk:high
---
As a Tech Lead, I want real data in Dev and Staging only under recorded approval and the same hardening as Production, so that we follow the data rules and the Tech Lead's decisions.

**Requirement:** Real source data in Dev and Staging needs an ADR (Architecture phase). This applies to all three tenants. EW-Tec and futurebrains need no written agreement: Code Invention already works with both companies, and they know about AIAD (Tech Lead decision, 2026-11-10). Automated tests and fixtures use synthetic data only. Real data never goes into the repository, tests, tickets, logs or AI agent prompts. Agents never see real data, so the written-consent clause in `docs/ai-usage-policy.md` section 2 does not apply. Synthetic seed data is allowed until real API access is ready.

**Target:** ADR approved before the first real sync into Dev; 0 real records in the repository and test fixtures (review checklist on every PR).

## Acceptance criteria
- Given no approved ADR, when someone configures real credentials in Dev or Staging, then the Gate 2 checklist blocks it.
- Given any pull request, when the review checklist runs, then the repository, tests and fixtures contain no real record.
- Given an AI agent prompt, ticket or log of the delivery team, when the reviewer checks it, then it contains no real source data.

## Notes
- Requirement: REQ-078 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.
- OQ-01 answered: real Code Invention data in Dev and Staging is confirmed (ADR at Gate 2), and no written agreements are needed (Tech Lead decision, 2026-11-10). The ADR records the exception to CLAUDE.md "synthetic data outside production". Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-078], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
- 2026-11-10 (product-analyst): updated for the Tech Lead's answers of 2026-11-10 (OQ-01, OQ-03, OQ-43, OQ-44)
