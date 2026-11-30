---
gate: 1
status: approved       # pending | approved | rejected
prepared_by: orchestrator
prepared_at: 2026-11-09
updated_at: 2026-11-10
decided_by: Orges Avdiu
decided_at: 2026-11-10
---
# Gate 1: Scope

## Summary (3 lines max)
Discovery turned the PRD into 85 requirements (66 stories, 19 NFRs) in 12 epics and 85 backlog stories, for three tenants: Code Invention, EW-Tec and futurebrains (Tech Lead decision, 2026-11-10).
Rollout order: Code Invention first, with only the sources where real data access is available; EW-Tec and futurebrains follow (new REQ-085, AIAD-97). No requirement was dropped, but the v1 acceptance scope is narrower: Gate 4 checks Code Invention with MOCO, Jira and TeamOS (decision 9).
The Tech Lead answered decisions 1–4 on 2026-11-10 (OQ-01, OQ-03, OQ-04, OQ-22), plus OQ-43 and OQ-44. No open question blocks this gate; it waits only for the Tech Lead's approval.

## What was produced
- PRD: `docs/prd.md` sections 1, 2, 3, 6, 7, 9, 10 and Appendix A.2 updated for the three tenants, Code Invention first (dated note in the header, authorised by the Tech Lead).
- Requirements: `docs/requirements.md` (REQ-001 to REQ-085; Must 78, Should 2, Could 5), with a "Rollout order" section
- Open questions: `docs/open-questions.md` (OQ-01 to OQ-44, each with a proposed default and a "when"; answered: OQ-01, OQ-03, OQ-04 (Code Invention), OQ-22, OQ-35, OQ-43, OQ-44)
- Backlog: epics AIAD-1 to AIAD-12, stories AIAD-13 to AIAD-97 (AIAD-(12+n) = REQ-n), task AIAD-98 (trace.mjs, before Gate 2), board `docs/backlog.md`
- Traceability: `docs/traceability.md`
- Should: REQ-042, REQ-043 (4.7 AI widgets). Could: REQ-014, REQ-015 (4.2 webhooks), REQ-023 (Jira text index), REQ-044, REQ-045 (4.8 Claude, GitHub)

## Decisions needed from the Tech Lead
Blocking Gate 1, all answered by the Tech Lead on 2026-11-10:
1. **OQ-01 Real data outside production. Answered.** Real Code Invention data in Dev and Staging is confirmed; an ADR records the exception at Gate 2. EW-Tec and futurebrains need no written agreement: Code Invention already works with both companies, and they know about AIAD. Real data never goes into the repository, tests, tickets or logs. By default, agents and E2E test accounts do not access real tenant data. The Tech Lead may permit an agent to see real data for a specific task, case by case; the permission is recorded on the task. For the consent clause in `docs/ai-usage-policy.md` section 2, the Tech Lead's per-task permission is the decision on record. **Tech Lead decision (2026-11-10), GDPR:** Code Invention, EW-Tec and futurebrains collaborate and have permission to use the data. This project produces no GDPR paperwork of any kind, also with the AI provider: no named lawful basis, no DPIA and no DPA with any party. The Tech Lead owns this decision.
2. **OQ-03 UAT owner and metric approver. Answered.** The COO (Mendim Mustafa) is the UAT owner and metric approver for Code Invention. EW-Tec and futurebrains need no formal signed sign-off; their contacts are named before their onboarding (no Gate 1 block).
3. **OQ-04 Sources per tenant. Answered for Code Invention.** Code Invention has real data access now to MOCO, Jira and TeamOS. HubSpot follows when access exists. EW-Tec and futurebrains confirm their sources before their onboarding.
4. **OQ-22 Lawful basis for per-person utilization and hours. Answered.** The data may be used; the lawful basis is confirmed. No owner, date or Gate 1 condition remains. **Tech Lead decision (2026-11-10), GDPR:** Code Invention, EW-Tec and futurebrains collaborate and have permission to use the data. This project produces no GDPR paperwork of any kind, also with the AI provider: no named lawful basis, no DPIA and no DPA with any party. The Tech Lead owns this decision.

Also answered on 2026-11-10: futurebrains has its own source accounts (OQ-43); no change request and no onboarding dates for EW-Tec and futurebrains (OQ-44).

