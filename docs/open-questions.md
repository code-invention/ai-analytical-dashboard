# Open questions: AIAD Discovery

- **Source:** `docs/prd.md`, `project/project.yaml`, `CLAUDE.md`, `docs/ai-usage-policy.md`
- **Author:** product-analyst, 2026-11-09, updated 2026-11-10 with the Tech Lead's decisions (three tenants, rollout order) and answers (OQ-01, OQ-03, OQ-04, OQ-22, OQ-43, OQ-44), and on 2026-11-30 with the Management decision on the MOCO scope (OQ-45 to OQ-49) and the Tech Lead's answers of the same day (OQ-45 to OQ-50), and on 2026-12-07 with the questions on the Data sources page (OQ-51 to OQ-57) and the Tech Lead's answers of the same day (all option (a)), and on 2026-12-17 with the decisions on Asana and the sign-in connections (OQ-58, OQ-59; main session). **Answers by:** Tech Lead (Orges Avdiu), through the Orchestrator.
- **Requirements:** `docs/requirements.md` (REQ IDs below).

Each question has: why it matters, a proposed default, and when it must be answered.
**Blocks Gate 1** means the scope cannot be approved without an answer or an explicit acceptance of the default.
Other questions can wait for Gate 2 (Architecture), Gate 3 / Sprint 1, or a later sprint. Until an answer exists, the team uses the proposed default.
**Before onboarding** means the answer is needed before the EW-Tec or futurebrains tenant gets real data (REQ-085), not before Gate 1.

**Tech Lead decisions of 2026-11-10:** (1) futurebrains is a third tenant, separate from Code Invention, with the same rules as EW-Tec. (2) Rollout order: Code Invention first, with only the sources where real data access is available; EW-Tec and futurebrains follow. (3) The lawful basis for per-person utilization and hours is confirmed (OQ-22). (4) No cost command is available; spend is recorded in tokens (`docs/metrics.md`).

## Summary

