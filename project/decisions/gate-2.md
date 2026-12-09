---
gate: 2
status: approved       # pending | approved | rejected
prepared_by: orchestrator
prepared_at: 2026-11-10
decided_by: Orges Avdiu
decided_at: 2026-11-10
---
# Gate 2: Architecture

## Summary (3 lines max)
The architecture records the stack and hosting that PRD section 7 fixes, in 13 proposed ADRs, and maps all 85 requirements to a component, API or ADR (0 design gaps).
It proposes answers to every Gate 2 item from Gate 1: manual Production deploy with an actor guard on the shared VM, Dev and Staging from Sprint 1, the `.env` and real-data exceptions, and defaults for 19 open questions.
Runtime AI cost: about USD 65–200 per month for v1 (Code Invention only). Hosting cash cost: about €4–12 per month. The Tech Lead answered decisions 1–14 on 2026-11-10 (see each item); `/gate 2` records the approval.

## What was produced
- Architecture: `docs/architecture.md` (diagrams, components, data model with tenants and RLS, API, connector contract and job queue, AI agent, NFR approach, security model, PII inventory, deployment and CI/CD, provisional env var names (§12), Gate 2 OQ defaults (§13), PRD inconsistencies and risks (§14, 22 items), cost (§15), requirement mapping (§16))
- API skeleton: `docs/api/openapi.yaml` (OpenAPI 3.1)
- ADRs (all `status: proposed`) in `project/decisions/`:
  ADR-001 application stack; ADR-002 hosting and environment isolation; ADR-003 data store and multi-tenancy (RLS); ADR-004 Entra ID BFF and roles per tenant; ADR-005 OpenAI API behind a provider-agnostic model layer; ADR-006 LangGraph agent with read-only AI role; ADR-007 connector contract, Postgres job queue and outbox (no dlt in v1); ADR-008 real data in Dev and Staging; ADR-009 app secrets on the VM; ADR-010 manual Production deploy and protection on GitHub Free; ADR-011 environments and deploy flow; ADR-012 widget spec and charting; ADR-013 AI evaluation on deploy
