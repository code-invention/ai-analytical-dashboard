# Open questions: AIAD Discovery

- **Source:** `docs/prd.md`, `project/project.yaml`, `CLAUDE.md`, `docs/ai-usage-policy.md`
- **Author:** product-analyst, 2026-11-09, updated 2026-11-10 with the Tech Lead's decisions (three tenants, rollout order, OQ-22). **Answers by:** Tech Lead (Orges Avdiu), through the Orchestrator.
- **Requirements:** `docs/requirements.md` (REQ IDs below).

Each question has: why it matters, a proposed default, and when it must be answered.
**Blocks Gate 1** means the scope cannot be approved without an answer or an explicit acceptance of the default.
Other questions can wait for Gate 2 (Architecture), Gate 3 / Sprint 1, or a later sprint. Until an answer exists, the team uses the proposed default.
**Before onboarding** means the answer is needed before the EW-Tec or futurebrains tenant gets real data (REQ-085), not before Gate 1.

**Tech Lead decisions of 2026-11-10:** (1) futurebrains is a third tenant, separate from Code Invention, with the same rules as EW-Tec. (2) Rollout order: Code Invention first, with only the sources where real data access is available; EW-Tec and futurebrains follow. (3) The legal basis for per-person utilization and hours will be checked (OQ-22). (4) No cost command is available; spend is recorded in tokens (`docs/metrics.md`).

## Summary

| # | Topic | When | Related |
| --- | --- | --- | --- |
| OQ-01 | Real data outside production; EW-Tec and futurebrains written agreements | **Blocks Gate 1** (accept the rollout proposal); agreements: before onboarding; ADR at Gate 2 | REQ-078, REQ-051, REQ-085 |
| OQ-02 | App secrets in `/opt/stacks/aiad-<env>/.env` (ADR) | Gate 2 | REQ-070, REQ-002 |
| OQ-03 | UAT owner, metric approver and first users for EW-Tec and futurebrains | **Blocks Gate 1** (accept the rollout proposal); names: before onboarding | REQ-020, REQ-065, REQ-085 |
| OQ-04 | Which sources each tenant connects (Code Invention first) | **Blocks Gate 1** (Code Invention sources); EW-Tec and futurebrains: before onboarding | REQ-003 to REQ-006, REQ-046, REQ-085 |
| OQ-05 | Audit log content visible to Admins without Management | Gate 2 | REQ-056, REQ-053 |
| OQ-06 | How metric approval is recorded; "draft" label | Sprint 1 | REQ-019, REQ-020 |
| OQ-07 | Open details in the draft metric definitions | End of Sprint 1 | REQ-019 |
| OQ-08 | Jira comments: indexed or fetched live | Sprint 1 | REQ-023, REQ-039 |
| OQ-09 | OpenAI EU eligibility and fallback | Gate 2 (confirm before Sprint 2) | REQ-079 |
| OQ-10 | Evaluation set: owner, grading, data | Gate 2 | REQ-041, REQ-080 |
| OQ-11 | EW-Tec and futurebrains Entra ID setup | Gate 2 | REQ-050, REQ-051, REQ-052, REQ-085 |
| OQ-12 | Upload size limit: 20 MB vs proxy 25 MB | Sprint 1 | REQ-046 |
| OQ-13 | Who selects Jira projects | Sprint 1 | REQ-010 |
| OQ-14 | AIAD's share of source API quotas; sync windows | Gate 2 | REQ-011, REQ-009 |
| OQ-15 | Live lookup results and chat history retention | Gate 2 | REQ-039, REQ-040 |
| OQ-16 | Dashboard sharing rights | Sprint 2 | REQ-033 |
| OQ-17 | Behaviour at AI caps; fair share; cap values | Sprint 2 | REQ-060, REQ-081 |
| OQ-18 | Content of the Capacity and Delivery dashboard | Sprint 1 | REQ-031 |
| OQ-19 | Who sets risk thresholds and margin targets | Sprint 2 | REQ-032, REQ-034 |
| OQ-20 | How to measure the performance targets | Gate 2 | REQ-071 to REQ-073 |
| OQ-21 | TeamOS pages in the index; initial excluded list | Sprint 1 | REQ-021, REQ-057 |
| OQ-22 | Lawful basis for per-person metrics (DPIA, employee information) | **Confirmed 2026-11-10**: check will be done; owner and date TBD; before the first real sync of personal data | REQ-029, REQ-031, REQ-077 |
| OQ-23 | Users in two or more tenants | Gate 2 | REQ-051 |
| OQ-24 | Supported browsers and screen size | Sprint 1 | REQ-083 |
| OQ-25 | Languages that the AI must support | Sprint 2 | REQ-035 |
| OQ-26 | Live lookups: MCP or API | Sprint 1 | REQ-039 |
| OQ-27 | Alert channel and thresholds | Gate 2 | REQ-063 |
| OQ-28 | Time zone, currency and calendar for metrics | Sprint 1 | REQ-019 |
| OQ-29 | Claude and GitHub data detail | After Sprint 1 | REQ-044, REQ-045 |
| OQ-30 | Production protection on GitHub Free | Gate 2 | REQ-064 |
| OQ-31 | Dedicated GitHub bot account for agent PRs | Before Sprint 1 (Gate 3) | — |
| OQ-32 | Staging deploy schedule | Gate 2 | — |
| OQ-33 | Personal data in uploads; upload retention | Gate 2 | REQ-046, REQ-077 |
| OQ-34 | Retention and deletion of synced data | Gate 2 | REQ-077, REQ-009 |
| OQ-35 | futurebrains inside the Code Invention tenant | **Answered 2026-11-10** (futurebrains is its own tenant) | REQ-027, REQ-051 |
| OQ-36 | Timeline: gates, three sprints and the December go-live | Gate 3 | — |
| OQ-37 | Session lifetime | Gate 2 | REQ-050, REQ-068 |
| OQ-38 | Security review: who and what | Gate 2 | REQ-064 |
| OQ-39 | Owner and date for the "not decided yet" items | Sprint 1 | — |
| OQ-40 | Production deploy trigger: auto on push to `main` vs manual after Gate 4 | Gate 2 | REQ-064 |
| OQ-41 | Dev and Staging environments from Sprint 1 | Gate 2 | REQ-084, REQ-062 |
| OQ-42 | SSH open to the internet for the deploy user | Gate 2 | REQ-068, REQ-084 |
| OQ-43 | futurebrains source accounts: own or shared with Code Invention | Gate 2 | REQ-002 to REQ-006, REQ-051, REQ-085 |
| OQ-44 | Dates for the EW-Tec and futurebrains onboarding; change request for the third tenant | Gate 3 (change request: with Gate 1) | REQ-085 |