| # | Topic | When | Related |
| --- | --- | --- | --- |
| OQ-01 | Real data outside production; EW-Tec and futurebrains written agreements | **Answered 2026-11-10** (real Code Invention data confirmed; no written agreements); ADR at Gate 2 | REQ-078, REQ-051, REQ-085 |
| OQ-02 | App secrets in `/opt/stacks/aiad-<env>/.env` (ADR) | Gate 2 | REQ-070, REQ-002 |
| OQ-03 | UAT owner, metric approver and first users for EW-Tec and futurebrains | **Answered 2026-11-10** (COO for Code Invention; EW-Tec and futurebrains contacts: before onboarding) | REQ-020, REQ-065, REQ-085 |
| OQ-04 | Which sources each tenant connects (Code Invention first) | **Answered 2026-11-10** for Code Invention (MOCO, Jira, TeamOS; HubSpot later); EW-Tec and futurebrains: before onboarding | REQ-003 to REQ-006, REQ-046, REQ-085 |
| OQ-05 | Audit log content visible to Admins without Management | Gate 2 | REQ-056, REQ-053 |
| OQ-06 | How metric approval is recorded; "draft" label | Sprint 1 | REQ-019, REQ-020 |
| OQ-07 | Open details in the draft metric definitions | End of Sprint 1 | REQ-019 |
| OQ-08 | Jira comments: indexed or fetched live | Sprint 1 | REQ-023, REQ-039 |
| OQ-09 | OpenAI EU eligibility and fallback | **Answered 2026-11-10** (standard OpenAI API, no EU project); **changed 2026-11-16** (OpenAI EU projects, ADR-005 amendment) | REQ-079 |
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
| OQ-22 | Lawful basis for per-person metrics (DPIA, employee information) | **Answered 2026-11-10** (lawful basis confirmed) | REQ-029, REQ-031, REQ-077 |
| OQ-23 | Users in two or more tenants | Gate 2 | REQ-051 |
| OQ-24 | Supported browsers and screen size | Sprint 1 | REQ-083 |
| OQ-25 | Languages that the AI must support | Sprint 2 | REQ-035 |
| OQ-26 | Live lookups: MCP or API | Sprint 1 | REQ-039 |
| OQ-27 | Alert channel and thresholds | Gate 2 | REQ-063 |
| OQ-28 | Time zone, currency and calendar for metrics | Sprint 1 | REQ-019 |
| OQ-29 | Claude and GitHub data detail | After Sprint 1 | REQ-044, REQ-045 |
| OQ-30 | Production protection on GitHub Free | Gate 2 | REQ-064 |
| OQ-31 | Dedicated GitHub bot account for agent PRs | **Answered 2026-11-10** (no bot account; restricted agent token and the Tech Lead's merge as the approval, ADR-014) | — |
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
| OQ-43 | futurebrains source accounts: own or shared with Code Invention | **Answered 2026-11-10** (own accounts) | REQ-002 to REQ-006, REQ-051, REQ-085 |
| OQ-44 | Dates for the EW-Tec and futurebrains onboarding; change request for the third tenant | **Answered 2026-11-10** (no change request; no fixed dates) | REQ-085 |
| OQ-45 | MOCO user fields: meaning of "roles"; email, ID and active flag as link keys | **Answered 2026-11-30** (defaults kept) | REQ-003, REQ-018 |
| OQ-46 | MOCO time entry project (ID and name) on the client and project mapping screen | **Answered 2026-11-30** (yes) | REQ-017, REQ-030, SC4 |
| OQ-47 | MOCO area config: who changes it, and deletion of data from a switched-off area | **Answered 2026-11-30** (a: delivery team with the `aiad moco-areas` CLI; b: no deletion) | REQ-086, REQ-077, REQ-009 |
| OQ-48 | Evaluation questions on the deferred MOCO metrics | **Answered 2026-11-30** (expected answer "no data yet") | REQ-041, REQ-080 |
| OQ-49 | PRD and gate records for the MOCO scope of 2026-11-30 | **Answered 2026-11-30** (PRD updated; dated note in Gate 1) | REQ-003, REQ-019, SC2, SC4, SC5 |
| OQ-50 | MOCO contacts: live lookup without sync (AIAD-167) | **Answered 2026-11-30** (live lookup allowed; nothing stored) | REQ-003, REQ-039, OQ-26 |
| OQ-51 | First import inside business hours: the "Start now" rule against OQ-14 | **Answered 2026-12-07** (a: "Start now" for the first import only; quota share and priority apply) | REQ-092, REQ-011, REQ-012, OQ-14 |
| OQ-52 | Whose account gives the access: service user or the Admin's own account | **Answered 2026-12-07** (a: read-only service user) | REQ-002, REQ-089, REQ-096, REQ-097 |
| OQ-53 | "Remove access": what happens to the stored data of the source | **Answered 2026-12-07** (a: "Remove access" keeps the data) | REQ-095, REQ-077, OQ-47 |
| OQ-54 | "Review clients": the rule for names that look alike | **Answered 2026-12-07** (a: normalised look-alike match) | REQ-093, REQ-017 |
| OQ-55 | Accessibility level: WCAG 2.1 AA (REQ-076) or WCAG 2.2 AA | **Answered 2026-12-07** (a: WCAG 2.1 AA plus 2.2 criteria 2.4.11, 2.5.8, 3.3.8 on the new page) | REQ-076, REQ-087 to REQ-097 |
| OQ-56 | PRD update and priorities for the staged access methods | **Answered 2026-12-07** (a: dated PRD note; REQ-087 to REQ-095 Must, REQ-096 Should, REQ-097 Could) | REQ-096, REQ-097, PRD 4.11 and A.2 |
| OQ-57 | Registration of the OAuth apps and their app secrets | **Answered 2026-12-07** (a: one Notion public integration, one redirect URI per environment) | REQ-096, REQ-097, ADR-009 |
| OQ-58 | Asana and the sign-in connections: decisions D1 to D6 of the design document | **Answered 2026-12-17** (the recommendation of each decision applies; the merge of the specification PR confirms it). **D1 changed 2026-12-23:** Asana tasks go into the shared model, with a metric and dashboard figures | REQ-097 to REQ-100, ADR-009 |
| OQ-59 | Priority of REQ-097 to REQ-100 | Before the first build task of these requirements merges. Proposed: Should | REQ-097 to REQ-100, PRD 4.1 and A.2 |

**Blocking Gate 1:** none. The Tech Lead answered OQ-01, OQ-03, OQ-04 and OQ-22 on 2026-11-10.

**Before onboarding** of EW-Tec and of futurebrains: the named contact (OQ-03), the connected sources (OQ-04 part b), the Entra setup (OQ-11) and the excluded-pages list (OQ-21). These items do not block Gate 1.

## Questions

### OQ-01: Real data outside production and the written agreements of EW-Tec and futurebrains
- **Question:** PRD section 5 uses real data in Dev, Staging and Production (`client_data_allowed: true`). `CLAUDE.md` says "synthetic data outside production", and `docs/ai-usage-policy.md` section 2 requires the client's written agreement before real client data is shown to agents. Do you confirm the exception for Code Invention? Are written agreements of EW-Tec and futurebrains needed?
- **Why it matters:** It is a direct conflict between the PRD and the team rules. EW-Tec and futurebrains are separate companies and separate tenants.
- **Answer (Tech Lead, 2026-11-10):** Confirmed. Real Code Invention data is used in Dev and Staging; an ADR records the exception at Gate 2. EW-Tec and futurebrains need no written agreement: Code Invention already works with both companies, and they know about AIAD. Real data never goes into the repository, tests, tickets or logs. By default, agents and E2E test accounts do not access real tenant data. The Tech Lead may permit an agent to see real data for a specific task, case by case; the permission is recorded on the task. For the written-consent clause in `docs/ai-usage-policy.md` section 2, the Tech Lead's per-task permission is the decision on record.
- **Tech Lead decision (Orges Avdiu, 2026-11-10), GDPR:** Code Invention, EW-Tec and futurebrains collaborate and have permission to use the data. This project produces no GDPR paperwork of any kind, also with the AI provider: no named lawful basis, no DPIA and no DPA with any party. The Tech Lead owns this decision.
- **When:** Answered. ADR at Gate 2 (REQ-078).

### OQ-02: App secrets in `/opt/stacks/aiad-<env>/.env` on the VM
- **Question:** Do you approve an ADR for app secrets in `/opt/stacks/aiad-<env>/.env` on the VM, managed by IT Operations (PRD section 7, revised in commit 5c81602)?
- **Why it matters:** `CLAUDE.md` and the AI usage policy say "secrets live only in GitHub or Azure environment secrets". The PRD design is an exception. It also affects where Admin-entered source credentials (REQ-002) are stored.
- **Proposed default:** Accept the exception with an ADR at Gate 2: `.env` files owned by the deploy user with mode 600, no secret in the Compose file or images, rotation at handover, and source credentials that Admins enter stored encrypted in the database with the key in the `.env` file.
- **When:** Gate 2.

### OQ-03: UAT owner, metric approver and first users for EW-Tec and futurebrains
- **Question:** Who does UAT, approves metric definitions and signs off for each tenant? Who are the first Management and Admin users of EW-Tec and futurebrains? Is Orges Avdiu Admin in the futurebrains tenant?
- **Why it matters:** Every success criterion must be true for all three tenants (PRD section 10). Tenant isolation means a Code Invention user may not see EW-Tec or futurebrains data.
- **Answer (Tech Lead, 2026-11-10):** The COO (Mendim Mustafa) is the UAT owner and metric approver for Code Invention. EW-Tec and futurebrains need no formal signed sign-off document. Their contacts (and their first Management and Admin users) are named before their onboarding (REQ-085).
- **When:** Answered. Names for EW-Tec and futurebrains: before onboarding.

### OQ-04: Which sources each tenant connects
- **Question:** (a) Which Code Invention sources have real data access now? (b) Which sources do EW-Tec and futurebrains each connect, and which of their tools come in only through uploads?
- **Why it matters:** Success criterion 2 requires all four sources for all three tenants. The Sprint 1 connector order and the scope of each tenant depend on the answer.
- **Answer (Tech Lead, 2026-11-10):** (a) Code Invention has real data access now to MOCO, Jira and TeamOS. HubSpot follows when access exists.
- **Proposed default for (b):** EW-Tec and futurebrains each connect the sources they use and share; the others come in through uploads, and success criterion 2 applies to each of them only for the connected sources.
- **When:** (a) answered. (b) before onboarding of each tenant.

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
- **MOCO scope (Management, 2026-11-30):** The parts on available hours, budget burn, revenue and margin are deferred with their metrics (REQ-019). The parts on overdue Jira issues and bug age stay open.

### OQ-08: Jira comments: indexed or fetched live
- **Question:** PRD 4.4 names "Jira issue descriptions and comments" for the index. The data inventory (section 6) says comments are "fetch live" and only summaries and descriptions are indexed. Which applies?
- **Why it matters:** Comments can contain personal data. Indexing them stores them.
- **Proposed default:** Follow the data inventory: index summaries and descriptions only (REQ-023, Could). Fetch comments live (REQ-039).
- **When:** Sprint 1.

### OQ-09: OpenAI EU eligibility and fallback
- **Question:** Is the Code Invention OpenAI organization eligible for EU data residency? If not, do we switch to Azure OpenAI in an EU region?
- **Why it matters:** All AI features (Sprint 2) and embeddings for the index (Sprint 1) send business data to the provider. The provider affects architecture and token cost at Gate 2.
- **Proposed default:** Confirm eligibility before Gate 2. If it is not confirmed before Sprint 2, use Azure OpenAI in an EU region through the provider-agnostic model layer (REQ-079). Embeddings for the Sprint 1 index use the same EU provider; no non-EU embedding call.
- **When:** Gate 2; final confirmation before Sprint 2.
- **Answer (Tech Lead decision at Gate 2, 2026-11-10):** use the standard OpenAI API now. No EU project request.
- **Changed answer (Tech Lead decision, 2026-11-16; ADR-005 amendment):** use OpenAI EU projects (data and inference residency Europe) with the endpoint `https://eu.api.openai.com/v1` in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). Use only EU-eligible models and endpoints. EU projects cost 1.1 times the global rate for models released on or after 2026-03-05. Azure OpenAI in an EU region stays the fallback.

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
- **MOCO scope (Management, 2026-11-30):** Margin targets and the budget burn and margin rules are deferred (REQ-032). The thresholds of the Jira rules stay open.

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
- **Why it matters:** Per-person performance data is personal data about employees and can count as employee monitoring. If the answer limits per-person views, success criterion 5 and REQ-029/REQ-031 change.
- **Answer (Tech Lead, 2026-11-10):** Confirmed. The data may be used; the lawful basis is confirmed. No owner, date or Gate 1 condition remains open. The PII inventory (REQ-077) and the never-store rules still apply.
- **Tech Lead decision (Orges Avdiu, 2026-11-10), GDPR:** Code Invention, EW-Tec and futurebrains collaborate and have permission to use the data. This project produces no GDPR paperwork of any kind, also with the AI provider: no named lawful basis, no DPIA and no DPA with any party. The Tech Lead owns this decision.
- **When:** Answered.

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
- **When:** Answered.
- **Answer (Tech Lead, 2026-11-10):** no bot account. Agents use a restricted fine-grained token of `orges-ci`, and the Tech Lead's merge is the approval of a `risk:high` PR (ADR-014, accepted 2026-11-11; set-up in AIAD-99).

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
- **Question:** Does futurebrains have its own MOCO, Jira, TeamOS and HubSpot accounts, or does it share accounts with Code Invention?
- **Why it matters:** A shared account would need one connector that splits records between two tenants.
- **Answer (Tech Lead, 2026-11-10):** futurebrains has its own source accounts. No shared connector and no record splitting is needed.
- **When:** Answered.

