# AIAD-234: Tech Lead: settle the policy section 5 contract clause, the PRD Production VM line and the Claude Code data exception

**Story:** AIAD-91 · **Requirement IDs:** REQ-076, REQ-078, REQ-079, REQ-083 · **Labels:** docs · **Estimate:** S · **Sprint:** 1
**Risk:** risk:high — Point 3 decides whether personal data may go to a processor outside the EU.
**Depends on:** AIAD-107
**Owner:** Tech Lead (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-008 (`project/decisions/adr-008-real-data-outside-production.md`), ADR-010 (`project/decisions/adr-010-production-deploy-and-protection-on-github-free.md`), ADR-015 (`project/decisions/adr-015-wcag-reflow-exception.md`)

## Goal
AIAD-107 found three points and left them for the Tech Lead. The PR #14 review added a fourth (point 4):
1. `docs/ai-usage-policy.md` §5 (contract clause template) asks for written client consent and a DPA before AI tools are used. ADR-008 and REQ-078 say no written agreement is needed. The text is a legal template, so it may need a legal check.
2. `docs/prd.md` §7 Hosting says Production moves to its own VM before the first external client. ADR-010 and Gate 2 decision 1 keep Production on the shared VM unless the memory review shows it is tight (architecture §14 item 7).
3. Real data that an agent may see under the per-task permission (ADR-008) also goes to Anthropic through Claude Code. No ADR names this as an exception to EU residency; `docs/ai-usage-policy.md` §2 names only the OpenAI API (PR #15 review).
4. REQ-076 asks for WCAG 2.1 AA, which includes 1.4.10 Reflow (320 CSS px). OQ-24 sets a minimum width of 1280 px. The Tech Lead delegated the choice on 2026-11-12; ADR-015 records it.

## Done when
- [x] The Tech Lead decides each point and records it as a comment on this item.
- [x] A docs PR applies the decisions.