**Blocking Gate 1:** OQ-01, OQ-03, OQ-04, each for Code Invention only, if the Tech Lead accepts the rollout proposal below. OQ-22 is confirmed (owner and date TBD).

**Rollout proposal (for the Tech Lead):** Code Invention goes first. So the EW-Tec and futurebrains parts of OQ-01, OQ-03 and OQ-04 move from "Blocks Gate 1" to "before onboarding" of that tenant (REQ-085). For Gate 1, only these Code Invention items remain: confirm that real Code Invention data in Dev and Staging stays the decision of 2026-11-04 (OQ-01, ADR at Gate 2); confirm the COO as Code Invention UAT owner and metric approver (OQ-03, PRD section 2); confirm which Code Invention sources have real data access for the first rollout (OQ-04).

## Questions

### OQ-01: Real data outside production and the written agreements of EW-Tec and futurebrains
- **Question:** PRD section 5 uses real data in Dev, Staging and Production (`client_data_allowed: true`). `CLAUDE.md` says "synthetic data outside production", and `docs/ai-usage-policy.md` section 2 requires the client's written agreement before real client data is used. Do you confirm the exception for Code Invention? Are the written agreements of EW-Tec and of futurebrains on file?
- **Why it matters:** It is a direct conflict between the PRD and the team rules. EW-Tec and futurebrains are separate companies and separate tenants. Their data would be in Dev and Staging (and processed by OpenAI).
- **Proposed default:** Accept real Code Invention data in Dev and Staging (internal, Tech Lead decision of 2026-11-04) and record the exception in an ADR during Architecture. EW-Tec data reaches Dev or Staging only after EW-Tec's written agreement is on file. futurebrains data reaches Dev or Staging only after the written agreement of futurebrains is on file. Until then, each of these tenants uses synthetic data or no data. The "never store" rules and the ban on real data in the repository, tickets, logs and agent prompts apply in every case.
- **When:** **Blocks Gate 1** for the Code Invention part (confirm the decision of 2026-11-04). With the rollout order, the EW-Tec and futurebrains agreements are needed **before onboarding** of each tenant (proposed). ADR at Gate 2.