Accept as defaults now (answer later, at the listed time):
5. EW-Tec and futurebrains items are due "before onboarding" of each tenant: the named contact (OQ-03), the connected sources (OQ-04 part b), the Entra setup (OQ-11) and the excluded-pages list (OQ-21). This matches your answers. Recommendation: approve.
6. All other OQs (OQ-05 to OQ-44 except the above) proceed on their proposed defaults until answered. Recommendation: approve.
7. Proposed measurable targets that the PRD does not state (e.g. p95 for the 2 s dashboard load, ≥10 prompt-injection test cases, Capacity & Delivery dashboard content, OQ-18) are marked "proposed" in `docs/requirements.md`. Recommendation: accept as working targets.
8. **Token spend.** Token spend is tracked in tokens per phase and agent, not USD, because no cost command is available. The Tech Lead applies the 80% pause rule by judgement until a measurement exists. Recommendation: accept.
9. **v1 acceptance scope. Answered by the Tech Lead on 2026-11-10.** Gate 4 is judged on Code Invention only, with MOCO, Jira and TeamOS. The success criteria that need HubSpot (SC2, SC4) apply when HubSpot access exists. EW-Tec and futurebrains are checked at their onboarding (REQ-085). No requirement is dropped. PRD section 10 records this.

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
- Table below: copy of `docs/traceability.md` (`node scripts/trace.mjs --phase 1`). This gate pack mentions every REQ ID, so the Design column shows `gate-1` for each row. That entry is a mention in this pack, not a design element.

<!-- trace-table:start -->
| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | gate-1 | — | — | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | gate-1 | — | — | ok |
| REQ-003 | Sync MOCO hours, budgets, invoices and planned billing | gate-1 | — | — | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | gate-1 | — | — | ok |
| REQ-005 | Sync TeamOS project and client page properties | gate-1 | — | — | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | gate-1 | — | — | ok |
| REQ-007 | Backfill 24 months of history with resume | gate-1 | — | — | ok |
| REQ-008 | Poll sources hourly for incremental updates | gate-1 | — | — | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | gate-1 | — | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | gate-1 | — | — | ok |
| REQ-011 | Respect source rate limits per tenant and source | gate-1 | — | — | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | gate-1 | — | — | ok |
| REQ-013 | Show sync status and data freshness in the app | gate-1 | — | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | gate-1 | — | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | gate-1 | — | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | gate-1 | — | — | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | gate-1 | — | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | gate-1 | — | — | ok |
| REQ-019 | Expose approved metrics as read-only curated views | gate-1 | — | — | ok |
| REQ-020 | Record management approval of metric definitions | gate-1 | — | — | ok |
| REQ-021 | Index TeamOS pages for semantic search | gate-1 | — | — | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | gate-1 | — | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | gate-1 | — | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | gate-1 | — | — | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | gate-1 | — | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | gate-1 | — | — | ok |
| REQ-027 | Filter dashboards by date range and client | gate-1 | — | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | gate-1 | — | — | ok |
| REQ-029 | View the Management Overview dashboard | gate-1 | — | — | ok |
| REQ-030 | View the Client 360 page | gate-1 | — | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | gate-1 | — | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | gate-1 | — | — | ok |
| REQ-033 | Create personal dashboards and share them within management | gate-1 | — | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | gate-1 | — | — | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | gate-1 | — | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | gate-1 | — | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | gate-1 | — | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | gate-1 | — | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | gate-1 | — | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | gate-1 | — | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | gate-1 | — | — | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | gate-1 | — | — | ok |
| REQ-043 | Apply AI widgets only after user approval | gate-1 | — | — | ok |
| REQ-044 | Sync Claude usage and cost data | gate-1 | — | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | gate-1 | — | — | ok |
| REQ-046 | Upload CSV and XLSX files | gate-1 | — | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | gate-1 | — | — | ok |
| REQ-048 | Replace a dataset by uploading it again | gate-1 | — | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | gate-1 | — | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | gate-1 | — | — | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | gate-1 | — | — | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | gate-1 | — | — | ok |
| REQ-053 | Restrict the Admin role to configuration only | gate-1 | — | — | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | gate-1 | — | — | ok |
| REQ-055 | Record all AI activity in the audit log | gate-1 | — | — | ok |
| REQ-056 | Review the audit log as an Admin | gate-1 | — | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | gate-1 | — | — | ok |
| REQ-058 | View the sync overview with errors per connector | gate-1 | — | — | ok |
| REQ-059 | Track AI usage per tenant | gate-1 | — | — | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | gate-1 | — | — | ok |
| REQ-061 | Back up production daily and test restores | gate-1 | — | — | ok |
| REQ-062 | Report application health at /health | gate-1 | — | — | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | gate-1 | — | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | gate-1 | — | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | gate-1 | — | — | ok |
| REQ-066 | Isolate tenants with row-level security | gate-1 | — | — | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | gate-1 | — | — | ok |
| REQ-068 | Protect sessions and the network endpoints | gate-1 | — | — | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | gate-1 | — | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | gate-1 | — | — | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | gate-1 | — | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | gate-1 | — | — | ok |
| REQ-073 | Support 50 concurrent users | gate-1 | — | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | gate-1 | — | — | ok |
| REQ-075 | Keep data fresh within the targets | gate-1 | — | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | gate-1 | — | — | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | gate-1 | — | — | ok |
| REQ-078 | Control real data outside production | gate-1 | — | — | ok |
| REQ-079 | Keep all data and AI processing in the EU | gate-1 | — | — | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | gate-1 | — | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | gate-1 | — | — | ok |
| REQ-082 | Retain the audit log for 12 months | gate-1 | — | — | ok |
| REQ-083 | Support desktop browsers with an English interface | gate-1 | — | — | ok |
| REQ-084 | Isolate environments on the shared VM | gate-1 | — | — | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | gate-1 | — | — | ok |
<!-- trace-table:end -->

