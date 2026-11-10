---
gate: 1
status: pending        # pending | approved | rejected
prepared_by: orchestrator
prepared_at: 2026-11-09
updated_at: 2026-11-10
decided_by:
decided_at:
---
# Gate 1: Scope

## Summary (3 lines max)
Discovery turned the PRD into 85 requirements (66 stories, 19 NFRs) in 12 epics and 85 backlog stories, for three tenants: Code Invention, EW-Tec and futurebrains (Tech Lead decision, 2026-11-10).
Rollout order: Code Invention first, with only the sources where real data access is available; EW-Tec and futurebrains follow (new REQ-085, AIAD-97). No requirement was dropped.
The Tech Lead answered decisions 1–4 on 2026-11-10 (OQ-01, OQ-03, OQ-04, OQ-22), plus OQ-43 and OQ-44. No open question blocks this gate; it waits only for the Tech Lead's approval.

## What was produced
- PRD: `docs/prd.md` sections 1, 2, 3, 6, 7, 9, 10 and Appendix A.2 updated for the three tenants, Code Invention first (dated note in the header, authorised by the Tech Lead).
- Requirements: `docs/requirements.md` (REQ-001 to REQ-085; Must 78, Should 2, Could 5), with a "Rollout order" section
- Open questions: `docs/open-questions.md` (OQ-01 to OQ-44, each with a proposed default and a "when"; answered: OQ-01, OQ-03, OQ-04 (Code Invention), OQ-22, OQ-35, OQ-43, OQ-44)
- Backlog: epics AIAD-1 to AIAD-12, stories AIAD-13 to AIAD-97 (AIAD-(12+n) = REQ-n), board `docs/backlog.md`
- Traceability: `docs/traceability.md`
- Should: REQ-042, REQ-043 (4.7 AI widgets). Could: REQ-014, REQ-015 (4.2 webhooks), REQ-023 (Jira text index), REQ-044, REQ-045 (4.8 Claude, GitHub)

## Decisions needed from the Tech Lead
Blocking Gate 1, all answered by the Tech Lead on 2026-11-10:
1. **OQ-01 Real data outside production. Answered.** Real Code Invention data in Dev and Staging is confirmed; an ADR records the exception at Gate 2. EW-Tec and futurebrains need no written agreement: Code Invention already works with both companies, and they know about AIAD. Real data never goes into the repository, tests, tickets, logs or AI agent prompts, so the consent clause in `docs/ai-usage-policy.md` section 2 does not apply.
2. **OQ-03 UAT owner and metric approver. Answered.** The COO (Mendim Mustafa) is the UAT owner and metric approver for Code Invention. EW-Tec and futurebrains need no formal signed sign-off; their contacts are named before their onboarding (no Gate 1 block).
3. **OQ-04 Sources per tenant. Answered for Code Invention.** Code Invention has real data access now to MOCO, Jira and TeamOS. HubSpot follows when access exists. EW-Tec and futurebrains confirm their sources before their onboarding.
4. **OQ-22 Lawful basis for per-person utilization and hours. Answered.** The data may be used; the lawful basis is confirmed. No owner, date or Gate 1 condition remains.

Also answered on 2026-11-10: futurebrains has its own source accounts (OQ-43); no change request and no onboarding dates for EW-Tec and futurebrains (OQ-44).

Accept as defaults now (answer later, at the listed time):
5. EW-Tec and futurebrains items are due "before onboarding" of each tenant: the named contact (OQ-03), the connected sources (OQ-04 part b), the Entra setup (OQ-11) and the excluded-pages list (OQ-21). This matches your answers. Recommendation: approve.
6. All other OQs (OQ-05 to OQ-44 except the above) proceed on their proposed defaults until answered. Recommendation: approve.
7. Proposed measurable targets that the PRD does not state (e.g. p95 for the 2 s dashboard load, ≥10 prompt-injection test cases, Capacity & Delivery dashboard content, OQ-18) are marked "proposed" in `docs/requirements.md`. Recommendation: accept as working targets.

