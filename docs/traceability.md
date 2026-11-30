# Requirement traceability (phase 3)

86 requirements, 0 with gaps. Required at this phase: design, tasks.

| REQ | Title | Design | Tasks | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-001 | Define one connector contract for all sources | adr-001-application-stack, adr-007-sync-job-queue-and-outbox, architecture | AIAD-127, AIAD-128, AIAD-129 +1 | backend/tests/sync/test_contract.py, backend/tests/sync/test_outbox.py, backend/tests/sync/test_raw_writer.py +2 | ok |
| REQ-002 | Connect tenant source accounts with read-only service accounts | adr-009-app-secrets-on-the-vm, architecture | AIAD-102, AIAD-130, AIAD-131 +1 | backend/tests/admin/test_credentials.py, backend/tests/connectors/moco/test_people_time.py | ok |
| REQ-003 | Sync MOCO users, absences and time entries | architecture | AIAD-102, AIAD-132, AIAD-133 +3 | backend/tests/connectors/moco/conftest.py, backend/tests/connectors/moco/test_people_time.py, backend/tests/connectors/moco/test_projects_finance.py | ok |
| REQ-004 | Sync Jira issues and sprints for selected projects | architecture | AIAD-102, AIAD-134, AIAD-186 +1 | backend/tests/connectors/jira/test_jira.py | ok |
| REQ-005 | Sync TeamOS project and client page properties | architecture | AIAD-102, AIAD-135, AIAD-136 +1 | backend/tests/connectors/teamos/test_teamos.py | ok |
| REQ-006 | Sync HubSpot companies, deals and owners | architecture | AIAD-102, AIAD-153, AIAD-186 | — | ok |
| REQ-007 | Backfill 24 months of history with resume | architecture | AIAD-132, AIAD-137, AIAD-201 +2 | backend/tests/admin/test_sync_trigger.py, backend/tests/connectors/moco/test_people_time.py, backend/tests/connectors/moco/test_projects_finance.py +1 | ok |
| REQ-008 | Poll sources hourly for incremental updates | architecture | AIAD-128, AIAD-132, AIAD-138 +2 | backend/tests/connectors/moco/test_people_time.py, backend/tests/sync/test_worker.py | ok |
| REQ-009 | Reconcile deleted and out-of-scope records nightly | architecture | AIAD-145, AIAD-154, AIAD-210 | — | ok |
| REQ-010 | Select Jira projects and sync filters per connector | architecture | AIAD-134, AIAD-154, AIAD-155 +1 | backend/tests/connectors/jira/test_jira.py | ok |
| REQ-011 | Respect source rate limits per tenant and source | architecture | AIAD-130, AIAD-137, AIAD-201 +1 | backend/tests/admin/test_budget_policy.py, backend/tests/admin/test_credentials.py, backend/tests/sync/test_budget.py +1 | ok |
| REQ-012 | Prioritize incremental syncs over backfills fairly across tenants | architecture | AIAD-128, AIAD-137 | backend/tests/admin/test_sync_trigger.py, backend/tests/sync/test_backfill.py, backend/tests/sync/test_queue.py +1 | ok |
| REQ-013 | Show sync status and data freshness in the app | architecture | AIAD-156 | — | ok |
| REQ-014 | Receive verified webhooks and fetch the current record | architecture | AIAD-200 | — | ok |
| REQ-015 | Keep polling as backup for webhook sources | adr-007-sync-job-queue-and-outbox, architecture | AIAD-138, AIAD-200, AIAD-269 | — | ok |
| REQ-016 | Store all sources in one canonical tenant-scoped model | adr-003-data-store-and-multi-tenancy, architecture | AIAD-114, AIAD-116, AIAD-117 +5 | backend/tests/db/test_app_tables.py, backend/tests/db/test_core2_policies.py, backend/tests/db/test_core_policies.py +6 | ok |
| REQ-017 | Link clients and projects across sources on a mapping screen | architecture | AIAD-157, AIAD-182, AIAD-191 | — | ok |
| REQ-018 | Link people across Entra ID, MOCO and Jira | architecture | AIAD-139, AIAD-191 | backend/tests/admin/test_people.py | ok |
| REQ-019 | Expose approved metrics as read-only curated views | adr-003-data-store-and-multi-tenancy, architecture | AIAD-140, AIAD-141, AIAD-142 +4 | backend/tests/metrics/test_curated_hours.py, backend/tests/metrics/test_definitions.py | ok |
| REQ-020 | Record management approval of metric definitions | architecture | AIAD-142, AIAD-143, AIAD-150 +1 | backend/tests/metrics/test_definitions.py, frontend/src/features/metrics/metrics.test.tsx | ok |
| REQ-021 | Index TeamOS pages for semantic search | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, architecture | AIAD-103, AIAD-118, AIAD-129 +2 | backend/tests/db/test_core2_policies.py, backend/tests/sync/test_outbox.py | ok |
| REQ-022 | Search knowledge with hybrid retrieval and filters | adr-003-data-store-and-multi-tenancy, architecture | AIAD-158, AIAD-165 | — | ok |
| REQ-023 | Index Jira issue summaries and descriptions | architecture | AIAD-226 | — | ok |
| REQ-024 | Render widgets from one validated JSON spec | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | AIAD-146, AIAD-147, AIAD-148 +2 | backend/tests/dashboards/test_spec.py, frontend/src/widgets/WidgetRenderer.test.tsx | ok |
| REQ-025 | Sort, filter, group, page and export table widgets | architecture | AIAD-192, AIAD-193 | — | ok |
| REQ-026 | Arrange widgets on a drag-and-resize grid | adr-001-application-stack, architecture | AIAD-178, AIAD-179 | — | ok |
| REQ-027 | Filter dashboards by date range and client | architecture | AIAD-147, AIAD-181 | — | ok |
| REQ-028 | Drill down from widgets to records and Client 360 | adr-001-application-stack, architecture | AIAD-194, AIAD-195 | — | ok |
| REQ-029 | View the Management Overview dashboard | architecture | AIAD-152, AIAD-184 | — | ok |
| REQ-030 | View the Client 360 page | architecture | AIAD-182, AIAD-183 | — | ok |
| REQ-031 | View the Capacity and Delivery dashboard | architecture | AIAD-152, AIAD-185 | — | ok |
| REQ-032 | Flag projects at risk with configurable thresholds | architecture | AIAD-227, AIAD-228 | — | ok |
| REQ-033 | Create personal dashboards and share them within management | architecture | AIAD-178, AIAD-180 | — | ok |
| REQ-034 | Set comparison period and target per KPI widget | adr-012-widget-spec-and-charting, architecture | AIAD-146, AIAD-229 | backend/tests/dashboards/test_spec.py | ok |
| REQ-035 | Ask questions in a chat panel with streamed answers | adr-001-application-stack, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | AIAD-113, AIAD-161, AIAD-162 +2 | — | ok |
| REQ-036 | Show metric, freshness and query with every answer | architecture | AIAD-147, AIAD-156, AIAD-161 +4 | — | ok |
| REQ-037 | Answer number questions with metric tools and read-only SQL | adr-001-application-stack, adr-005-ai-provider-and-model-layer, architecture | AIAD-163, AIAD-164, AIAD-173 | — | ok |
| REQ-038 | Answer text questions with knowledge search and entity resolution | adr-005-ai-provider-and-model-layer, architecture | AIAD-165, AIAD-173 | — | ok |
| REQ-039 | Look up live detail that AIAD does not store | architecture | AIAD-133, AIAD-166, AIAD-167 | — | ok |
| REQ-040 | Keep chat sessions and pending approvals across restarts | adr-001-application-stack, architecture | AIAD-159, AIAD-161, AIAD-162 +4 | — | ok |
| REQ-041 | Run the AI evaluation set on every deploy | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | AIAD-110, AIAD-111, AIAD-172 +2 | deploy/tests/test_deploy.py | ok |
| REQ-042 | Preview AI-proposed widgets in the chat | adr-012-widget-spec-and-charting, architecture | AIAD-175, AIAD-177 | — | ok |
| REQ-043 | Apply AI widgets only after user approval | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | AIAD-176, AIAD-177 | — | ok |
| REQ-044 | Sync Claude usage and cost data | adr-007-sync-job-queue-and-outbox, architecture | AIAD-188, AIAD-189 | — | ok |
| REQ-045 | Sync GitHub repositories, pull requests and commits | adr-007-sync-job-queue-and-outbox, architecture | AIAD-188, AIAD-190 | — | ok |
| REQ-046 | Upload CSV and XLSX files | architecture | AIAD-196, AIAD-199 | — | ok |
| REQ-047 | Confirm the AI-proposed column mapping of an upload | adr-005-ai-provider-and-model-layer, architecture | AIAD-197, AIAD-199, AIAD-230 | — | ok |
| REQ-048 | Replace a dataset by uploading it again | architecture | AIAD-198 | — | ok |
| REQ-049 | Use uploaded data in dashboards and AI answers | adr-006-ai-agent-framework, adr-012-widget-spec-and-charting, architecture | AIAD-171, AIAD-180, AIAD-198 +1 | — | ok |
| REQ-050 | Sign in with Microsoft Entra ID | adr-001-application-stack, adr-004-authentication-and-authorization, architecture | AIAD-101, AIAD-122, AIAD-123 +3 | backend/tests/auth/test_login.py, backend/tests/auth/test_return_to.py, backend/tests/auth/test_session.py +5 | ok |
| REQ-051 | Set up the Code Invention, EW-Tec and futurebrains tenants | adr-004-authentication-and-authorization, adr-008-real-data-outside-production, architecture | AIAD-101, AIAD-116, AIAD-124 +3 | backend/tests/auth/test_roles.py, backend/tests/db/test_app_tables.py, frontend/e2e/auth.spec.ts +1 | ok |
| REQ-052 | Assign roles from Entra ID groups per tenant | adr-004-authentication-and-authorization, architecture | AIAD-101, AIAD-122, AIAD-124 +4 | backend/tests/auth/test_login.py, backend/tests/auth/test_roles.py, backend/tests/auth/test_session.py +3 | ok |
| REQ-053 | Restrict the Admin role to configuration only | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | AIAD-117, AIAD-125, AIAD-133 +3 | backend/tests/auth/test_guards.py, backend/tests/connectors/moco/test_projects_finance.py, backend/tests/db/test_core2_policies.py +1 | ok |
| REQ-054 | Prepare inactive roles and prove their scope with test users | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, architecture | AIAD-126, AIAD-151 | frontend/src/routes/auth.test.tsx | ok |
| REQ-055 | Record all AI activity in the audit log | adr-003-data-store-and-multi-tenancy, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +1 | AIAD-120, AIAD-160, AIAD-176 +2 | backend/tests/isolation/test_grants.py | ok |
| REQ-056 | Review the audit log as an Admin | architecture | AIAD-204, AIAD-206 | — | ok |
| REQ-057 | Maintain the TeamOS excluded-pages list | architecture | AIAD-135, AIAD-136, AIAD-145 +5 | backend/tests/admin/test_excluded_pages.py, backend/tests/connectors/teamos/test_teamos.py | ok |
| REQ-058 | View the sync overview with errors per connector | adr-007-sync-job-queue-and-outbox, architecture | AIAD-189, AIAD-190, AIAD-201 +1 | — | ok |
| REQ-059 | Track AI usage per tenant | adr-005-ai-provider-and-model-layer, architecture | AIAD-144, AIAD-205, AIAD-206 | backend/tests/ai_provider/test_contract.py | ok |
| REQ-060 | Set monthly AI token and cost caps per tenant | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | AIAD-169, AIAD-205, AIAD-206 | — | ok |
| REQ-061 | Back up production daily and test restores | architecture | AIAD-215, AIAD-216, AIAD-222 | — | ok |
| REQ-062 | Report application health at /health | adr-002-hosting-and-environment-isolation, adr-011-environments-and-deploy-flow, architecture | AIAD-104, AIAD-108, AIAD-110 +3 | backend/tests/test_health.py, deploy/tests/test_deploy.py, frontend/e2e/skeleton.spec.ts +1 | ok |
| REQ-063 | Alert IT Operations on disk, restart and sync failures | adr-007-sync-job-queue-and-outbox, architecture | AIAD-209, AIAD-215, AIAD-216 +1 | — | ok |
| REQ-064 | Deploy to production after an endpoint security review | adr-002-hosting-and-environment-isolation, adr-010-production-deploy-and-protection-on-github-free, adr-011-environments-and-deploy-flow +2 | AIAD-107, AIAD-214, AIAD-216 +3 | — | ok |
| REQ-065 | Deliver technical, operations and user documentation | architecture | AIAD-221, AIAD-222, AIAD-223 +1 | — | ok |
| REQ-066 | Isolate tenants with row-level security | adr-003-data-store-and-multi-tenancy, architecture | AIAD-106, AIAD-114, AIAD-115 +13 | backend/tests/connectors/moco/test_projects_finance.py, backend/tests/db/test_app_tables.py, backend/tests/db/test_core2_policies.py +10 | ok |
| REQ-067 | Enforce least privilege for the AI and service accounts | adr-003-data-store-and-multi-tenancy, adr-006-ai-agent-framework, architecture | AIAD-114, AIAD-120, AIAD-130 +2 | backend/tests/db/test_roles.py, backend/tests/isolation/test_grants.py, backend/tests/metrics/test_curated_hours.py +1 | ok |
| REQ-068 | Protect sessions and the network endpoints | adr-002-hosting-and-environment-isolation, adr-004-authentication-and-authorization, adr-010-production-deploy-and-protection-on-github-free +2 | AIAD-100, AIAD-108, AIAD-113 +8 | backend/tests/auth/test_csrf.py, backend/tests/auth/test_login.py, backend/tests/auth/test_session.py +4 | ok |
| REQ-069 | Treat source and uploaded content as data, never as instructions | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | AIAD-157, AIAD-165, AIAD-166 +4 | — | ok |
| REQ-070 | Keep secrets out of code, logs and prompts | adr-009-app-secrets-on-the-vm, architecture | AIAD-100, AIAD-102, AIAD-106 +13 | backend/tests/admin/test_credentials.py, backend/tests/sync/test_job_request_id.py, backend/tests/test_config.py +2 | ok |
| REQ-071 | Load prebuilt dashboards in under 2 seconds | adr-001-application-stack, adr-012-widget-spec-and-charting, architecture | AIAD-117, AIAD-140, AIAD-147 +4 | — | ok |
| REQ-072 | Answer AI questions typically within 15 seconds | adr-006-ai-agent-framework, adr-013-ai-evaluation-on-deploy, architecture | AIAD-161, AIAD-162, AIAD-170 +3 | — | ok |
| REQ-073 | Support 50 concurrent users | architecture | AIAD-149, AIAD-217 | — | ok |
| REQ-074 | Meet availability, RPO and RTO targets | adr-002-hosting-and-environment-isolation, architecture | AIAD-215, AIAD-216, AIAD-222 | — | ok |
| REQ-075 | Keep data fresh within the targets | adr-007-sync-job-queue-and-outbox, architecture | AIAD-138, AIAD-154, AIAD-156 +4 | — | ok |
| REQ-076 | Meet WCAG 2.1 AA accessibility | adr-001-application-stack, adr-012-widget-spec-and-charting, adr-015-wcag-reflow-exception +1 | AIAD-105, AIAD-143, AIAD-148 +11 | frontend/e2e/shell.spec.ts, frontend/src/features/metrics/metrics.test.tsx, frontend/src/routes/shell.test.tsx +1 | ok |
| REQ-077 | Minimize stored data and enforce the never-store list | adr-003-data-store-and-multi-tenancy, adr-007-sync-job-queue-and-outbox, adr-008-real-data-outside-production +1 | AIAD-117, AIAD-118, AIAD-119 +18 | backend/tests/admin/test_excluded_pages.py, backend/tests/connectors/jira/test_jira.py, backend/tests/connectors/moco/conftest.py +11 | ok |
| REQ-078 | Control real data outside production | adr-008-real-data-outside-production, adr-013-ai-evaluation-on-deploy, architecture | AIAD-104, AIAD-105, AIAD-106 +129 | backend/tests/synthetic/test_generator.py | ok |
| REQ-079 | Store data in the EU and keep the AI provider switchable | adr-002-hosting-and-environment-isolation, adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework +2 | AIAD-103, AIAD-107, AIAD-144 +5 | backend/tests/ai_provider/test_contract.py | ok |
| REQ-080 | Answer at least 90% of evaluation questions correctly | adr-008-real-data-outside-production, adr-011-environments-and-deploy-flow, adr-013-ai-evaluation-on-deploy +1 | AIAD-150, AIAD-172, AIAD-173 +2 | — | ok |
| REQ-081 | Enforce per-tenant AI caps and fair provider share | adr-005-ai-provider-and-model-layer, adr-006-ai-agent-framework, architecture | AIAD-169, AIAD-207, AIAD-217 | — | ok |
| REQ-082 | Retain the audit log for 12 months | adr-003-data-store-and-multi-tenancy, architecture | AIAD-160, AIAD-208 | — | ok |
| REQ-083 | Support desktop browsers with an English interface | adr-001-application-stack, adr-015-wcag-reflow-exception, architecture | AIAD-105, AIAD-187, AIAD-220 +1 | frontend/e2e/shell.spec.ts, frontend/src/routes/shell.test.tsx | ok |
| REQ-084 | Isolate environments on the shared VM | adr-002-hosting-and-environment-isolation, adr-009-app-secrets-on-the-vm, adr-010-production-deploy-and-protection-on-github-free +2 | AIAD-100, AIAD-108, AIAD-109 +8 | deploy/tests/test_deploy.py | ok |
| REQ-085 | Onboard the EW-Tec and futurebrains tenants after Code Invention | adr-003-data-store-and-multi-tenancy, adr-004-authentication-and-authorization, adr-007-sync-job-queue-and-outbox +2 | AIAD-116, AIAD-120, AIAD-211 +3 | backend/tests/db/test_app_tables.py, backend/tests/isolation/support.py, backend/tests/isolation/test_isolation.py | ok |
| REQ-086 | Configure the MOCO areas to sync per tenant | architecture | AIAD-155, AIAD-186, AIAD-202 +3 | — | ok |

No references to unknown requirements.