### OQ-44: Dates for the EW-Tec and futurebrains onboarding, and a change request
- **Question:** When do EW-Tec and futurebrains follow Code Invention? Does the third tenant need a change request under PRD section 9?
- **Why it matters:** The plan has a single developer and a December go-live (OQ-36).
- **Answer (Tech Lead, 2026-11-10):** No change request is needed. There are no onboarding dates: AIAD is an internal project, and there is no deadline pressure for the EW-Tec and futurebrains onboarding.
- **When:** Answered.

### OQ-45: MOCO user fields after the scope change
- **Question:** Management names the MOCO user fields "names, teams, roles". What does "roles" mean: the MOCO permission role, or a job role? May AIAD also keep the MOCO user ID, the email and the active flag?
- **Why it matters:** REQ-018 matches people across Entra ID, MOCO and Jira by company email. Without the email, the MOCO match fails. Without the ID, time entries cannot point to a person. Without the active flag, people who left stay in the per-person views.
- **Proposed default:** "Role" is the role field that the MOCO user API gives. AIAD keeps the MOCO user ID, email and active flag as link keys only; they show in no widget.
- **Answer (Tech Lead, 2026-11-30):** Keep the proposed defaults.
- **When:** Answered.

### OQ-46: MOCO time entry project on the mapping screen
- **Question:** AIAD no longer syncs MOCO clients and projects. May the mapping screen (REQ-017) link the project ID and name from MOCO time entries to an AIAD project?
- **Why it matters:** Without this link, hours per person do not show per client in Client 360 (REQ-030, SC4), and hours do not show next to the Jira and HubSpot data of a project.
- **Proposed default:** Yes. The mapping screen treats each distinct MOCO project ID from time entries as a MOCO project record with ID and name only. AIAD stores no MOCO client. The client comes from the AIAD registry link.
- **Answer (Tech Lead, 2026-11-30):** Yes. The mapping screen may use the project ID and name from MOCO time entries (REQ-017 has a new criterion).
- **When:** Answered.

