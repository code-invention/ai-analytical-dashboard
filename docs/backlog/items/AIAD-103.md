---
key: AIAD-103
type: task
title: "External: OpenAI API project and key ready before the first real
  embedding run (Gate 2 decision 9)"
status: done
parent: AIAD-91
labels:
  - devops
  - risk:high
  - sprint-0
  - external
estimate: S
rank: 50
---
## Goal
An OpenAI API project and key for AIAD exist and are in the Dev and Staging `.env` before the TeamOS index task embeds real pages in Sprint 1.

Brief: [docs/tasks/AIAD-103.md](../../tasks/AIAD-103.md) · Requirements: REQ-079, REQ-021 · Sprint: 0 (before Sprint 1) · Owner: Tech Lead (external)

## Areas likely touched
- OpenAI platform (organisation settings)
- `/opt/stacks/aiad-<env>/.env`: `OPENAI_API_KEY`, `OPENAI_PROJECT_ID`, `OPENAI_BASE_URL`

## Acceptance checks
- Per Gate 2 decision 9 (Tech Lead answer, 2026-11-10) AIAD uses the standard OpenAI API; no EU project request is needed. The EU endpoint or Azure OpenAI EU stays a configuration change (ADR-005).
- The Tech Lead confirms before the first real embedding run: the project exists, the key is project-scoped, data sharing for training is off, and the model layer sends `store=false`.
- If the Tech Lead later wants EU processing, the eligibility check for `eu.api.openai.com` happens then; it does not block Sprint 1.

## Dependencies
- None.

## Log
- 2026-11-10 (planner): created
- 2026-11-11 (orges-ci): OpenAI project and key ready (Tech Lead, 2026-11-11): the AIAD project exists, the key is a project key, data sharing for training is off. The store=false check is code work in the model layer (AIAD-144).
- 2026-11-11 (orges-ci): backlog -> done
- 2026-11-11 (orchestrator): Key location: the key is in the password manager until AIAD-112 puts it into the Dev and Staging `.env`. The store=false check is a Done-when check with a payload test on AIAD-144 (PR #7 review finding 1).
- 2026-11-16: Superseded by the Tech Lead on 2026-11-16: OpenAI EU projects instead of the standard API (ADR-005 amendment). Dev and Staging EU projects exist (AIAD-112 log); Production follows in AIAD-216; AIAD-144 checks EU eligibility. The Done-when text above is kept as history.
