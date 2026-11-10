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

**Requirement:** Real source data in Dev and Staging needs an ADR (Architecture phase). This applies to all three tenants. EW-Tec and futurebrains need no written agreement: Code Invention already works with both companies, and they know about AIAD (Tech Lead decision, 2026-11-10). Automated tests and fixtures use synthetic data only. Real data never goes into the repository, tests, tickets or logs. By default, agents and E2E test accounts do not access real tenant data. The Tech Lead may permit an agent to see real data for a specific task, case by case; the permission is recorded on the task. For the written-consent clause in `docs/ai-usage-policy.md` section 2, the Tech Lead's per-task permission is the decision on record. Synthetic seed data is allowed until real API access is ready.

**Target:** ADR approved before the first real sync into Dev; 0 real records in the repository and test fixtures (review checklist on every PR).

## Acceptance criteria
- Given no approved ADR, when the code reviewer checks a pull request and the Tech Lead checks the Gate 2 pack, then they confirm that no real-data credentials reach Dev or Staging (review check, no automated test).
- Given any pull request, when the review checklist runs, then the repository, tests and fixtures contain no real record.
- Given an AI agent prompt, ticket or log of the delivery team, when the reviewer checks it, then it contains no real source data, unless the task records the Tech Lead's permission for that task.

## Notes
- Requirement: REQ-078 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.
- OQ-01 answered: real Code Invention data in Dev and Staging is confirmed (ADR at Gate 2), and no written agreements are needed (Tech Lead decision, 2026-11-10). The ADR records the exception to CLAUDE.md "synthetic data outside production". Open questions: docs/open-questions.md.

## Definition of done
ADR approved at Gate 2, review checks done on every pull request, docs, reviewed. The ADR criterion is a review check; it has no automated test.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
- 2026-11-10 (product-analyst): updated for the Tech Lead's answers of 2026-11-10 (OQ-01, OQ-03, OQ-43, OQ-44)