## Standards check
- [x] Industry standards (security, testing, accessibility) captured as NFRs: OWASP-relevant security, RLS tenant isolation, WCAG 2.1 AA, GDPR minimization and EU residency (REQ-066 to REQ-084)
- [x] Code-invention internal standards: conflicts with CLAUDE.md surfaced (real data outside production, secrets on the VM, production deploy trigger)
- [x] High-risk items identified (`risk:high`) and listed under risks

## Risks and open questions
- **Third tenant: accepted by the Tech Lead, no change request (OQ-44).** futurebrains adds a tenant with its own connectors, credentials and Entra groups (REQ-051, REQ-085). Code Invention goes first; EW-Tec and futurebrains onboard later by configuration only, with no fixed date (internal project). The December plan covers Code Invention.
- `risk:high` (41 REQs, labelled on the backlog items): source access and personal-data sync (REQ-002, 003, 004, 005, 006, 009, 014, 018, 046, 057), data model, search index and AI data access (REQ-016, 019, 021, 023, 037, 039, 043), per-person dashboards (REQ-029, 030, 031), login, roles, tenants and audit (REQ-050 to 056, 085), backups, alerts and production deploy (REQ-061, 063, 064), security and data NFRs (REQ-066 to 070, 077, 078, 079, 082, 084).
- GitHub Free: repo rules cannot be enforced; the VM relies on server-side controls (Gate 2).
- Single developer, December go-live (OQ-36): cut order per PRD §4 (webhooks → Claude/GitHub → AI widgets).
- The PRD changed during Discovery (commit 5c81602, and the tenant change and answers of 2026-11-10); further changes may need a requirements update.

## Cost
- Token usage so far (Discovery, `docs/metrics.md`): product-analyst (Opus) 160,411, ≈170k and ≈201k subagent tokens in three runs (≈531k); orchestrator ≈102k. Total ≈633k tokens. USD is not measured.
- The USD value is not measurable in this setup (Claude subscription, no cost command). The cap in `project/project.yaml` (`token_cap_usd: 500`, pause at 80%) cannot be checked in USD; the Orchestrator reports token totals at each gate instead.
- Estimated hosting cost: Gate 2 (own VM provided by IT Ops).

## Tech Lead notes
Approved on 2026-11-10 with decisions 1–9 as recorded above. No additional notes.

## Scope change note (2026-11-30)
This note records a scope change after the approval. It does not change the status, the signature or the approved content above.

- **Decision:** Management narrowed the MOCO sync on 2026-11-30 (input through the Tech Lead). AIAD syncs MOCO users (names, teams, roles), absences and time entries only. Employments, clients and companies, contacts, projects, tasks, planning, deals and offers, invoices, planned billing, expenses and purchases, and internal cost rates are off for now.
- **Off is the current state only.** The project needs all MOCO data later. The code of every area stays. A per-tenant MOCO area config (REQ-086) switches areas on or off; the delivery team changes it with the `aiad moco-areas` CLI. Switching an area off stops the fetch and deletes no stored record.
- **Deferred metrics:** utilization, budget burn, revenue, revenue forecast, project margin and unbilled hours. A question on data that is on hold gets the answer "no data yet".
- **MOCO contacts:** not synced and not stored. The AI agent may look them up live (REQ-039).
- **Requirements:** REQ-003 changed; REQ-086 added (AIAD-264); REQ-016, REQ-017, REQ-019, REQ-029, REQ-030, REQ-031, REQ-032 and REQ-053 partly deferred. No requirement is withdrawn or deferred in full.
- **Records:** `docs/prd.md` (change note "Management MOCO scope 2026-11-30"), `docs/requirements.md`, `docs/open-questions.md` (OQ-45 to OQ-50, answered by the Tech Lead on 2026-11-30).
- **Change request:** none. The change narrows the scope and drops no requirement (OQ-49).
