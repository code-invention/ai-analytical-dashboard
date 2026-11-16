---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-008: Real source data in Dev and Staging (exception to "synthetic data outside production")

## Context
`CLAUDE.md` says "synthetic data outside production". `docs/ai-usage-policy.md` section 2 asked for written client consent before agents see real data (removed by AIAD-107 and AIAD-234). The Tech Lead decided on 2026-11-04 and 2026-11-10 (OQ-01, Gate 1): AIAD uses real data in Dev, Staging and Production for all three tenants (Code Invention first); EW-Tec and futurebrains need no written agreement; the project produces no GDPR paperwork of any kind. `project/project.yaml` already sets `client_data_allowed: true`. Requirements served: REQ-041, REQ-051, REQ-077, REQ-078, REQ-079 (amendment of 2026-11-12), REQ-080, REQ-085.

## Decision
- Dev and Staging sync real source data with the tenants' read-only service accounts, under the same never-store rules, hardening and Entra login as Production.
- Real data never goes into the repository, tests, fixtures, tickets or logs. It goes into agent prompts only where the Tech Lead permits it for one task (next bullet). Automated tests, fixtures, the CI evaluation set and E2E tests use synthetic data only (an `eval` tenant with synthetic data exists in every environment).
- By default, delivery agents and E2E test accounts have no access to real tenant data. The Tech Lead may permit an agent to see real data for one specific task. The task brief (`docs/tasks/<KEY>.md`) records the permission (date, scope, data). No client consent of any kind is needed (amendment of 2026-11-12).
- EW-Tec and futurebrains tenants hold no real data until their onboarding checklist is complete (REQ-085).
- Synthetic seed data is allowed until real API access is ready.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **Real data in all environments, agents off by default (chosen, Tech Lead)** | Same data as the existing n8n flows; realistic tests of metrics and the AI; no synthetic generator for every source | Dev and Staging need Production-level hardening; a leak in Dev exposes real data |
| Synthetic data in Dev and Staging only | Matches `CLAUDE.md` | Metric approval, management's question set and UAT need real data; large effort to fake four sources |
| Masked copy of Production in Staging | Lower exposure | Production comes later than Staging; masking breaks people matching and metrics |

## Consequences
- The PR review checklist checks for real records in code, fixtures and logs (REQ-078).
- The first real sync into Dev waits for the approval of this ADR at Gate 2.
- `docs/ai-usage-policy.md` sections 1 and 2 follow this ADR (AIAD-107, PR #15; AIAD-234).

## Amendment (Tech Lead, 2026-11-12)
- Claude Code sends what an agent reads to Anthropic, outside the EU. Real data that an agent sees under the per-task permission therefore leaves the EU. The Tech Lead accepts this as the second exception to EU residency, next to the OpenAI API (ADR-005). `docs/ai-usage-policy.md` §2 names both exceptions (AIAD-234). **Changed 2026-11-16:** the OpenAI exception is closed, because AIAD uses OpenAI EU projects (ADR-005 amendment). This Anthropic exception is now the only exception to EU residency, and `docs/ai-usage-policy.md` §2 names only this one.
- No client consent of any kind is needed for AI tools (Tech Lead, confirmed 2026-11-12). The contract clause template in `docs/ai-usage-policy.md` §5 follows this decision (AIAD-234).
