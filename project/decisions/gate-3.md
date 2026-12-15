---
gate: 3
status: approved       # pending | approved | rejected
prepared_by: orchestrator
prepared_at: 2026-11-10
decided_by: Orges Avdiu
decided_at: 2026-11-11
---
# Gate 3: Plan

## Summary (3 lines max)
The planner broke the 85 approved requirements and ADR-001 to ADR-013 into 131 items (AIAD-99 to AIAD-229): 118 agent tasks with self-contained briefs and 13 external items for the Tech Lead, IT Ops and the COO.
The work runs in Sprint 0 (external items only) and three build sprints. Every REQ maps to a task (0 gaps). The Gate 2 follow-ups and the six PR #5 review findings are in the plan.
Phase 3 used about 0.49M of its 2M-token cap (25%), plus main-session work that is not measured.

## What was produced
- Plan: `docs/plan.md` (milestones M0–M4, sprint goals, lanes, critical path, Gate 2 items, PR #5 findings, external items, risks, assumptions, task order per sprint).
- Task briefs: `docs/tasks/AIAD-99.md` to `docs/tasks/AIAD-229.md`. Work items: `docs/backlog/items/AIAD-99.md` to `AIAD-229.md`. Board: `docs/backlog.md`.
- Each brief gives the goal, REQ and ADR IDs, files, acceptance criteria, tests (>= 80% on changed lines), risk, dependencies, estimate (S or M; no L) and the branch name.
- Gate 2 follow-ups:
  - AIAD-108: `deploy/compose.yaml` and `deploy/.env.example` (decision 10, risk:high, Sprint 1).
  - AIAD-107: align `docs/ai-usage-policy.md` and `docs/prd.md` with ADR-005, 008, 009, 010, 011 (decision 13).
  - AIAD-111: rewrite `deploy-dev.yml` and `promote-staging.yml` for `host: dedicated` (risk:high, Sprint 1).
  - AIAD-214: the manual Production workflow with the actor guard (ADR-010, risk:high, Sprint 3, before Gate 4).
  - AIAD-99: agent credentials for PRs (OQ-31; no bot account, ADR-014 follows separately). AIAD-100: Dev and Staging host base before Sprint 1 (decision 3).
- PR #5 review findings:
  1. `FOR ALL` worker policy: acceptance criteria on AIAD-117, 118, 128 and 129. The policy test in AIAD-120 fails on any worker policy with `cmd='ALL'`.
  2. `returnTo` decode check: acceptance criteria on AIAD-122.
  3. Multi-statement execution: acceptance criteria on AIAD-164.
  4. Owner of the checkpointer tables: own task, AIAD-159.
  5. Webhook replay protection: acceptance criteria on AIAD-200.
  6. Inactive roles: own task, AIAD-151, with the CHECK constraint in AIAD-116.
- PR #6 review, round 1: 12 tasks moved from risk:medium to risk:high (11 data migrations, among them AIAD-162 with chat history as personal data, and AIAD-113 with the Production nginx config). AIAD-214 also checks `github.triggering_actor` (ADR-010). Alembic revision numbers are placeholders with a one-head CI test (`docs/plan.md` §10 item 8).
- PR #6 review, round 2: ADR-014 moved to its own PR. AIAD-104, 105, 106, 109, 120 and 187 moved to risk:high (workflow and Dockerfile changes, ADR-010).
- PR #6 review, round 3: AIAD-189 and AIAD-190 moved to risk:high (data migrations; AIAD-190 stores PR and commit authors), with RLS and PII checks. AIAD-99 describes agent credentials per ADR-014. AIAD-214 depends on AIAD-99. Every risk:high brief requires Tech Lead approval.
- The Gate 2 approval record (commit f9ef7ba) was not part of PR #5. It is the first commit of this branch, `docs/AIAD-planning`.

| Group | Agent tasks | External | risk:high | risk:medium | risk:low |
| --- | --- | --- | --- | --- | --- |
| Sprint 0 (before Sprint 1) | 0 | 5 | 5 | 0 | 0 |
| Sprint 1: foundation | 44 | 3 | 36 | 4 | 7 |
| Sprint 2: AI chat and dashboards | 39 | 1 | 23 | 7 | 10 |
| Sprint 3: uploads, admin, release readiness | 35 | 4 | 15 | 10 | 14 |
| **Total** | **118** | **13** | **79** | **21** | **31** |

## Decisions needed from the Tech Lead
1. **Approve the plan and the sprint split.** Recommendation: approve. Every REQ has a task, and no task is larger than M.
2. **Sprint 1 size.** Sprint 1 has 44 agent tasks, and 34 of them are risk:high. Each risk:high PR needs your approval on GitHub. Recommendation: keep the plan. If the 80% token pause triggers, move AIAD-139, AIAD-143 and AIAD-145 to Sprint 2 (`docs/plan.md` §9). Plan a daily review slot for risk:high PRs.
3. **Decision 3 and decision 10 together.** Decision 3 needs Dev and Staging before Sprint 1. Decision 10 builds the Compose file in Sprint 1. The plan splits the IT Ops work. IT Ops prepares the host base (AIAD-100) before Sprint 1. IT Ops fills `.env` and installs the deploy script (AIAD-112) early in Sprint 1, after AIAD-108 and AIAD-110 merge. Recommendation: approve, and tell IT Ops.
4. **Sprint 0 items that you and IT Ops own.** These must be done before Sprint 1:
   - AIAD-99: agent credentials for PRs (you, OQ-31). You decided against a bot account (2026-11-10). The approval rule and the AIAD-99 scope follow in ADR-014, in a separate risk:high PR after Gate 3.
   - AIAD-100: Dev and Staging host base (IT Ops).
   - AIAD-101: Entra app registration and groups (IT Ops).
   - AIAD-102: read-only source accounts (IT Ops).
   - AIAD-103: OpenAI project and key (you). It uses the standard OpenAI API, as your decision 9 answer says. It does not request an EU project. **Changed by the Tech Lead on 2026-11-16:** OpenAI EU projects; see the ADR-005 amendment (recorded by the Orchestrator).

   Recommendation: confirm the owners and the dates.
5. **Repository layout.** The planner chose `backend/`, `frontend/`, `deploy/`, `eval/` and `perf/`. The architecture does not fix a layout. Recommendation: accept.
6. **Database driver.** The ADRs name psycopg. AIAD-164 accepts psycopg or asyncpg, but only if its multi-statement test passes. Recommendation: keep psycopg, as the ADRs say. Then no ADR change is necessary.
7. **Other defaults.** The plan uses the architecture §13 defaults (OQ-05, 14, 15, 17, 19, 26, 33, 37). HubSpot (AIAD-153) uses synthetic data until access exists. The Claude and GitHub connectors wait for your go decision (AIAD-188). If the scope is too large, the cut order is: webhooks (AIAD-200), then AIAD-189 and 190, then AI widgets (AIAD-175 to 177). Recommendation: accept.
8. **Interim approval rule until ADR-014 (OQ-31).** Agents open PRs with your account, so GitHub cannot record your approval. Until ADR-014 is accepted, your merge of a risk:high PR is the approval, as for PRs #1 to #5. The brief clause "Tech Lead approval on the code host (risk:high)" means your merge until then. CLAUDE.md does not change. **Tech Lead answer (2026-11-11):** accept; you merge what is needed and accept the risk.

## Traceability (/analyze)
- Phase checked: 3; requirements: 85; with gaps: 0 (full table: `docs/traceability.md`). No references to unknown requirement IDs.
- Gaps: none. At phase 3, a REQ needs design and tasks. Tests follow at Gate 4. Every REQ is in the REQ list of at least one agent task, not only in an external item.
- Checks run on this branch: `node scripts/trace.mjs --phase 3`, `node scripts/backlog.mjs check` (229 items), `node scripts/validate-project.mjs`, `npm test --prefix scripts`.

<!-- trace-table:start -->
| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | adr-001-application-stack, adr-007-sync-job-queue-and-outbox, architecture | AIAD-127, AIAD-128, AIAD-129 +1 | — | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | adr-009-app-secrets-on-the-vm, architecture | AIAD-102, AIAD-130, AIAD-131 +1 | — | ok |
| REQ-003 | Sync MOCO hours, budgets, invoices and planned billing | architecture | AIAD-102, AIAD-132, AIAD-133 +1 | — | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | architecture | AIAD-102, AIAD-134, AIAD-186 +1 | — | ok |
| REQ-005 | Sync TeamOS project and client page properties | architecture | AIAD-102, AIAD-135, AIAD-136 +1 | — | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | architecture | AIAD-102, AIAD-153, AIAD-186 | — | ok |
| REQ-007 | Backfill 24 months of history with resume | architecture | AIAD-132, AIAD-137, AIAD-201 +1 | — | ok |
| REQ-008 | Poll sources hourly for incremental updates | architecture | AIAD-128, AIAD-132, AIAD-138 | — | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | architecture | AIAD-145, AIAD-154, AIAD-210 | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | architecture | AIAD-134, AIAD-154, AIAD-155 +1 | — | ok |
| REQ-011 | Respect source rate limits per tenant and source | architecture | AIAD-130, AIAD-137, AIAD-201 | — | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | architecture | AIAD-128, AIAD-137 | — | ok |
| REQ-013 | Show sync status and data freshness in the app | architecture | AIAD-156 | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | architecture | AIAD-200 | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | adr-007-sync-job-queue-and-outbox, architecture | AIAD-138, AIAD-200 | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | adr-003-data-store-and-multi-tenancy, architecture | AIAD-114, AIAD-116, AIAD-117 +5 | — | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | architecture | AIAD-157, AIAD-182, AIAD-191 | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | architecture | AIAD-139, AIAD-191 | — | ok |
| REQ-019 | Expose approved metrics as read-only curated views | adr-003-data-store-and-multi-tenancy, architecture | AIAD-140, AIAD-141, AIAD-142 +2 | — | ok |
| REQ-020 | Record management approval of metric definitions | architecture | AIAD-142, AIAD-143, AIAD-150 | — | ok |
| REQ-021 | Index TeamOS pages for semantic search | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, architecture | AIAD-103, AIAD-118, AIAD-129 +2 | — | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | adr-003-data-store-and-multi-tenancy, architecture | AIAD-158, AIAD-165 | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | architecture | AIAD-226 | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | AIAD-146, AIAD-147, AIAD-148 +1 | — | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | architecture | AIAD-192, AIAD-193 | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | adr-001-application-stack, architecture | AIAD-178, AIAD-179 | — | ok |
| REQ-027 | Filter dashboards by date range and client | architecture | AIAD-147, AIAD-181 | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | adr-001-application-stack, architecture | AIAD-194, AIAD-195 | — | ok |
| REQ-029 | View the Management Overview dashboard | architecture | AIAD-152, AIAD-184 | — | ok |
| REQ-030 | View the Client 360 page | architecture | AIAD-182, AIAD-183 | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | architecture | AIAD-152, AIAD-185 | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | architecture | AIAD-227, AIAD-228 | — | ok |
| REQ-033 | Create personal dashboards and share them within management | architecture | AIAD-178, AIAD-180 | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | adr-012-widget-spec-and-charting, architecture | AIAD-146, AIAD-229 | — | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | adr-001-application-stack, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | AIAD-113, AIAD-161, AIAD-162 +2 | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | architecture | AIAD-147, AIAD-156, AIAD-161 +4 | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | adr-001-application-stack, adr-005-ai-provider-and-model-layer, architecture | AIAD-163, AIAD-164, AIAD-173 | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | adr-005-ai-provider-and-model-layer, architecture | AIAD-165, AIAD-173 | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | architecture | AIAD-133, AIAD-166, AIAD-167 | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | adr-001-application-stack, architecture | AIAD-159, AIAD-161, AIAD-162 +4 | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | AIAD-110, AIAD-111, AIAD-172 +2 | — | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | adr-012-widget-spec-and-charting, architecture | AIAD-175, AIAD-177 | — | ok |
| REQ-043 | Apply AI widgets only after user approval | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | AIAD-176, AIAD-177 | — | ok |
| REQ-044 | Sync Claude usage and cost data | adr-007-sync-job-queue-and-outbox, architecture | AIAD-188, AIAD-189 | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | adr-007-sync-job-queue-and-outbox, architecture | AIAD-188, AIAD-190 | — | ok |
| REQ-046 | Upload CSV and XLSX files | architecture | AIAD-196, AIAD-199 | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | adr-005-ai-provider-and-model-layer, architecture | AIAD-197, AIAD-199 | — | ok |
| REQ-048 | Replace a dataset by uploading it again | architecture | AIAD-198 | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | AIAD-171, AIAD-180, AIAD-198 +1 | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | adr-001-application-stack, adr-004-authentication-and-authorization, architecture | AIAD-101, AIAD-122, AIAD-123 +2 | — | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | adr-004-authentication-and-authorization, adr-008-real-data-outside-production, architecture | AIAD-101, AIAD-116, AIAD-124 +3 | — | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | adr-004-authentication-and-authorization, architecture | AIAD-101, AIAD-122, AIAD-124 +1 | — | ok |
| REQ-053 | Restrict the Admin role to configuration only | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | AIAD-117, AIAD-125, AIAD-133 +3 | — | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | AIAD-126, AIAD-151 | — | ok |
| REQ-055 | Record all AI activity in the audit log | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | AIAD-120, AIAD-160, AIAD-176 +2 | — | ok |
| REQ-056 | Review the audit log as an Admin | architecture | AIAD-204, AIAD-206 | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | architecture | AIAD-135, AIAD-136, AIAD-145 +3 | — | ok |
| REQ-058 | View the sync overview with errors per connector | adr-007-sync-job-queue-and-outbox, architecture | AIAD-189, AIAD-190, AIAD-201 +1 | — | ok |
| REQ-059 | Track AI usage per tenant | adr-005-ai-provider-and-model-layer, architecture | AIAD-144, AIAD-205, AIAD-206 | — | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | AIAD-169, AIAD-205, AIAD-206 | — | ok |
| REQ-061 | Back up production daily and test restores | architecture | AIAD-215, AIAD-216, AIAD-222 | — | ok |
| REQ-062 | Report application health at /health | adr-002-hosting-and-environment-isolation, adr-011-environments-and-deploy-flow, architecture | AIAD-104, AIAD-108, AIAD-110 +2 | — | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | adr-007-sync-job-queue-and-outbox, architecture | AIAD-209, AIAD-215, AIAD-216 +1 | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | adr-002-hosting-and-environment-isolation, adr-010-production-deploy-and-protection-on-github-free, adr-011-environments-and-deploy-flow +1 | AIAD-107, AIAD-214, AIAD-216 +3 | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | architecture | AIAD-221, AIAD-222, AIAD-223 +1 | — | ok |
| REQ-066 | Isolate tenants with row-level security | adr-003-data-store-and-multi-tenancy, architecture | AIAD-106, AIAD-114, AIAD-115 +13 | — | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | adr-003-data-store-and-multi-tenancy, adr-006-ai-agent-framework, architecture | AIAD-114, AIAD-120, AIAD-130 +2 | — | ok |
| REQ-068 | Protect sessions and the network endpoints | adr-002-hosting-and-environment-isolation, adr-004-authentication-and-authorization, adr-010-production-deploy-and-protection-on-github-free +1 | AIAD-100, AIAD-108, AIAD-113 +5 | — | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | AIAD-157, AIAD-165, AIAD-166 +4 | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | adr-009-app-secrets-on-the-vm, architecture | AIAD-100, AIAD-102, AIAD-106 +8 | — | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | AIAD-117, AIAD-140, AIAD-147 +4 | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | AIAD-161, AIAD-162, AIAD-170 +3 | — | ok |
| REQ-073 | Support 50 concurrent users | architecture | AIAD-149, AIAD-217 | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | adr-002-hosting-and-environment-isolation, architecture | AIAD-215, AIAD-216, AIAD-222 | — | ok |
| REQ-075 | Keep data fresh within the targets | adr-007-sync-job-queue-and-outbox, architecture | AIAD-138, AIAD-154, AIAD-156 +2 | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | AIAD-105, AIAD-143, AIAD-148 +10 | — | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | adr-003-data-store-and-multi-tenancy, adr-007-sync-job-queue-and-outbox, adr-008-real-data-outside-production +1 | AIAD-117, AIAD-118, AIAD-119 +9 | — | ok |
| REQ-078 | Control real data outside production | adr-008-real-data-outside-production, adr-013-ai-evaluation-on-deploy, architecture | AIAD-104, AIAD-105, AIAD-106 +115 | — | ok |
| REQ-079 | Store data in the EU and keep the AI provider switchable | adr-002-hosting-and-environment-isolation, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | AIAD-103, AIAD-107, AIAD-144 +2 | — | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | AIAD-150, AIAD-172, AIAD-173 +2 | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | AIAD-169, AIAD-207, AIAD-217 | — | ok |
| REQ-082 | Retain the audit log for 12 months | adr-003-data-store-and-multi-tenancy, architecture | AIAD-160, AIAD-208 | — | ok |
| REQ-083 | Support desktop browsers with an English interface | adr-001-application-stack, architecture | AIAD-105, AIAD-187, AIAD-220 | — | ok |
| REQ-084 | Isolate environments on the shared VM | adr-002-hosting-and-environment-isolation, adr-009-app-secrets-on-the-vm, adr-010-production-deploy-and-protection-on-github-free +2 | AIAD-100, AIAD-108, AIAD-109 +6 | — | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, adr-007-sync-job-queue-and-outbox +2 | AIAD-116, AIAD-120, AIAD-211 +3 | — | ok |

No references to unknown requirements.
<!-- trace-table:end -->

## Standards check
- [x] Industry standards (security, testing, accessibility) are planned. Examples: the RLS isolation suite (AIAD-120), security tests (AIAD-218), performance and accessibility checks in Sprint 3, and SBOM in CI (AIAD-105, AIAD-106).
- [x] Code-invention internal standards are met. Each task has one brief, one branch and one PR of less than 400 lines. Each task has a risk label and needs at least 80% coverage on changed lines.
- [x] High-risk items are identified. There are 79 `risk:high` items (69 agent tasks and 10 external items): auth, RLS and personal data, migrations, infrastructure, workflow and Dockerfile changes, deploy workflows and Production config. Filter `docs/backlog.md` by the `risk:high` label to see the full list.

## Risks and open questions
- External items can be late (AIAD-100, AIAD-102, AIAD-112). Then the Dev deploy and the real backfill cannot run. Mitigation: the code uses synthetic fixtures and the local Compose stack until the items are done.
- The shared VM can run out of memory during backfills (architecture §14 item 7). Mitigation: low-priority backfills outside 08:00–18:00, and the IT Ops memory review (AIAD-149).
- The risk:high review queue is long: 69 PRs (the risk:high agent tasks) need your approval (decision 8).
- GitHub Free has a limit on Actions minutes. Mitigation: caches, and one image build per SHA.
- OQ-31: you decided against a bot account (2026-11-10). Until ADR-014 is accepted in its own PR, agents open PRs with your account, and GitHub does not let you approve them (decision 8).
- Until AIAD-99 is done, the ADR-010 actor guard does not separate agents from you, because both act as `orges-ci`. AIAD-214 (the Production workflow) therefore depends on AIAD-99. Residual risk until then: an agent could approve or merge a risk:high PR as you; the rules forbid it.

## Cost
- Token spend: Phase 1 ≈ 0.63M; Phase 2 ≈ 0.66M; Phase 3 ≈ 0.49M of its 2M cap (25%; the pause is at 1.6M), including the PR #6 review round 1; main-session work is not measured. The details are in `docs/metrics.md`.
- Next phase cap: 17M tokens per sprint, with the pause at 13.6M (Gate 2 decision 14).
- Hosting cost: no change from Gate 2 (about €4–12 per month cash cost, shared VM). Runtime AI cost: about USD 65–200 per month.

## Tech Lead notes
- Gate-pack and planning PRs are exempt from the `<type>/<KEY>-<slug>` branch and brief rule and from the 400-line size target (Tech Lead in the session of 2026-11-10; the branch and brief part dates from Gate 2). The size part takes effect with the Gate 3 approval.
- Approved on 2026-11-11 with decisions 1–8 as recorded above, including the interim approval rule (decision 8) and the size exemption. The 8 findings of the last PR #6 review (2026-11-11 08:35 UTC) are not fixed in this pack; they become one follow-up task.
- Post-approval note (2026-11-12) on decision 4: on 2026-11-11 the Tech Lead moved the AIAD-99 deadline from "before Sprint 1" to "before AIAD-214 merges" (Sprint 3), because an organisation owner must allow and approve the restricted token. *(Deadline replaced on 2026-12-15: see the note below.)* The whole item moves, including the Claude GitHub App permission check. Until AIAD-99 is done, agents use the full `orges-ci` login, which has Workflows, Actions write and Administration access. The controls are procedural only. No hook or permission rule blocks `gh pr merge` or `git push`; the rules forbid agents to merge a `risk:high` PR, to push without the Tech Lead's approval for that push, or to start the Production workflow. The Tech Lead's merge of the AIAD-234 PR records this note.
- Post-approval note (2026-12-02) on decision 8 and on the AIAD-99 control in the note of 2026-11-12: on 2026-12-02 the Tech Lead decided that agents (the Orchestrator) merge PRs of every risk label, `risk:high` included, when the merge checklist of ADR-014 (amendment 2026-12-02, AIAD-294) is all green. Decision 8 (the Tech Lead's merge is the approval) and the control "agents never merge a `risk:high` PR" are replaced by that checklist. AIAD-99 is still open, so agents still use the full `orges-ci` login. The other controls of the 2026-11-12 note stay. PRs that change an always-check path (`code-host` skill) always wait for the Tech Lead's answer before the merge. *(Replaced on 2026-12-03: see the note below, AIAD-306.)* On 2026-12-03 the Tech Lead decided to keep their own merge for PRs that change a Tech Lead merge path (`code-host` skill), `project/decisions/` included; decision 8 stays in force for these PRs. Evidence required before the merge: a comment on PR #181 that the Tech Lead posts in person and that starts with `Tech Lead:`. Without it, PR #181 does not merge. The Tech Lead's merge of PR #181 records this note.
- Post-approval note (2026-12-03) on the note of 2026-12-02: on 2026-12-03 the Tech Lead decided that a change to an always-check path and a `Tech Lead check:` line in a review no longer hold the merge (ADR-014, amendment 2026-12-03, AIAD-306). Agents merge these PRs when the merge checklist is all green. The Tech Lead reads them in the sprint review. PRs that change a Tech Lead merge path still wait for the Tech Lead's own merge. That list now also holds the sandbox, hook, permission, instruction and secret-scan files (`code-host` skill). The Tech Lead's merge of the AIAD-306 PR records this note.
- Post-approval note (2026-12-15) on the note of 2026-11-12: on 2026-12-15 the Tech Lead moved the AIAD-99 deadline from "before AIAD-214 merges" to "before any Production secret is added". This note also replaces the two statements above that AIAD-214 depends on AIAD-99 (the PR #6 review entry and the OQ-31 risk). AIAD-214 (PR #396) can merge when the merge checklist is all green. Nobody adds a Production secret to GitHub before AIAD-99 is `done` (AIAD-216). The reasons and the residual risk are in ADR-014, amendment 2026-12-15. The Tech Lead's merge of the PR with this note records the decision.