### OQ-02: App secrets in `/opt/stacks/aiad-<env>/.env` on the VM
- **Question:** Do you approve an ADR for app secrets in `/opt/stacks/aiad-<env>/.env` on the VM, managed by IT Operations (PRD section 7, revised in commit 5c81602)?
- **Why it matters:** `CLAUDE.md` and the AI usage policy say "secrets live only in GitHub or Azure environment secrets". The PRD design is an exception. It also affects where Admin-entered source credentials (REQ-002) are stored.
- **Proposed default:** Accept the exception with an ADR at Gate 2: `.env` files owned by the deploy user with mode 600, no secret in the Compose file or images, rotation at handover, and source credentials that Admins enter stored encrypted in the database with the key in the `.env` file.
- **When:** Gate 2.

### OQ-03: UAT owner, metric approver and first users for EW-Tec and futurebrains
- **Question:** Who does UAT, approves metric definitions and signs off the documentation for the EW-Tec tenant, and for the futurebrains tenant? Who are the first Management and Admin users of each? Is Orges Avdiu Admin in the futurebrains tenant?
- **Why it matters:** Every success criterion must be true for all three tenants (PRD section 10). The COO (Mendim Mustafa) is the Code Invention approver, but tenant isolation means a Code Invention user may not see EW-Tec or futurebrains data. The PRD names no EW-Tec or futurebrains contact. The initial assignment gives Management only in Code Invention and names no futurebrains users.
- **Proposed default:** None that the analyst can set for EW-Tec and futurebrains. The Tech Lead names one management contact per company for UAT, metric approval and sign-off. Until then, acceptance for that tenant stays open and Gate 4 cannot pass for it. For Code Invention, the COO is the contact (PRD section 2).
- **When:** **Blocks Gate 1** only for the Code Invention part (confirm the COO). With the rollout order, the EW-Tec and futurebrains contacts are needed **before onboarding** of each tenant (proposed).

### OQ-04: Which sources each tenant connects
- **Question:** (a) Code Invention goes first, with only the sources where real data access is available. Which Code Invention sources have real data access now? (b) Do EW-Tec and futurebrains each use MOCO, Jira, TeamOS and HubSpot, and will each share API access for each? Which of their tools come in only through uploads?
- **Why it matters:** Success criterion 2 requires all four sources for all three tenants. PRD 4.9 says some EW-Tec tools are not shared; the same rule now applies to futurebrains. Sprint 3 includes "validation with EW-Tec's data". The Sprint 1 connector order and the scope of each tenant depend on the answer.
- **Proposed default:** (a) Code Invention starts with MOCO, Jira and TeamOS, because the n8n workflows already use this data (PRD section 5). HubSpot follows when the private app token exists. (b) EW-Tec and futurebrains each connect the sources they use and share; the others come in through uploads, and success criterion 2 applies to each of them only for the connected sources (needs a change note in PRD section 10).
- **When:** **Blocks Gate 1** for part (a). Part (b): **before onboarding** of each tenant (proposed).

### OQ-05: Audit log content visible to Admins without the Management role
- **Question:** The audit log holds questions, tool calls and queries, which can contain business data. What may an Admin without the Management role see?
- **Why it matters:** PRD section 2 lets Admins see the audit log, but also says Admin gives "no extra business-data access" (success criterion 9).
- **Proposed default:** Admins without Management see metadata only (user, time, tool name, tokens, cost, duration, status). Question text, query text and results are visible only to Management users of the same tenant.
- **When:** Gate 2.

### OQ-06: How metric approval is recorded
- **Question:** How does management record approval of a metric definition: in the app (REQ-020) or in a signed document? How does the app show metrics that are not approved yet?
- **Why it matters:** "Trust the numbers" (G5) needs a visible approval. Approval is due by the end of Sprint 1, but dashboards and the AI use the metrics from Sprint 1 on.
- **Proposed default:** An in-app metrics screen with status, version, approver and date. Unapproved metrics show the label "draft definition" in widgets and answers.
- **When:** Sprint 1.