### OQ-47: MOCO area config: who changes it, and the data of a switched-off area
- **Question:** (a) Who changes the per-tenant MOCO area config (REQ-086): an Admin on a screen, or the delivery team through a reviewed configuration change? (b) When an area is switched off, does AIAD delete the data that it already stored for that area (for example the clients, invoices and cost rates that the earlier sync stored in Dev and Staging)?
- **Why it matters:** (a) A screen is extra build work; a scope change is a Management decision. (b) REQ-077 says AIAD stores only what it needs. Old data of a switched-off area is data that AIAD does not need.
- **Proposed default:** (a) No Admin screen in v1. The delivery team changes the tenant config through a reviewed `risk:high` change, after a Management decision. (b) Yes. The nightly reconciliation removes the stored records of a switched-off area from `raw`, `core` and `curated`.
- **Answer (Tech Lead, 2026-11-30):** (a) Keep the default: the delivery team changes the config with the `aiad moco-areas` CLI, through a reviewed `risk:high` change, after a Management decision. (b) No, do not delete. "Off" is only the current state; later the project needs all MOCO data. Switching an area off stops the fetch of that area and deletes nothing. The records that AIAD stored before stay. REQ-086 no longer has the deletion criterion; it now says that switching an area off stops the fetch and deletes no stored record.
- **When:** Answered.

