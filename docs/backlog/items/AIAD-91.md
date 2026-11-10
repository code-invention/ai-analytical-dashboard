---
key: AIAD-91
type: story
title: REQ-079 Store data in the EU and keep the AI provider switchable
status: backlog
parent: AIAD-12
labels:
  - devops
  - ai
  - risk:high
---
As a Management user, I want our data stored in the EU and the AI provider switchable, so that we can move AI processing to the EU later by configuration.

**Requirement:** All environments and backups are in the EU. AI calls use the standard OpenAI API with no training on AIAD data (Tech Lead decision at Gate 2, 2026-11-10, OQ-09). No DPA is produced (Tech Lead decision, 2026-11-10, OQ-22). The model layer is provider-agnostic, so AIAD can switch to the OpenAI EU endpoint or Azure OpenAI in an EU region by configuration.

**Target:** 100% of hosting and backup endpoints in the EU (checked in the architecture review). Switching the provider needs configuration only, no change to the agent tools.

## Acceptance criteria
- Given the deployed configuration, when the reviewer lists every hosting and backup endpoint, then each is in the EU.
- Given the model layer, when the provider setting changes from OpenAI to Azure OpenAI, then the agent tools work without code changes.

## Notes
- Requirement: REQ-079 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.
- Standard OpenAI API, no EU project (OQ-09, Gate 2). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-079], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
