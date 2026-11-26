# AIAD-102: External: read-only service accounts for MOCO, Jira and Notion (Code Invention); HubSpot when access exists

**Story:** AIAD-14 · **Requirement IDs:** REQ-002, REQ-003, REQ-004, REQ-005, REQ-006 · **Labels:** devops · **Estimate:** S · **Sprint:** 0 (before Sprint 1)
**Risk:** risk:high — Credentials for personal data sources.
**Depends on:** none
**Owner:** IT Operations (external item, not agent work; it stays in `backlog` until the owner confirms, then moves to `done`)
**ADRs:** ADR-007 (`project/decisions/adr-007-sync-job-queue-and-outbox.md`), ADR-009 (`project/decisions/adr-009-app-secrets-on-the-vm.md`)

## Goal
IT Operations creates dedicated read-only AIAD users or tokens per source for Code Invention, so that the first real sync in Sprint 1 can run.

## Context
- Files to change or add:
  - Source admin consoles (MOCO, Jira Cloud, Notion integration, HubSpot private app)
- Requirement text and full acceptance criteria: `docs/requirements.md` (`### REQ-002`, `### REQ-003`, `### REQ-004`, `### REQ-005`, `### REQ-006`).
- Design: `docs/architecture.md` (§2 components, §3 data model and RLS, §5 connectors and queue, §6 agent, §7 NFRs, §8 security, §12 env vars) and the ADRs above.

## Done when
- [ ] MOCO: an Account API key (Settings > Extensions > API & Webhooks) with read-only access, not the n8n admin key (Tech Lead 2026-11-26). It reads all endpoints, so the connector reads only the in-scope areas and drops never-store fields.
- [ ] Jira: not needed now. Jira is an optional connector that Code Invention does not use yet (Tech Lead 2026-11-26). When it is turned on: a service account that can read the selected projects and not TAL.
- [ ] Notion: an integration shared only with the TeamOS projects database and the in-scope pages (OQ-21).
- [ ] HubSpot: a private app token with read scopes only, when access exists (OQ-04).
- [ ] The Admin enters the credentials through the AIAD admin screen or API; nobody puts them in a ticket, chat or the repository (REQ-070).
- [ ] Confirmation: IT Operations confirms per source with a comment on this item.
