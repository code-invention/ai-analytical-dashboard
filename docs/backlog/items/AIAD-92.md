---
key: AIAD-92
type: story
title: REQ-080 Answer at least 90% of evaluation questions correctly
status: backlog
parent: AIAD-12
labels:
  - ai
---
As a Management user, I want the AI to be right in almost all cases, so that I can trust its answers.

**Requirement:** The AI answers at least 90% of the evaluation questions correctly. The set has about 50 questions and includes management's question set.

**Target:** >= 90% correct over the full evaluation set, per tenant, on every deploy to Staging.

## Acceptance criteria
- Given the evaluation set, when it runs on Staging, then at least 90% of the answers are graded correct for each tenant.

## Notes
- Requirement: REQ-080 in docs/requirements.md (non-functional).
- Priority: Must. PRD reference: 5, 10 SC6.
- Grading method and data are open (OQ-10). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-080], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
