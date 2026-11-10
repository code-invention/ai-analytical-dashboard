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
Proposal: the EW-Tec and futurebrains parts of OQ-01, OQ-03 and OQ-04 move to "before onboarding". Then only the Code Invention parts block this gate (decisions 1–4).

## What was produced
- PRD: `docs/prd.md` sections 1, 2, 3, 10 and Appendix A.2 updated for the three tenants (dated note in the header). Sections 6, 7 and 9 still name two companies (see Risks).
- Requirements: `docs/requirements.md` (REQ-001 to REQ-085; Must 78, Should 2, Could 5), with a "Rollout order" section
- Open questions: `docs/open-questions.md` (OQ-01 to OQ-44, each with a proposed default and a "when"; OQ-35 answered, OQ-22 confirmed, OQ-43 and OQ-44 new)
- Backlog: epics AIAD-1 to AIAD-12, stories AIAD-13 to AIAD-97 (AIAD-(12+n) = REQ-n), board `docs/backlog.md`
- Traceability: `docs/traceability.md`
- Should: REQ-042, REQ-043 (4.7 AI widgets). Could: REQ-014, REQ-015 (4.2 webhooks), REQ-023 (Jira text index), REQ-044, REQ-045 (4.8 Claude, GitHub)

## Decisions needed from the Tech Lead
Blocking Gate 1 (with the rollout proposal, only the Code Invention parts block; the EW-Tec and futurebrains parts move to "before onboarding" of each tenant, REQ-085):
1. **OQ-01 Real data outside production / written agreements of EW-Tec and futurebrains.** For Gate 1: confirm that real Code Invention data in Dev and Staging stays your decision of 2026-11-04 (ADR at Gate 2). Proposal: EW-Tec data and futurebrains data reach Dev/Staging only after each company's written agreement is on file (`docs/ai-usage-policy.md`); this is checked before each onboarding, not at Gate 1. Until then, those tenants use synthetic data or no data.
2. **OQ-03 UAT owner, metric approver and sign-off person for EW-Tec and for futurebrains.** For Gate 1: confirm the COO (Mendim Mustafa) for Code Invention (PRD §2). Proposal: name one contact per company before its onboarding. The COO cannot see EW-Tec or futurebrains data (tenant isolation). The futurebrains Admin and Management users are also open.
3. **OQ-04 Which sources each tenant connects.** For Gate 1: confirm which Code Invention sources have real data access for the first rollout. Recommendation: MOCO, Jira and TeamOS (the n8n workflows already use them); HubSpot when the private app token exists. Proposal: EW-Tec and futurebrains confirm per source before their onboarding; missing sources come through uploads (4.9), and SC2 is adjusted per tenant.
4. **OQ-22 Lawful basis for per-person utilization and hours: confirmed 2026-11-10.** You confirmed that the legal basis will be checked. Owner and date are still open. Condition: the check covers all three tenants and is done before the first real sync of personal data (Code Invention, Sprint 1). Recommendation: write the owner and date in the notes below; if not known yet, approve Gate 1 with this condition.

Accept as defaults now (answer later, at the listed time):
5. Accept the rollout proposal above: EW-Tec and futurebrains answers are due "before onboarding" (OQ-01, OQ-03, OQ-04, plus Entra setup OQ-11 and the excluded-pages list OQ-21). Recommendation: approve.
6. All other OQs (OQ-05 to OQ-44 except the above) proceed on their proposed defaults until answered. Recommendation: approve.
7. Proposed measurable targets that the PRD does not state (e.g. p95 for the 2 s dashboard load, ≥10 prompt-injection test cases, Capacity & Delivery dashboard content, OQ-18) are marked "proposed" in `docs/requirements.md`. Recommendation: accept as working targets.

For Gate 2 (no action at Gate 1):
- **futurebrains source accounts (OQ-43):** own accounts or shared with Code Invention? Shared accounts need a per-record tenant split in the connectors.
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
- **Dates for the EW-Tec and futurebrains onboarding (OQ-44).**

## Traceability (/analyze)
- Phase checked: 1; requirements: 85; with gaps: 0 (full table: `docs/traceability.md`)
- Gaps: none. At phase 1 only IDs are required; design, tasks and tests follow at Gates 2–4. No references to unknown REQ IDs.

## Standards check
- [x] Industry standards (security, testing, accessibility) captured as NFRs: OWASP-relevant security, RLS tenant isolation, WCAG 2.1 AA, GDPR minimization and EU residency (REQ-066 to REQ-084)
- [x] Code-invention internal standards: conflicts with CLAUDE.md surfaced (real data outside production, secrets on the VM, production deploy trigger)
- [x] High-risk items identified (`risk:high`) and listed under risks

## Risks and open questions
- **Third tenant adds scope to a single-developer December plan.** futurebrains adds a tenant with its own connectors, credentials, Entra groups, UAT, metric approval and isolation tests (REQ-051, REQ-085). It can push the December go-live. It may need a change request under PRD §9, which the Team Lead (Xhelal Jashari) and the lead developer approve before work starts (OQ-44). Mitigation: Code Invention first; EW-Tec and futurebrains onboard later by configuration only (REQ-085); cut order per PRD §4 unchanged.
- **PRD sections 6, 7 and 9 still name two companies** (source accounts per company, API access "for both companies", Sprint 1 "tenants for Code Invention and EW-Tec", Sprint 3 "validation with EW-Tec's data"). They were outside the authorised edit. Recommendation: update them with the change request.
- `risk:high` (35 REQs, labelled on the backlog items): source access and personal-data sync (REQ-002, 003, 005, 006, 009, 014, 018, 046, 057), data model and AI data access (REQ-016, 019, 037, 039, 043), login, roles, tenants and audit (REQ-050 to 056, 085), backups, alerts and production deploy (REQ-061, 063, 064), security and data NFRs (REQ-066 to 070, 077, 078, 079, 082, 084).
- GitHub Free: repo rules cannot be enforced; the VM relies on server-side controls (Gate 2).
- Single developer, December go-live (OQ-36): cut order per PRD §4 (webhooks → Claude/GitHub → AI widgets).
- The PRD changed during Discovery (commit 5c81602, and the tenant change of 2026-11-10); further changes may need a requirements update.

## Cost
- Token usage so far: 160,411 subagent tokens for the first Discovery pass (product-analyst, Opus); Orchestrator and the 2026-11-10 tenant update: token counts to be recorded by the Orchestrator in `docs/metrics.md`.
- The USD value is not measurable in this setup (Claude subscription, no cost command). The cap in `project/project.yaml` (`token_cap_usd: 500`, pause at 80%) cannot be checked in USD; the Orchestrator reports token totals at each gate instead.
- Estimated hosting cost: Gate 2 (own VM provided by IT Ops).

## Tech Lead notes