### OQ-07: Open details in the draft metric definitions
- **Question:** For the draft metrics in PRD 4.3: Are public holidays and part-time contracts part of "available hours"? Is budget burn based on hours or value per project? Is revenue net or gross, by invoice date or service period? What is the margin target? How is "overdue" defined for Jira issues (due date passed and not done)? How are open bugs aged?
- **Why it matters:** Small differences change the KPIs and the AI's correctness score.
- **Proposed default:** Available hours = contract target hours minus absences and public holidays from MOCO; budget burn uses the budget type of the MOCO project; revenue = net invoiced amount by invoice date; overdue = due date before today and status category not "done"; bug age = days since creation. Margin target: none until management sets one (REQ-032).
- **When:** Before the end of Sprint 1 (metric approval).

### OQ-08: Jira comments: indexed or fetched live
- **Question:** PRD 4.4 names "Jira issue descriptions and comments" for the index. The data inventory (section 6) says comments are "fetch live" and only summaries and descriptions are indexed. Which applies?
- **Why it matters:** Comments can contain personal data. Indexing them stores them.
- **Proposed default:** Follow the data inventory: index summaries and descriptions only (REQ-023, Could). Fetch comments live (REQ-039).
- **When:** Sprint 1.

### OQ-09: OpenAI EU eligibility and fallback
- **Question:** Is the Code Invention OpenAI organization eligible for EU data residency? Is the DPA signed? If not, do we switch to Azure OpenAI in an EU region?
- **Why it matters:** All AI features (Sprint 2) and embeddings for the index (Sprint 1) send business data to the provider. The provider affects architecture and token cost at Gate 2.
- **Proposed default:** Confirm eligibility before Gate 2. If it is not confirmed before Sprint 2, use Azure OpenAI in an EU region through the provider-agnostic model layer (REQ-079). Embeddings for the Sprint 1 index use the same EU provider; no non-EU embedding call.
- **When:** Gate 2; final confirmation before Sprint 2.

