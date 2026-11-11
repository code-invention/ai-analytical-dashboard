# AIAD-103: External: OpenAI API project and key ready before the first real embedding run (Gate 2 decision 9)

**Story:** AIAD-91 · **Requirement IDs:** REQ-079, REQ-021 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Personal data leaves the EU to the AI provider (ADR-005 exception).
**Depends on:** none
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-005 (`project/decisions/adr-005-ai-provider-and-model-layer.md`)

## Goal
An OpenAI API project and key for AIAD exist and are in the Dev and Staging `.env` before the TeamOS index task embeds real pages in Sprint 1.

## Context
- Files to change or add:
  - OpenAI platform (organisation settings)
  - `/opt/stacks/aiad-<env>/.env`: `OPENAI_API_KEY`, `OPENAI_PROJECT_ID`, `OPENAI_BASE_URL`
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-079`, `### REQ-021`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] Per Gate 2 decision 9 (Tech Lead answer, 2026-11-10) AIAD uses the standard OpenAI API; no EU project request is needed. The EU endpoint or Azure OpenAI EU stays a configuration change (ADR-005).
- [ ] The Tech Lead confirms before the first real embedding run: the project exists, the key is project-scoped, data sharing for training is off, and the model layer sends `store=false`.
- [ ] If the Tech Lead later wants EU processing, the eligibility check for `eu.api.openai.com` happens then; it does not block Sprint 1.
- [ ] Confirmation: Tech Lead records the confirmation as a comment on this item.