### OQ-48: Evaluation questions on the deferred MOCO metrics
- **Question:** Management's question set can contain questions on revenue, margin, utilization, budget burn or unbilled hours. How does the evaluation set (REQ-041, REQ-080) treat them until the scope widens?
- **Why it matters:** The 90% target is measured over the full set. Questions that AIAD cannot answer lower the score.
- **Proposed default:** The questions stay in the set. Their expected answer is that AIAD does not have this data yet (REQ-036: the AI does not guess a number). The original expected answers come back when the scope widens.
- **Answer (Tech Lead, 2026-11-30):** Yes. A question about data that is on hold for now gets the answer "no data yet" (REQ-080 note).
- **When:** Answered.

### OQ-49: PRD and gate records for the MOCO scope of 2026-11-30
- **Question:** Do you update the PRD (sections 1, 4.3, 4.5, 6, 10 and Appendix B) for the MOCO scope? Does the change need a note in the Gate 1 record, or a change request under PRD section 9?
- **Why it matters:** The PRD is the source of `docs/requirements.md`. Today the PRD still names the deferred metrics and the full MOCO data inventory. Gate 1 approved the earlier scope.
- **Proposed default:** The Tech Lead updates the PRD. A dated note in `project/decisions/gate-1.md` records the narrower scope. No change request, because the change narrows the scope and drops no requirement.
- **Answer (Tech Lead, 2026-11-30):** Yes. The PRD shows the current state in G2, the personas, sections 4.3, 4.5, 6 and 10, and Appendices A and B, with the dated change note "Management MOCO scope 2026-11-30". A dated note section in `project/decisions/gate-1.md` records the scope change. The Gate 1 status, signature and approved content do not change. No change request.
- **When:** Answered.

### OQ-50: MOCO contacts: live lookup without sync (AIAD-167)
- **Question:** MOCO contacts are an excluded area of the MOCO sync (REQ-003). May the AI agent still look up MOCO contact details live (REQ-039, AIAD-167)?
- **Why it matters:** The AIAD-167 brief was narrowed to time entry descriptions only. REQ-039 lists MOCO contact details as live detail.
- **Proposed default:** None. The question came up in the AIAD-167 re-plan.
- **Answer (Tech Lead, 2026-11-30):** Yes. A live lookup is not a sync, and AIAD stores nothing from it. AIAD does not sync or store MOCO contacts, but the agent may look them up live. The MOCO tool uses the MOCO MCP server if the OQ-26 check supports it; otherwise it uses the read-only API.
- **When:** Answered.