### OQ-10: Evaluation set: owner, grading and data
- **Question:** Who writes the ~50 questions and the expected answers (management's question set is due in Sprint 1)? Who grades "correct", and how? On which data does the set run?
- **Why it matters:** The 90% target (REQ-080) is a success criterion. PRD section 5 says tests and fixtures use synthetic data only, but correct answers to management's questions depend on real data.
- **Proposed default:** Two parts. (1) A CI evaluation on a synthetic dataset with fixed expected answers runs on every deploy (REQ-041). (2) Management's question set runs on Staging with real data; expected answers stay outside the repository, and the COO (and the EW-Tec and futurebrains contacts, OQ-03, after their onboarding) confirm them. Grading: exact value match within rounding for numbers; rubric for text, checked by the Tech Lead.
- **When:** Gate 2.

### OQ-11: EW-Tec and futurebrains Entra ID setup
- **Question:** Are EW-Tec and futurebrains in the same Microsoft Entra tenant as Code Invention, or in separate Entra directories? Who creates the "AIAD Management" and "AIAD Admin" groups of each?
- **Why it matters:** A separate directory needs a multi-tenant app registration or guest accounts. This changes the login design and the IT Operations work. futurebrains now needs its own groups (Tech Lead decision, 2026-11-10).
- **Proposed default:** If a company has its own directory, use guest accounts in the Code Invention directory with that company's groups there. IT Operations (Eshref Shala) creates the groups for EW-Tec and for futurebrains.
- **When:** Gate 2.

### OQ-12: Upload size limit
- **Question:** The PRD says uploads of "about 20 MB". The reverse proxy accepts 25 MB. What is the hard limit in the app? Are there row or sheet limits for XLSX?
- **Why it matters:** Users need a clear limit, and tests need a fixed value.
- **Proposed default:** App limit 20 MB per file (the proxy's 25 MB covers request overhead). XLSX: first sheet only unless the user selects another sheet.
- **When:** Sprint 1 (before the upload work in Sprint 3).

### OQ-13: Who selects Jira projects
- **Question:** PRD 4.1 says "users choose which Jira projects AIAD includes". Section 2 lists Jira project selection under the Admin role. Which role selects?
- **Why it matters:** It decides which screen and which role get the setting.
- **Proposed default:** Admin selects (REQ-010).
- **When:** Sprint 1.

### OQ-14: AIAD's share of source API quotas and sync windows
- **Question:** What share of each source's API quota may AIAD use, given that n8n and other tools share it? May the backfill run in business hours? When does the nightly reconciliation run?
- **Why it matters:** A backfill can starve the n8n workflows (PRD risk 6). REQ-011 needs a configurable reserve.
- **Proposed default:** AIAD uses at most 50% of the remaining quota per window; backfills run outside 08:00-18:00 CET when possible; reconciliation runs at 02:00 CET.
- **When:** Gate 2.

### OQ-15: Live lookup results and chat history retention
- **Question:** Live lookups fetch data that AIAD must not store (for example HubSpot contact details). The chat history is saved (LangGraph checkpointer). May live results stay in the saved history? How long are chat sessions kept? Who can see a session?
- **Why it matters:** Saving live results in the chat history can store "never store" data.
- **Proposed default:** Sessions are private to their owner. Chat history is kept for 12 months (same as the audit log). Live lookup results are kept in the session only as part of the answer text; never-store fields (for example contact personal details beyond name and company) are not written to the history.
- **When:** Gate 2.

### OQ-16: Dashboard sharing rights
- **Question:** When a Management user shares a personal dashboard within management, can recipients edit it or only view it?
- **Why it matters:** It affects the data model and the UI.
- **Proposed default:** View-only; recipients can copy it to their own dashboards.
- **When:** Sprint 2.

### OQ-17: AI caps: values, behaviour and fair share
- **Question:** What are the first monthly token and cost caps per tenant? What happens at the cap (warn, block, allow Admin override)? How is the "fair share" of the provider limit defined?
- **Why it matters:** REQ-060 and REQ-081 need testable behaviour.
- **Proposed default:** Admins set the values (no default value from the analyst). Warning to Admins at 80%; at 100% new questions are blocked with a message until the next month or until an Admin raises the cap. Fair share: equal share per active tenant under contention.
- **When:** Sprint 2.

### OQ-18: Content of the Capacity and Delivery dashboard
- **Question:** Appendix B defines the Management Overview and Client 360, but not the Capacity and Delivery dashboard. What must it show?
- **Why it matters:** It is a Must dashboard and part of success criterion 5.
- **Proposed default:** Utilization and billable ratio per person and per team, booked versus available hours, and delivery health (overdue issues, sprint completion, open bugs) per project (REQ-031).
- **When:** Sprint 1 (with management's question set).

### OQ-19: Who sets risk thresholds and margin targets
- **Question:** Who changes the "project at risk" thresholds and sets margin targets: Management users or Admins? Per tenant or per project?
- **Why it matters:** Margin targets are business data; Admins have no business-data access. The margin rule cannot run without a target.
- **Proposed default:** Management users set thresholds per tenant and margin targets per project. The margin rule is inactive for projects without a target.
- **When:** Sprint 2.

### OQ-20: How to measure the performance targets
- **Question:** For "dashboards load in under 2 seconds" and "AI answers typically 15 seconds": which percentile, which data volume, which load, and where is it measured?
- **Why it matters:** Without a method the targets are not testable.
- **Proposed default:** p95 full page load (data visible) under 2 s on a Production-sized environment with 24 months of data and 50 simulated concurrent users; AI median 15 s and maximum 30 s over the evaluation set (REQ-071 to REQ-073).
- **When:** Gate 2.

### OQ-21: TeamOS pages in the index and the initial excluded list
- **Question:** Which TeamOS pages does the index include (PRD "not decided yet")? Which pages are on the initial excluded list for each tenant?
- **Why it matters:** The index is a Must for Sprint 1, and HR pages must never enter AIAD.
- **Proposed default:** Index client pages and process/knowledge pages that are shared with the integration. The initial excluded list holds all HR pages; management names them per tenant before the first TeamOS sync.
- **When:** Sprint 1 (before the first TeamOS sync).

### OQ-22: Lawful basis for per-person metrics
- **Question:** AIAD shows utilization, billable ratio and hours per person to management. Is a data protection impact assessment (DPIA), a check by the data protection officer, or employee information (or works council involvement, if one exists) needed for Code Invention, EW-Tec and futurebrains?
- **Why it matters:** Per-person performance data is personal data about employees and can count as employee monitoring. The n8n workflows already use the data, but AIAD is a new purpose. If the answer limits per-person views, success criterion 5 and REQ-029/REQ-031 change.
- **Answer (Tech Lead, 2026-11-10):** The legal basis for per-person utilization and hours will be checked. The owner and the date are still open.
- **Proposed default:** The check covers all three tenants (Code Invention, EW-Tec, futurebrains). It must be done before the first real sync of personal data (Code Invention, Sprint 1). The PII inventory (REQ-077) is the input. Until the check is done, connectors sync no real personal data. The Tech Lead records the owner and the date in the Gate 1 notes, or as soon as they are known.
- **When:** **Confirmed** (no longer blocks Gate 1 if the Tech Lead accepts the condition above). Owner and date: TBD, before the first real sync of personal data.

### OQ-23: Users in two or more tenants
- **Question:** Orges Avdiu is Admin in the Code Invention and EW-Tec tenants (and possibly futurebrains, OQ-03). How does a user who belongs to two or more tenants work?
- **Why it matters:** A session with two tenant contexts breaks the row-level security model.
- **Proposed default:** One active tenant per session, with a tenant switch in the header (REQ-051).
- **When:** Gate 2.

### OQ-24: Supported browsers and screen size
- **Question:** Which desktop browsers and minimum screen width must AIAD support?
- **Why it matters:** The test matrix and the layout depend on it.
- **Proposed default:** Current versions of Microsoft Edge, Google Chrome and Mozilla Firefox; minimum width 1280 px.
- **When:** Sprint 1.

### OQ-25: Languages that the AI must support
- **Question:** "The AI replies in the user's language". Which languages must the evaluation cover?
- **Why it matters:** Test effort and quality targets depend on it.
- **Proposed default:** English and German in the evaluation set; other languages best effort.
- **When:** Sprint 2.

### OQ-26: Live lookups: MCP or API
- **Question:** Live lookups depend on the MOCO MCP feature (one-time login must hold unattended) and the Atlassian Rovo MCP server (token login). If either does not work, is the source API an accepted fallback?
- **Why it matters:** REQ-039 is a Must. The MCP paths depend on admins outside the team.
- **Proposed default:** Yes. Use the source API with the read-only service account when MCP is not available.
- **When:** Sprint 1.

### OQ-27: Alert channel and thresholds
- **Question:** Where do alerts to IT Operations go (email, Teams channel, other), and what are the thresholds (for example disk usage)?
- **Why it matters:** REQ-063 needs a target and a threshold to be testable.
- **Proposed default:** Email to IT Operations; disk alert at 80% usage; alert on every container restart and on every failed sync run.
- **When:** Gate 2.

### OQ-28: Time zone, currency and calendar for metrics
- **Question:** Which time zone defines a day and a month? Which currency? Do Code Invention, EW-Tec and futurebrains use the same currency?
- **Why it matters:** Period boundaries and amounts change the KPIs.
- **Proposed default:** Europe/Berlin time zone; amounts in the currency of the MOCO and HubSpot account per tenant, with no conversion.
- **When:** Sprint 1.

### OQ-29: Claude and GitHub data detail
- **Question:** If the Tech Lead confirms 4.8 after Sprint 1: which Claude usage data (per user, per project, per day) and which GitHub fields are needed, and which access (API key, GitHub App) does each tenant give?
- **Why it matters:** The data inventory has no rows for these sources yet.
- **Proposed default:** Daily usage and cost per workspace and user for Claude; repository, pull request (author, dates, state) and commit (author, date, repository) for GitHub; no code content stored.
- **When:** After Sprint 1 (with the 4.8 decision).

### OQ-30: Production protection on GitHub Free
- **Question:** On GitHub Free, private repositories have no branch protection, no enforced CODEOWNERS and no required reviewers. PRD section 7 assumes branch protection on `main` and `development` and CODEOWNERS review by IT Operations. How do we protect production?
- **Why it matters:** Since commit 5c81602, GitHub Actions deploys over SSH with per-environment forced-command deploy keys (`AIAD_DEPLOY_KEY`). Anyone who can change a workflow on `main` can use the Production key. `risk:high` merges need the Tech Lead. Without enforcement, these are rules only.
- **Proposed default:** Decide at Gate 2 between a paid plan (GitHub Team, which enforces branch protection, CODEOWNERS and environment reviewers on private repositories) and compensating controls on Free: (A) an actor guard in the production deploy workflow, so only `orges-ci` can start it; (D) a separate production VM before go-live (PRD: "if possible before go-live"); the server-side controls in PRD section 7 (forced-command keys, IT Operations owns `compose.yaml` and `.env`); the Tech Lead reviews every change to `.github/workflows/` and `deploy/` by hand; an ADR records the residual risk.
- **When:** Gate 2.

### OQ-31: Dedicated GitHub bot account for agent PRs
- **Question:** Who creates the dedicated GitHub bot account that the agents use to open PRs, and when?
- **Why it matters:** GitHub does not let a PR author approve their own PR. If agents use the Tech Lead's account, the Tech Lead cannot approve `risk:high` PRs (PRD section 7).
- **Proposed default:** The Tech Lead creates the bot account with a narrowly scoped token before Sprint 1 starts.
- **When:** Before Sprint 1 (Gate 3).

### OQ-32: Staging deploy schedule
- **Question:** PRD section 7 says Staging deploys "daily at 05:00 UTC". The current `promote-staging` workflow runs Monday to Friday (`0 5 * * 1-5`). Which is correct?
- **Why it matters:** The PRD and the workflow disagree.
- **Proposed default:** Keep Monday to Friday at 05:00 UTC plus on demand (`main` changes only through release PRs) and update the PRD wording.
- **When:** Gate 2.

### OQ-33: Personal data in uploads and upload retention
- **Question:** Uploads can contain any columns, including personal data that the never-store list forbids. Must AIAD block such columns? How long does AIAD keep the original file?
- **Why it matters:** The never-store rules apply in every environment (REQ-077), but uploads bypass the connector inventory.
- **Proposed default:** The mapping step (REQ-047) lets the user drop columns, and AIAD warns about columns whose names match never-store fields (IBAN, birthday, address, salary). The original file is deleted after the mapping is confirmed; only mapped rows are kept until replaced.
- **When:** Gate 2.

### OQ-34: Retention and deletion of synced data
- **Question:** Apart from the audit log (12 months), how long does AIAD keep synced data, raw payloads and indexed text? What happens when a person leaves the company or a tenant stops using AIAD?
- **Why it matters:** GDPR storage limitation. The PRD sets a 24-month backfill but no retention.
- **Proposed default:** Keep data while the source keeps it (reconciliation removes deletions); keep a rolling 24 months plus the current year for metrics; delete all tenant data within 30 days after a tenant leaves.
- **When:** Gate 2.

### OQ-35: futurebrains inside the Code Invention tenant
- **Question:** futurebrains is part of the Code Invention tenant. Must dashboards filter or split by company (Code Invention versus futurebrains)?
- **Why it matters:** It can add a dimension to the data model and the global filters (REQ-027).
- **Answer (Tech Lead, 2026-11-10):** futurebrains is its own tenant, separate from Code Invention. No company dimension inside a tenant is needed. Follow-up: OQ-43.
- **When:** Answered.

### OQ-36: Timeline
- **Question:** The PRD plans three 10-working-day sprints from around 2026-11-10 and go-live mid to late December, but Gates 1 to 3 must pass first. Is go-live after the holidays acceptable if the gates take longer, and who does UAT in the holiday period?
- **Why it matters:** UAT and the Team Lead's go-live approval fall in the last two weeks of December.
- **Proposed default:** Keep the order of priority cuts (PRD section 4); plan UAT for the week of 2026-12-14; move go-live to January 2027 if UAT is not complete.
- **When:** Gate 3.

### OQ-37: Session lifetime
- **Question:** How long does a session last, and after how much idle time does AIAD sign the user out?
- **Why it matters:** Security baseline for REQ-050 and REQ-068.
- **Proposed default:** 8 hours absolute, 60 minutes idle, aligned with the Entra ID conditional access policies of IT Operations.
- **When:** Gate 2.

### OQ-38: Security review of the production endpoint
- **Question:** Who does the security review of the production endpoint (PRD 4.11), and what does it cover?
- **Why it matters:** It is a go-live condition (REQ-064). Penetration testing is out of scope, so the review scope must be clear.
- **Proposed default:** IT Operations (Eshref Shala) reviews TLS, headers, exposed ports and paths, authentication on every route, and the OWASP Top 10 checklist results; findings rated high or critical block Gate 4.
- **When:** Gate 2.

### OQ-39: Owner and date for the "not decided yet" items
- **Question:** Who decides, and by when, on the PRD's "not decided yet" items: offers and resource planning data, Jira story points and cycle time, history beyond 24 months? (TeamOS index pages: OQ-21.)
- **Why it matters:** These items have no requirement yet. A late decision becomes a change request.
- **Proposed default:** Management decides at the Sprint 1 review; each item that comes in is a change request.
- **When:** Sprint 1.

### OQ-40: Production deploy trigger
- **Question:** PRD section 7 (revised in commit 5c81602) proposes `deploy.yml`, which deploys Production on every push to `main`. `CLAUDE.md` says Production deploys only through the gated `deploy-prod` workflow after Tech Lead approval and Gate 4. Which applies?
- **Why it matters:** With an automatic deploy, every merge into `main` reaches Production, also before Gate 4. On GitHub Free, nothing enforces review before that merge (OQ-30).
- **Proposed default:** Manual deploy only: `deploy-prod.yml` on `workflow_dispatch`, started by `orges-ci` after Gate 4 (the PRD allows this option). Pushes to `main` build the image and deploy Staging only.
- **When:** Gate 2.

### OQ-41: Dev and Staging environments from Sprint 1
- **Question:** The revised PRD sets up Production first and adds Dev and Staging "when the team needs them". Can IT Operations provide Dev and Staging (folders, databases, `.env` files, deploy keys, subdomains) before Sprint 1?
- **Why it matters:** The delivery flow deploys Dev on every merge to `development` and Staging daily from `main`. `/qa` and UAT run against them. Without them, the first deploy is Production.
- **Proposed default:** Dev and Staging are ready before Sprint 1 starts; Production is set up later, before Gate 4.
- **When:** Gate 2.

### OQ-42: SSH open to the internet for the deploy user
- **Question:** The revised PRD opens SSH to the internet for the deploy user (forced-command key, banning of failed logins). Do you accept this, or do you prefer an allow-list or a tunnel?
- **Why it matters:** It widens the VM's attack surface compared with the earlier design (SSH from the office network only). GitHub-hosted runners have changing IP addresses, so an allow-list needs GitHub's published IP ranges or another path.
- **Proposed default:** Accept with key-only login, the forced command per environment, no other user from outside, banning of failed logins, and a check in the endpoint security review (OQ-38). Record the decision in the hosting ADR.
- **When:** Gate 2.

### OQ-43: futurebrains source accounts: own or shared with Code Invention
- **Question:** Does futurebrains have its own MOCO, Jira, TeamOS and HubSpot accounts, or does it share accounts with Code Invention? If it shares an account, how does AIAD tell futurebrains records from Code Invention records (for example by MOCO team, client or Jira project)?
- **Why it matters:** Each tenant has its own connectors and credentials (PRD section 3). If futurebrains shares a source account with Code Invention, one connector must split records between two tenants, and a wrong split leaks data across tenants. This changes the connector and data model design at Gate 2.
- **Proposed default:** None that the analyst can set. If accounts are shared, the Architecture phase designs a per-record tenant rule and the isolation tests (REQ-066) cover it.
- **When:** Gate 2.

### OQ-44: Dates for the EW-Tec and futurebrains onboarding, and a change request
- **Question:** When do EW-Tec and futurebrains follow Code Invention: before the December go-live, or after it? Does the third tenant need a change request under PRD section 9 (approved by the Team Lead and the lead developer)?
- **Why it matters:** The plan has a single developer and a December go-live (OQ-36). A third tenant adds onboarding, UAT, metric approval and isolation tests. The success criteria are true only when all three tenants meet them.
- **Proposed default:** Code Invention goes live on the current plan. EW-Tec and futurebrains are onboarded after the Code Invention go-live, one after the other, on dates that the Tech Lead sets at Gate 3. Raise a change request for the third tenant with Gate 1, so that the Team Lead (Xhelal Jashari) approves the added scope.
- **When:** Change request: with Gate 1. Dates: Gate 3.
