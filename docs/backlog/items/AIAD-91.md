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
As a Management user, I want our data stored in the EU and the AI provider switchable, so that AI processing stays in the EU and we can change the provider by configuration.

**Requirement:** All environments and backups are in the EU. AI calls use OpenAI EU projects (data and inference residency Europe) through the EU endpoint, with no training on AIAD data. This applies to every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). (Tech Lead decision, 2026-11-16, ADR-005 amendment; it replaces the Gate 2 decision of 2026-11-10, OQ-09, for the standard OpenAI API.) Only models and endpoints that OpenAI lists as eligible for EU residency are used. No DPA is produced (Tech Lead decision, 2026-11-10, OQ-22). The model layer is provider-agnostic, so AIAD can switch to Azure OpenAI in an EU region (the fallback) by configuration.

**Target:** 100% of hosting, backup and AI provider endpoints in the EU (checked in the architecture review). Switching the provider needs configuration only, no change to the agent tools.

## Acceptance criteria
- Given the deployed configuration, when the reviewer lists every hosting, backup and AI provider endpoint, then each is in the EU (with `AI_PROVIDER=openai`, `OPENAI_BASE_URL` is `https://eu.api.openai.com/v1`; with `AI_PROVIDER=azure_openai`, `AZURE_OPENAI_ENDPOINT` is in an EU region).
- Given the model layer, when the provider setting changes from OpenAI to Azure OpenAI, then the agent tools work without code changes.

## Notes
- Requirement: REQ-079 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 7.
- Gate 2 (2026-11-10): standard OpenAI API, no EU project (OQ-09). **Changed 2026-11-16 (Tech Lead):** OpenAI EU projects in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216) (ADR-005 amendment). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-079], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