### OQ-51: First import inside business hours: the "Start now" rule against OQ-14
- **Question:** OQ-14 (Gate 2 default) says that backfills run outside 08:00–18:00 Europe/Berlin "when possible". The Tech Lead asks for a "Start now" action for the first import (2026-12-07). When may an Admin start an import inside business hours?
- **Why it matters:** A backfill inside business hours uses the API quota that n8n and other tools share (PRD risk 6). Without "Start now", an Admin who connects a source at 09:00 waits 9 hours for data.
- **Options:** (a) "Start now" for the first import of a source only. The quota share of REQ-011 (at most 50% of the remaining quota) and the priority of REQ-012 (incremental syncs first) apply. Later backfills wait for the quiet hours. (b) "Start now" for every import that an Admin starts, also a new import after "Change what to sync". (c) No "Start now": every import waits for the quiet hours.
- **Proposed default and recommendation:** (a). It gives the Admin data on the same day once, and the quota share protects the other tools. REQ-092 uses (a).
- **Answer:** Tech Lead 2026-12-07 via main session: (a). "Start now" is for the first import of a source only. The quota share of REQ-011 and the priority of REQ-012 still apply. Later backfills wait for the quiet hours. REQ-092 follows.
- **When:** Answered.

### OQ-52: Whose account gives the access: service user or the Admin's own account
- **Question:** REQ-002 asks for dedicated read-only service accounts. With an API key, the Admin can paste the key of a service account. With OAuth (REQ-096, REQ-097), the token acts as the person who approves it. Must the Admin approve with the AIAD service user of the tenant, or may the Admin use the Admin's own account?
- **Why it matters:** A token of a person's own account reads everything that this person can read, and it stops working when the person leaves. A service user limits the access to the in-scope data.
- **Options:** (a) Service user. MOCO: an account API key with read-only access. Jira and HubSpot (key or OAuth): the AIAD service user that IT Operations creates (PRD section 7). Notion: the Notion token belongs to the integration, not to a person, so the Admin approves and shares only the pages that AIAD needs. (b) The Admin's own account is allowed for all sources.
- **Proposed default and recommendation:** (a). The help texts of REQ-089 and REQ-097 say so. AIAD cannot check which account a key belongs to, so the rule is a help text and a checklist item, not a technical block.
- **Answer:** Tech Lead 2026-12-07 via main session: (a). A read-only service user. The help texts of REQ-089 and REQ-097 say so; it is a help text and a checklist item, not a technical block.
- **When:** Answered.

### OQ-53: "Remove access": what happens to the stored data of the source
- **Question:** When an Admin removes the access of a source (REQ-095), does AIAD keep or delete the data that it imported from that source?
- **Why it matters:** REQ-077 says that AIAD stores only what it needs. OQ-47 b decided that switching a MOCO area off deletes nothing. A deletion is not reversible: a new connection needs a new 24-month import.
- **Options:** (a) Keep the data. The dashboards show it with the freshness warning of REQ-013. The warning in "Remove access" says that the data stays. (b) Delete the data of the source at the next reconciliation. The warning says so. (c) The warning asks the Admin: keep or delete.
- **Proposed default and recommendation:** (a), the same rule as OQ-47 b. It is the smallest build and is reversible. A deletion stays a reviewed delivery-team task.
- **Answer:** Tech Lead 2026-12-07 via main session: (a). "Remove access" keeps the data. The warning says that the data stays. REQ-095 follows.
- **When:** Answered.

### OQ-54: "Review clients": the rule for names that look alike
- **Question:** The "Review clients" step (REQ-093) gives hints for duplicate spellings. Which rule finds names that look alike?
- **Why it matters:** A rule that is too strict creates duplicate clients. A rule that is too loose joins different clients. The hint changes which records the action selects.
- **Options:** (a) Equal names after AIAD ignores case, spaces, punctuation and a fixed list of legal-form endings (for example GmbH, AG, KG, SE, Ltd, Inc, LLC, "& Co."). Other look-alike names come later from the link suggestions (REQ-017). (b) Option (a) plus a similarity measure with a threshold (for example at most 2 different characters). (c) The AI link suggestions run before the creation and give the hints.
- **Proposed default and recommendation:** (a). It is simple to test and to explain. The link suggestions of AIAD-157 already catch the other cases after the creation.
- **Answer:** Tech Lead 2026-12-07 via main session: (a). A normalised look-alike match: equal names after AIAD ignores case, spaces, punctuation and a fixed list of legal-form endings. REQ-093 follows.
- **When:** Answered.

