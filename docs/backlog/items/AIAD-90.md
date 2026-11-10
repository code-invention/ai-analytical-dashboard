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
As a Tech Lead, I want real data in Dev and Staging only under recorded approval and the same hardening as Production, so that we follow the data rules and the client agreements.

**Requirement:** Real source data in Dev and Staging needs an ADR (Architecture phase). For EW-Tec data, EW-Tec's written agreement must be on file first. For futurebrains data, the written agreement of futurebrains must be on file first. Automated tests and fixtures use synthetic data only. Real data never goes into the repository, tickets, logs or AI agent prompts. Synthetic seed data is allowed until real API access is ready.

**Target:** ADR approved before the first real sync into Dev; written agreement on file before the first EW-Tec or futurebrains sync into Dev or Staging (one agreement per company); 0 real records in the repository and test fixtures (review checklist on every PR).

## Acceptance criteria
- Given no approved ADR, when someone configures real credentials in Dev or Staging, then the Gate 2 checklist blocks it.
- Given no EW-Tec written agreement on file, when the EW-Tec tenant is set up in Dev or Staging, then it uses synthetic data or no data.
- Given no futurebrains written agreement on file, when the futurebrains tenant is set up in Dev or Staging, then it uses synthetic data or no data.

## Notes
- Requirement: REQ-078 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5.
- Conflict between PRD section 5 and CLAUDE.md and the AI usage policy (OQ-01). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-078], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
- 2026-11-10 (product-analyst): updated for the Tech Lead's decisions of 2026-11-10 (three tenants, rollout order)
