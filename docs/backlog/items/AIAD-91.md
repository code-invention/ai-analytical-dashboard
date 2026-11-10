---
key: AIAD-91
type: story
title: REQ-079 Keep all data and AI processing in the EU
status: backlog
parent: AIAD-12
labels:
  - devops
  - ai
  - risk:high
---
As a Management user, I want all data and AI processing to stay in the EU, so that we meet GDPR and client expectations.

**Requirement:** All environments and backups are in the EU. The OpenAI API project uses EU data residency and no training on AIAD data. No DPA is produced (Tech Lead decision, 2026-11-10, OQ-22). The model layer is provider-agnostic, so AIAD can switch to Azure OpenAI in an EU region.

**Target:** 100% of hosting, backup and AI endpoints in the EU (checked in the architecture review). Switching the provider needs configuration only, no change to the agent tools.

## Acceptance criteria
- Given the deployed configuration, when the reviewer lists every external endpoint that receives data, then each is in the EU.
- Given the model layer, when the provider setting changes from OpenAI to Azure OpenAI, then the agent tools work without code changes.

## Notes
- Requirement: REQ-079 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.
- OpenAI EU eligibility is open (OQ-09). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-079], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
