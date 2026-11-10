---
key: AIAD-53
type: story
title: REQ-041 Run the AI evaluation set on every deploy
status: backlog
parent: AIAD-6
labels:
  - ai
  - devops
---
As a Tech Lead, I want an automated set of about 50 evaluation questions to run on every deploy, so that I see at once when a change makes answers worse.

## Acceptance criteria
- Given a deploy to an environment, when the deploy ends, then the evaluation set runs and reports the share of correct answers.
- Given a score below 90%, when the run ends, then the result is marked as failed and the Tech Lead sees it.
- Given the evaluation results, when they are stored, then they contain no real source data.

## Notes
- Requirement: REQ-041 in docs/requirements.md (user story).
- Priority: Must. PRD reference: 4.6, 5.
- Who writes the questions and expected answers, and on which data the set runs, is open (OQ-10). Open questions: docs/open-questions.md.

## Definition of done
Tests tagged [REQ-041], docs, reviewed, deployed to Dev.

## Log
- 2026-11-09 (product-analyst): created