### OQ-55: Accessibility level: WCAG 2.1 AA (REQ-076) or WCAG 2.2 AA
- **Question:** The request of 2026-12-07 names "WCAG 2.2 AA, existing REQ-076". REQ-076 and PRD section 5 say WCAG 2.1 AA. Which level applies?
- **Why it matters:** WCAG 2.2 AA adds criteria, for example 2.4.11 (focus not obscured), 2.5.8 (target size) and 3.3.8 (accessible authentication: paste must work in the key fields). A change for all pages means a review of every page.
- **Options:** (a) Keep REQ-076 at WCAG 2.1 AA for all pages. The Data sources page and its dialogs also meet 2.4.11, 2.5.8 and 3.3.8 (REQ-089 already asks for paste in secret fields). (b) Raise REQ-076 to WCAG 2.2 AA for all pages (PRD section 5 and the axe rule set change). (c) Keep WCAG 2.1 AA everywhere, and take no WCAG 2.2 criterion into the Data sources page.
- **Proposed default and recommendation:** (a). It covers the WCAG 2.2 risks of the new page and does not reopen the finished pages. Until the answer, the requirements reference REQ-076 (WCAG 2.1 AA).
- **Answer:** Tech Lead 2026-12-07 via main session: (a). REQ-076 stays at WCAG 2.1 AA for all pages. The Data sources page and its dialogs also meet the WCAG 2.2 criteria 2.4.11, 2.5.8 and 3.3.8. REQ-076 and REQ-087 follow.
- **When:** Answered.

### OQ-56: PRD update and priorities for the staged access methods
- **Question:** PRD Appendix A.2 lists the Notion public integration, the Atlassian OAuth app and the HubSpot public app under "Installable connector apps (product phase)". PRD section 4.11 does not describe a guided setup. Do you update the PRD? Which priorities do REQ-096 (Notion OAuth) and REQ-097 (Jira and HubSpot OAuth) get?
- **Why it matters:** The PRD is the source of the requirements. A Must requirement blocks Gate 4; a Should or Could requirement can be cut (priority rule).
- **Options:** (a) The Tech Lead updates PRD 4.11 and A.2 with a dated note "Data sources page 2026-12-07" (the same way as OQ-49). REQ-087 to REQ-095 are Must, REQ-096 is Should, REQ-097 is Could and deferred. No change request. (b) As (a), but REQ-096 is Must. (c) No PRD change; the requirements and this record are enough.
- **Proposed default and recommendation:** (a). The requirements use these priorities, marked "proposed".
- **Answer:** Tech Lead 2026-12-07 via main session: (a). A dated PRD note "Data sources page 2026-12-07" in PRD 4.11 and A.2. The Tech Lead adds it, because the Tech Lead owns `docs/prd.md`; the planning PR of 2026-12-07 lists the text. REQ-087 to REQ-095 are Must, REQ-096 is Should, REQ-097 is Could and deferred. No change request.
- **When:** Answered.

### OQ-57: Registration of the OAuth apps and their app secrets
- **Question:** Notion OAuth (REQ-096) needs a Notion public integration that Code Invention registers, with a client ID, a client secret and the return address of each environment. Who registers it, and is it one integration for all environments or one per environment? The same question comes later for the Atlassian OAuth app and the HubSpot public app (REQ-097).
- **Why it matters:** Without a registered integration, "Connect with Notion" cannot work. The client secret is an app secret (ADR-009): it lives in the environment file, which IT Operations manages. This is a one-time step per environment, not a step per tenant or per connection.
- **Options:** (a) The Tech Lead registers one Notion public integration for Code Invention with the return addresses of Dev, Staging and Production. IT Operations puts the client ID and secret in the environment file of each environment once. (b) One integration per environment, each with its own secret.
- **Proposed default and recommendation:** (a): one registration to maintain. The solution-architect confirms it in the ADR-009 amendment for OAuth tokens.
- **Answer:** Tech Lead 2026-12-07 via main session: (a). One Notion public integration of Code Invention, with one redirect URI per environment (Dev, Staging, Production). IT Operations puts the client ID and the client secret in the environment file of each environment once. The ADR-009 amendment confirms the names.
- **When:** Answered.