- `stack:` in `project/project.yaml` is filled (validates).
- Task AIAD-98 (trace.mjs skips gate packs) is merged on `development` (PR #4) and merged into this branch.

## Decisions needed from the Tech Lead
1. **Production protection on GitHub Free (OQ-30, ADR-010).** (A) An actor guard in `deploy-prod.yml`: the job runs only if the actor is `orges-ci`, the ref is `main`, the SHA is on `main` and `gate-4.md` is approved. (D) A separate Production VM (Ubuntu 24.04) before go-live. Also forced-command keys, IT Ops owns `compose.yaml`/`.env`, write access only for you and the bot, and you review workflow and deploy changes by hand. Residual risk: anyone with write access can change the guard or read the Production deploy key in a workflow; the forced command limits this to "deploy an image tag". Recommendation: approve A + D and accept the residual risk. **Tech Lead answer (2026-11-10):** A without D. Production stays on the existing shared VM with its own deploy user, key and a fixed memory reservation. IT Ops reviews memory after the first Sprint 1 backfill; if memory is tight, Production moves to its own VM before go-live. The shared-host risk is accepted (ADR-010).
2. **Production deploy trigger (OQ-40).** Manual only, `workflow_dispatch` with a SHA, after Gate 4. Pushes to `main` never deploy Production. This replaces IT Ops' `deploy.yml` auto-deploy on push to `main`. Recommendation: approve; tell IT Ops.
3. **Dev and Staging from Sprint 1 (OQ-41, ADR-011).** Dev and Staging are ready before Sprint 1; Production is set up on the shared VM before Gate 4. Recommendation: approve; IT Ops needs to create both stacks and deploy keys before Sprint 1.
4. **SSH open to the internet for the deploy user (OQ-42).** Deploy user only, `restrict,command=` key per environment, `AllowUsers`, no password, no PTY or forwarding, fail2ban; checked in the security review. Recommendation: accept.
5. **ADR-008: real data outside Production (OQ-01).** Exception to the CLAUDE.md rule "synthetic data outside production". Real Code Invention data in Dev and Staging; agents see real data only with your per-task permission, recorded on the task; tests, fixtures and the evaluation `eval` tenant use synthetic data only. Recommendation: approve.
6. **ADR-009: app secrets in `/opt/stacks/aiad-<env>/.env` (OQ-02).** Exception to "secrets only in GitHub/Azure". File mode 600; source credentials AES-256-GCM encrypted in the database. GitHub Free has no environment secrets, so the deploy keys are repository secrets with per-environment names: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING`, `AIAD_DEPLOY_KEY_PROD`, plus `AIAD_HOST`, `AIAD_KNOWN_HOSTS` (the PRD names one `AIAD_DEPLOY_KEY`). Recommendation: approve; tell IT Ops about the key names.
7. **EW-Tec and futurebrains Entra setup (OQ-11).** B2B guest accounts in the Code Invention directory, one app registration, IT Ops creates "AIAD Management/Admin – <tenant>" groups. Due before each onboarding. Recommendation: approve as default.
8. **Staging schedule (OQ-32).** Monday to Friday 05:00 UTC from `main`, plus manual runs; skip if the SHA did not change. Recommendation: approve (PRD wording "daily" becomes "every working day").
9. **OpenAI EU eligibility (OQ-09, ADR-005).** EU residency needs an approved new API project (`eu.api.openai.com`) and costs a 10% uplift on newer models. The architect moves the deadline earlier: confirm before the first real embedding run in Sprint 1, not before Sprint 2. Fallback: Azure OpenAI EU. Recommendation: you request the EU project now. **Tech Lead answer (2026-11-10):** use the standard OpenAI API now, with no EU project request. The EU endpoint or Azure OpenAI EU stays a configuration change. REQ-079 and ADR-005 are updated (hosting and backups stay in the EU). **Changed by the Tech Lead on 2026-11-16:** OpenAI EU projects; see the ADR-005 amendment (recorded by the Orchestrator).
10. **Deliverables for IT Ops.** `deploy/compose.yaml` and `deploy/.env.example` become a Sprint 1 devops task (`risk:high`, infrastructure), built from the provisional env var list in `docs/architecture.md` §12. Recommendation: approve; send §12 to IT Ops now as a preview.
11. **No dlt in v1 (ADR-007).** The PRD marks dlt "proposed". Its schema evolution could store never-store fields, and its tables have no `tenant_id`. Allowlisted raw writes instead. Recommendation: approve.
12. **Defaults for the other Gate 2 open questions** (`docs/architecture.md` §13): OQ-05 audit text for Management only; OQ-10 two-part evaluation (ADR-013); OQ-14 max 50% of source quota, backfills outside 08:00–18:00; OQ-15 chat kept 12 months, live results not stored; OQ-20 performance test on the Production stack with synthetic data; OQ-23 one active tenant per session; OQ-27 email alerts to IT Ops; OQ-33 upload originals deleted after mapping or 7 days; OQ-34 rolling 24 months plus current year, leaving tenant deleted within 30 days; OQ-37 sessions 8 h absolute, 60 min idle; OQ-38 IT Ops does the endpoint security review. Recommendation: accept as working defaults; OQ-38 and OQ-27 need IT Ops' agreement.
13. **Document updates that conflict with your decisions** (`docs/architecture.md` §14 items 1–3, 10, 11). `docs/ai-usage-policy.md` §1 still says OpenAI "with … a DPA", §2 says written consent and `client_data_allowed: false`, §3 says secrets only in GitHub/Azure. PRD §7 still has the auto-deploy `deploy.yml`, branch protection, Dev/Staging "when needed" and one deploy key; PRD §7/§9 still require a change request. The PRD still names an EU AI provider at `docs/prd.md` lines 262, 288, 373, 400, 416 and 444 (PRD §5 and §7, the risk table and the diagram). Recommendation: authorise one docs task after Gate 2 that aligns these files with ADR-005, 008, 009, 010 and 011.
14. **Token cap.** The cap is USD 500, which the team cannot measure. The remaining-phase estimate is 32–60M tokens (central ≈45M). Recommendation: set a token cap per phase in tokens, so the 80% pause rule becomes measurable. **Tech Lead answer (2026-11-10):** accept these caps (the upper estimate per phase):

   | Phase | Cap | Pause at 80% |
   | --- | --- | --- |
   | 3 Planning | 2M | 1.6M |
   | 4 Build, per sprint (3 sprints) | 17M | 13.6M |
   | 5 QA and release | 6.5M | 5.2M |
   | **Remaining phases** | **≈ 60M** | |

   The Orchestrator reports actual tokens per phase in `docs/metrics.md` and pauses at 80% of a phase cap. `token_cap_usd` stays in `project.yaml` only because the schema requires it.

Decisions 2–8 and 10–13: the Tech Lead accepts the recommendations (2026-11-10).

## Traceability (/analyze)
- Phase checked: 2; requirements: 85; with gaps: 0 (full table: `docs/traceability.md`). No references to unknown requirement IDs.
- Gaps: none. Design means `docs/architecture.md` or an ADR; tasks and tests follow at Gates 3 and 4.
- How it ran: `trace.mjs` with the AIAD-98 fix (merged on `development` in PR #4 and merged into this branch). Gate packs (`gate-*.md`) do not count as design. The table is regenerated on this branch. The Design column therefore shows no `gate-1` or `gate-2` entries. The unfixed script also gives 0 gaps, because `docs/architecture.md` §16 maps every REQ.

<!-- trace-table:start -->
| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | adr-001-application-stack, adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | adr-009-app-secrets-on-the-vm, architecture | — | — | ok |
| REQ-003 | Sync MOCO hours, budgets, invoices and planned billing | architecture | — | — | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | architecture | — | — | ok |
| REQ-005 | Sync TeamOS project and client page properties | architecture | — | — | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | architecture | — | — | ok |
| REQ-007 | Backfill 24 months of history with resume | architecture | — | — | ok |
| REQ-008 | Poll sources hourly for incremental updates | architecture | — | — | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | architecture | — | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | architecture | — | — | ok |
| REQ-011 | Respect source rate limits per tenant and source | architecture | — | — | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | architecture | — | — | ok |
| REQ-013 | Show sync status and data freshness in the app | architecture | — | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | architecture | — | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | architecture | — | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | architecture | — | — | ok |
| REQ-019 | Expose approved metrics as read-only curated views | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-020 | Record management approval of metric definitions | architecture | — | — | ok |
| REQ-021 | Index TeamOS pages for semantic search | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | architecture | — | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | architecture | — | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | adr-001-application-stack, architecture | — | — | ok |
| REQ-027 | Filter dashboards by date range and client | architecture | — | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | adr-001-application-stack, architecture | — | — | ok |
| REQ-029 | View the Management Overview dashboard | architecture | — | — | ok |
| REQ-030 | View the Client 360 page | architecture | — | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | architecture | — | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | architecture | — | — | ok |
| REQ-033 | Create personal dashboards and share them within management | architecture | — | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | adr-001-application-stack, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | architecture | — | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | adr-001-application-stack, adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | architecture | — | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | adr-001-application-stack, architecture | — | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | — | — | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-043 | Apply AI widgets only after user approval | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-044 | Sync Claude usage and cost data | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-046 | Upload CSV and XLSX files | architecture | — | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-048 | Replace a dataset by uploading it again | architecture | — | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | adr-001-application-stack, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | adr-004-authentication-and-authorization, adr-008-real-data-outside-production, architecture | — | — | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-053 | Restrict the Admin role to configuration only | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | — | — | ok |
| REQ-055 | Record all AI activity in the audit log | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-056 | Review the audit log as an Admin | architecture | — | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | architecture | — | — | ok |
| REQ-058 | View the sync overview with errors per connector | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-059 | Track AI usage per tenant | adr-005-ai-provider-and-model-layer, architecture | — | — | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-061 | Back up production daily and test restores | architecture | — | — | ok |
| REQ-062 | Report application health at /health | adr-002-hosting-and-environment-isolation, adr-011-environments-and-deploy-flow, architecture | — | — | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | adr-002-hosting-and-environment-isolation, adr-010-production-deploy-and-protection-on-github-free, adr-011-environments-and-deploy-flow +1 | — | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | architecture | — | — | ok |
| REQ-066 | Isolate tenants with row-level security | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | adr-003-data-store-and-multi-tenancy, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-068 | Protect sessions and the network endpoints | adr-002-hosting-and-environment-isolation, adr-004-authentication-and-authorization, adr-010-production-deploy-and-protection-on-github-free +1 | — | — | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | adr-009-app-secrets-on-the-vm, architecture | — | — | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-073 | Support 50 concurrent users | architecture | — | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | adr-002-hosting-and-environment-isolation, architecture | — | — | ok |
| REQ-075 | Keep data fresh within the targets | adr-007-sync-job-queue-and-outbox, architecture | — | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | — | — | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | adr-003-data-store-and-multi-tenancy, adr-007-sync-job-queue-and-outbox, adr-008-real-data-outside-production +1 | — | — | ok |
| REQ-078 | Control real data outside production | adr-008-real-data-outside-production, adr-013-ai-evaluation-on-deploy, architecture | — | — | ok |
| REQ-079 | Store data in the EU and keep the AI provider switchable | adr-002-hosting-and-environment-isolation, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | — | — | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | — | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | — | — | ok |
| REQ-082 | Retain the audit log for 12 months | adr-003-data-store-and-multi-tenancy, architecture | — | — | ok |
| REQ-083 | Support desktop browsers with an English interface | adr-001-application-stack, architecture | — | — | ok |
| REQ-084 | Isolate environments on the shared VM | adr-002-hosting-and-environment-isolation, adr-009-app-secrets-on-the-vm, adr-010-production-deploy-and-protection-on-github-free +2 | — | — | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, adr-007-sync-job-queue-and-outbox +2 | — | — | ok |
<!-- trace-table:end -->

## Standards check
- [x] Industry standards: OWASP Top 10 in the security model (§8), RLS isolation tests (§3.4), WCAG 2.1 AA approach (§7), data stored in the EU and a switchable AI provider (REQ-079); AI processing outside the EU is the ADR-005 exception. **Changed by the Tech Lead on 2026-11-16:** OpenAI EU projects; see the ADR-005 amendment (recorded by the Orchestrator). AI processing now stays in the EU, and the exception is closed.
- [x] Code-invention internal standards: stack within the allowed list (ADR-001); SBOM and licence checks in CI (§11); exceptions to CLAUDE.md recorded as ADRs (ADR-005, ADR-008, ADR-009, ADR-010; the ADR-005 exception is closed on 2026-11-16 by the ADR-005 amendment)
- [x] High-risk items identified: infrastructure and deploy (ADR-002, 009, 010, 011), auth (ADR-004), personal data and AI data access (ADR-003, 006, 007, 008)

## Risks and open questions
- **Shared VM memory** (§14 item 7): limits add up to about 14.3 of 16 GB, with backfills and embeddings on top. Production gets a fixed memory reservation; IT Ops reviews sizing after the first Sprint 1 backfill and moves Production to its own VM before go-live if needed.
- **Dev and Staging are VPN-only**: GitHub-hosted runners cannot reach their URLs, so the health check and evaluation run on the VM inside the deploy script (ADR-011).
- **Template workflows** `deploy-dev.yml` and `promote-staging.yml` use Portainer and fail for `host: dedicated`; the devops-engineer rewrites them in Sprint 1.
- **GitHub Free Actions minutes** (2,000 per month, spending limit USD 0): workflows stop when minutes run out. Expected use 2,000–4,000 per month during build.
- **Ubuntu 22.04** standard support ends April 2027, about four months after go-live.
- **Performance targets** (REQ-071, REQ-073) need a Production-sized stack; tests run there before go-live.
- Before Gate 3: GitHub bot account for agent PRs (OQ-31).

## Cost
- **Hosting (cash, per month):** Dev €0, Staging €0, Production €4–12 (EU off-site backups); add €15–40 only if the Sprint 1 memory review moves Production to a rented VM. Notional server share: €5–15 Dev/Staging, €10–30 Production. GitHub Actions overage up to about USD 15 per month.
- **Product runtime AI (OpenAI, per month, prices of 2026-11-10):** v1 Code Invention only: ≈USD 200 (mid-tier model) or ≈USD 65 (small model). All three tenants: ≈USD 330 or ≈USD 105. The evaluation runs are about half of this. **Changed by the Tech Lead on 2026-11-16:** OpenAI EU projects; see the ADR-005 amendment (recorded by the Orchestrator). The EU projects add 10% to chat and evaluation calls on models released on or after 2026-03-05: v1 ≈USD 220 or ≈USD 70; all three tenants ≈USD 360 or ≈USD 115 (`docs/architecture.md` §15.2). One-time index backfill under USD 10 per tenant. Suggested starting caps: USD 150 (Code Invention), USD 100 (EW-Tec, futurebrains).
- **Delivery-agent tokens so far:** Discovery ≈633k; Architecture ≈655k (solution-architect ≈371k incl. the PR #5 review rounds, devops-engineer 54,722 for AIAD-98, orchestrator ≈230k). Total ≈1.3M tokens (`docs/metrics.md`). USD is not measured; token caps per phase in decision 14.
- **Estimate for the remaining phases:** Planning 1.3–2.0M; build 27–51M for 3 sprints; QA and release 3.6–6.4M; total 32–60M tokens (`docs/architecture.md` §15.3).

## Tech Lead notes
- Gate-pack PRs are exempt from the `<type>/<KEY>-<slug>` branch and brief rule (Tech Lead, 2026-11-10).
- Approved on 2026-11-10 with decisions 1–14 as recorded above. ADR-001 to ADR-013 are accepted.
- 2026-11-10 note (after approval): line 19 describes the ADRs as they were when this pack was prepared. ADR-001 to ADR-013 are accepted with this approval.
- 2026-11-16: decision 9 changed to OpenAI EU projects (data and inference residency Europe) for every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). See the ADR-005 amendment. Approved by the Tech Lead's merge of PR #43 (ADR-014).
- 2026-11-30: decision 14 changed. The cap for each build sprint is now 60M tokens, with the pause at 48M (80%). The 17M cap did not fit the measured use: Sprint 1 used ≈37.0M by 2026-11-30, with about 10 tasks left. The counting basis is uncached input + cache writes + output from the session logs; cache reads are not counted (`docs/metrics.md`, Sprint 1 measurement). The Planning and QA and release caps do not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-11-30 (later): decision 14 changed for Sprint 1 only. The Sprint 1 cap is now 80M tokens, with the pause at 64M (80%). The Tech Lead wants every remaining Sprint 1 task finished without a pause. Sprint 1 is at ≈42M, and the 10 tasks left need about 10–15M more, after the MOCO scope re-plan of 2026-11-30 (PR #118) added AIAD-266 to AIAD-270. Sprints 2 and 3 keep the 60M cap. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-12-07: decision 14 changed for Sprint 2 only. The Sprint 2 cap is now 80M tokens, with the pause at 64M (80%). Sprint 2 is at ≈45M, near the 48M pause, and the Tech Lead wants it to continue with #240, AIAD-309 and new tasks. Sprint 3 keeps the 60M cap. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-12-07 (later): decision 14 changed for Sprint 2 only. The Sprint 2 pause is now 78M tokens (97.5% of the 80M cap), not 64M. The cap does not change. Sprint 2 is at ≈63M, and the data-sources plan approved by the Tech Lead (PR #265) needs ≈76M at its sprint-2 cut line. Sprint 3 keeps the 60M cap with the pause at 48M. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-12-08: decision 14 changed for Sprint 2 only. The Tech Lead raised the Sprint 2 limits by 30M tokens: the cap is now 110M, the pause 108M and the cut line 106M (was 80M, 78M and 76M). Sprint 2 is at ≈71M. The Tech Lead keeps every planned sprint-2 task in sprint 2, including the tasks past the old cut line (AIAD-377, AIAD-378, AIAD-191), the tasks that AIAD-368 unblocked (AIAD-201, AIAD-370, AIAD-371) and the new Client 360 TeamOS projects task. Sprint 3 keeps the 60M cap with the pause at 48M. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-12-08 (later): decision 14 changed again for Sprint 2 only. The Tech Lead raised the Sprint 2 limits by 10M tokens: the cap is now 120M, the pause 118M and the cut line 116M (was 110M, 108M and 106M). Sprint 2 is at ≈77.3M, measured from the session logs from 2026-12-01 to 2026-12-08 at about 15:50 UTC. The Tech Lead wants the 14 open sprint-2 tasks merged on 2026-12-08 without a pause; AIAD-141 stays parked. The open tasks fit the old limits by plan (≈77.3M + ≈15M); the extra 10M is room for overrun. Sprint 3 keeps the 60M cap with the pause at 48M. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
- 2026-12-09: decision 14 changed for Sprint 3 only. The Tech Lead raised the Sprint 3 cap by 30M tokens: the cap is now 90M (was 60M). The pause is now 88M (was 48M) and the cut line is 86M. The pause and the cut line follow the Sprint 2 pattern (cap minus 2M and cap minus 4M); the main session proposed these two values. Sprint 3 is at ≈7.1M, measured from the session logs from 2026-12-09 10:22 UTC to 15:40 UTC, with 12 tasks done. The Tech Lead wants every open sprint-3 task built in one continuous run without a pause. The counting basis does not change. Approved by the Tech Lead's merge of this PR (ADR-014).