For Gate 2 (no action at Gate 1):
- **Production protection on GitHub Free (OQ-30):** no branch protection, CODEOWNERS enforcement or required reviewers on private repos. Proposed: (A) actor guard in the production deploy workflow so only `orges-ci` can start it; (D) separate production VM before go-live; plus the PRD's server-side controls (forced-command deploy keys, IT Ops owns `compose.yaml`/`.env`). CODEOWNERS for IT Ops is not enforced on Free.
- **Production deploy trigger (OQ-40):** the revised PRD proposes `deploy.yml` deploying on every push to `main`; CLAUDE.md requires a manual, gated `deploy-prod` after Gate 4. Recommendation: manual only (the PRD allows `workflow_dispatch`).
- **Dev and Staging from Sprint 1 (OQ-41):** the revised PRD adds them "when the team needs them"; the Dev-on-merge / Staging-daily flow and `/qa` need them from Sprint 1.
- **SSH open to the internet for the deploy user (OQ-42):** accept with key-only, forced command, banning; review in the endpoint security review.
- **ADR: real data outside production (OQ-01)** — exception to CLAUDE.md "synthetic data outside production".
- **ADR: app secrets in `/opt/stacks/aiad-<env>/.env` on the VM (OQ-02)** — exception to "secrets only in GitHub/Azure". Deploy secrets `AIAD_DEPLOY_KEY`, `AIAD_HOST`, `AIAD_KNOWN_HOSTS` stay in GitHub.
- **EW-Tec and futurebrains Entra setup (OQ-11):** same directory or guest accounts; IT Ops creates the groups for both.
- **IT Ops deliverables:** `deploy/compose.yaml` and `deploy/.env.example` (env var names) come after Gate 2.
- **Staging schedule (OQ-32):** PRD says daily; `promote-staging.yml` cron is Mon–Fri. Small open point.
- **OpenAI EU eligibility (OQ-09):** confirm before Sprint 2; fallback Azure OpenAI EU.

Before Sprint 1 (Gate 3):
- **GitHub bot account for agent PRs (OQ-31):** needed, because you cannot approve PRs opened from your own account.

## Traceability (/analyze)
- Phase checked: 1; requirements: 85; with gaps: 0 (full table: `docs/traceability.md`)
- Gaps: none. At phase 1 only IDs are required; design, tasks and tests follow at Gates 2–4. No references to unknown REQ IDs.

## Standards check
- [x] Industry standards (security, testing, accessibility) captured as NFRs: OWASP-relevant security, RLS tenant isolation, WCAG 2.1 AA, GDPR minimization and EU residency (REQ-066 to REQ-084)
- [x] Code-invention internal standards: conflicts with CLAUDE.md surfaced (real data outside production, secrets on the VM, production deploy trigger)
- [x] High-risk items identified (`risk:high`) and listed under risks

## Risks and open questions
- **Third tenant: accepted by the Tech Lead, no change request (OQ-44).** futurebrains adds a tenant with its own connectors, credentials and Entra groups (REQ-051, REQ-085). Code Invention goes first; EW-Tec and futurebrains onboard later by configuration only, with no fixed date (internal project). The December plan covers Code Invention.
- `risk:high` (35 REQs, labelled on the backlog items): source access and personal-data sync (REQ-002, 003, 005, 006, 009, 014, 018, 046, 057), data model and AI data access (REQ-016, 019, 037, 039, 043), login, roles, tenants and audit (REQ-050 to 056, 085), backups, alerts and production deploy (REQ-061, 063, 064), security and data NFRs (REQ-066 to 070, 077, 078, 079, 082, 084).
- GitHub Free: repo rules cannot be enforced; the VM relies on server-side controls (Gate 2).
- Single developer, December go-live (OQ-36): cut order per PRD §4 (webhooks → Claude/GitHub → AI widgets).
- The PRD changed during Discovery (commit 5c81602, and the tenant change and answers of 2026-11-10); further changes may need a requirements update.

## Cost
- Token usage so far: 160,411 subagent tokens for the first Discovery pass (product-analyst, Opus); Orchestrator and the two 2026-11-10 updates: token counts to be recorded by the Orchestrator in `docs/metrics.md`.
- The USD value is not measurable in this setup (Claude subscription, no cost command). The cap in `project/project.yaml` (`token_cap_usd: 500`, pause at 80%) cannot be checked in USD; the Orchestrator reports token totals at each gate instead.
- Estimated hosting cost: Gate 2 (own VM provided by IT Ops).

## Tech Lead notes