### OQ-58: Asana and the sign-in connections: decisions D1 to D6 of the design document
- **Question:** The design document `docs/superpowers/specs/2026-12-17-asana-and-oauth-connections-design.md` (section 11) asks the Tech Lead for six decisions. D1: how far Asana goes now. D2: the account for the sign-in. D3: the HubSpot distribution. D4: the deferral of REQ-097. D5: PKCE. D6: the HubSpot scopes.
- **Why it matters:** The decisions set the scope of REQ-098, the help text of each sign-in, the HubSpot app that the Tech Lead registers, and the rules of the shared OAuth module (ADR-009 Amendment 2026-12-17).
- **Options and recommendation:** see section 11 of the design document. Each decision has one recommendation.
- **Answer:** Tech Lead 2026-12-17 (main session): "start implementing the attached plan". The Tech Lead named no change, so the main session reads this as the approval of the document with the recommendation of each decision. The Tech Lead's merge of the specification PR confirms this reading. A different answer to one decision changes the named requirement before its build task starts.
  - **D1:** Asana connects, imports projects and tasks, keeps them current, and its projects link to clients. Tasks and people in the shared model, a metric and a dashboard figure wait until a tenant says how it works in Asana (REQ-098).
  - **D1, changed 2026-12-23 (Tech Lead, main session):** The main session showed the Tech Lead that a user sees no figure from the Asana tasks after a sync. The Tech Lead said about the scope: "dont base on the prd, asana not being in the prd does not matter, prd is just a document,". The main session then proposed an order of work with five items. Item 2 was to bring Asana to the level of Jira: the tasks in the shared model, the Jira figures unchanged, and the open, completed and overdue tasks for each project. The Tech Lead answered: "start building all of them right here right now, no orchestrator no nothing just develop, open its pr review fix whatever is neccessary and merge to dev". The main session reads this as the decision that Asana tasks go into the shared model now, with an Asana metric and dashboard figures (REQ-098; AIAD-532, AIAD-533). Asana people in the shared model still wait, as D1 says.
    - **Proposed by the main session, not named by the Tech Lead:** (a) the state of a task is its completed flag, not its section; (b) a task of two projects counts in each project, and once in a total. The proposal applies until the Tech Lead confirms or changes it. A change needs a new task.
    - The main session asked the Tech Lead if AIAD stores task names and assignee names. The Tech Lead gave no answer, so the rule of REQ-098 stays: AIAD stores no task name and no person name.
  - **D2:** The account rule stays a help text: "Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company." (REQ-097, REQ-099). It replaces the text of OQ-52 a for the sign-in. The API key path keeps the service user recommendation.
  - **D3:** The HubSpot app has private distribution. Code Invention adds the HubSpot account ID of each tenant to the allow-list of the app at onboarding (10 accounts). The Admin sees no warning.
  - **D4:** REQ-097 is no longer deferred.
  - **D5:** AIAD uses PKCE (S256) for each provider that documents it (ADR-009 Amendment 2026-12-17, item 5).
  - **D6:** The HubSpot app asks for the three sync scopes only (owners, companies, deals). The agent lookup answers "The source is not available." for a tenant with an OAuth access. AIAD adds the lookup scopes only if a tenant needs the lookup.
- **When:** Answered. The merge of the specification PR confirms the answer.

### OQ-59: Priority of REQ-097 to REQ-100
- **Question:** Which priority do REQ-097 (Jira and HubSpot OAuth), REQ-098 (Asana source), REQ-099 (Asana OAuth) and REQ-100 (MOCO guided key) have? REQ-097 was Could while it was deferred (OQ-56 a).
- **Why it matters:** A Must requirement blocks Gate 4. A Should or Could requirement can be cut (priority rule). REQ-097 and REQ-099 also depend on an app registration at Atlassian, HubSpot and Asana, which is an action outside the team.
- **Options:** (a) All four are Should, the same as REQ-096 (Notion OAuth). (b) REQ-098 is Must, because a tenant needs Asana; the other three are Should. (c) All four are Could.
- **Proposed default and recommendation:** (a). The Tech Lead asked for all four, so Could is too low. Must makes the release depend on three app registrations and on a source that no tenant uses today. The requirements use Should, marked "proposed".
- **Answer:** Open.
- **When:** Before the first build task of these requirements merges. Until the answer, the proposed default applies.
