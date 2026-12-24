# Data model

This page lists every schema, table, view and function of AIAD. It describes the database after migration 0057.

- **Source of truth:** `backend/migrations/versions/` (0001 to 0057) and `backend/src/aiad/model/`.
- **Inventory of record:** `docs/architecture.md`, section 9, is the PII inventory of record. The "Personal data" column in each table follows it.
- **Source IDs:** a source ID counts as personal data only when it links to a person.
- **Test list:** the column list for the compliance test is in `backend/tests/compliance/pii_columns.yaml`.
- **Row-level security:** the rules are in `docs/architecture.md`, section 3.2. This page does not repeat them.
- Migration 0057 (AIAD-227) adds one table and one view. They are marked in the tables below. Migration 0061 removes the table and the function of migration 0056 (AIAD-211); see section 10.
- Migrations 0062 and 0063 (sign-in connections, 2026-12-17) change one function and add one column. They add no table. Asana needed no migration for its projects: no table that the Asana connector writes has a list of allowed source names. Migration 0068 (AIAD-532) adds `core.work_item` and `core.work_item_project` for the Asana tasks, and fills them from the Asana tasks that are already in `raw.record`.

## 1. Schemas

| Schema | Purpose | Tenant column |
| --- | --- | --- |
| `raw` | Allowlisted fields of each source record. | `tenant_id`, NOT NULL |
| `core` | Canonical model: clients, projects, people, time, issues, pages, uploads. | `tenant_id`, NOT NULL |
| `curated` | Read-only views and aggregate tables for dashboards and the AI agent. | Through the base tables |
| `app` | Application state: tenants, users, sessions, connectors, jobs, audit, dashboards. | `tenant_id`, NOT NULL |
| `agent` | LangGraph checkpointer tables for chat state. | Thread ID prefix |

Migration 0001 creates the schemas. Role `aiad_owner` owns them.

## 2. Tables in `raw`

| Table | Holds | Personal data |
| --- | --- | --- |
| `raw.record` | Payload of each stored source record (JSONB), payload hash, sync time. | Yes (`payload`) |

## 3. Tables in `core`

| Table | Holds | Filled by (development) | Personal data |
| --- | --- | --- | --- |
| `core.client` | Clients. Registry rows have `source = 'aiad'`. | Registry API; MOCO clients (off by default); TeamOS | Yes (`name` may name a person, for example a sole trader) |
| `core.project` | Projects, TeamOS text sections and team. | Registry API; MOCO projects (off); Jira; TeamOS; Asana (selected projects) | Yes (`overview`, `success_criteria`, `business_value`, `team`) |
| `core.task` | Tasks. Time entries store ID and name only. | MOCO projects (off); MOCO time entries | No (name reviewed) |
| `core.person` | People. | MOCO users; HubSpot owners (a new owner only); people matching | Yes (`name`, `email`, `role`) |
| `core.person_identity` | Source IDs and email of each person. | MOCO users; HubSpot owners; Jira; manual override | Yes (`email`) |
| `core.team` | Teams. | MOCO users | No (name reviewed) |
| `core.team_member` | Team membership links. | MOCO users | Yes (linked to a person via `person_id`) |
| `core.employment_contract` | Target hours per person. | MOCO employments (off by default) | Yes (linked to a person via `person_id`) |
| `core.absence` | Absence dates. Only "absent" is stored. | MOCO absences | Yes (linked to a person via `person_id`) |
| `core.time_entry` | Date, hours, billable flag, person, project and task IDs. | MOCO time entries | Yes (linked to a person via `person_id`) |
| `core.budget` | Project budget. | MOCO projects (off) | No |
| `core.invoice` | Invoices. | MOCO invoices (off; parked) | No |
| `core.planned_billing` | Planned billing per month. | MOCO planned billing (off) | No |
| `core.internal_cost_rate` | Internal cost per hour. Management only. | MOCO cost rates (off) | Yes (`hourly_cost`) |
| `core.company` | Companies (HubSpot). | HubSpot companies (see note) | No (name reviewed) |
| `core.deal` | Deals and owner link (HubSpot). | HubSpot deals (see note) | Yes (linked to a person via `owner_id`) |
| `core.sprint` | Jira sprints. | Jira | No (name reviewed) |
| `core.issue` | Jira issues. | Jira | Yes (linked to a person via `assignee_id`) |
| `core.work_item` | Tasks of a work tool: subtype, completed flag and time, created time, due date. No name and no text. | Asana tasks | No (no person column) |
| `core.work_item_project` | The projects of a work item, one row for each project. | Asana tasks | No |
| `core.issue_status_change` | Status history of each issue. | Jira | No |
| `core.document` | TeamOS page metadata. | TeamOS | Yes (`title`) |
| `core.document_chunk` | Text chunks, embedding (`vector(1536)`), full-text `tsvector`. | Knowledge index | Yes (`content`, `embedding`, `tsv`) |
| `core.dataset` | Uploaded dataset name and column mapping. | Uploads | Yes (`name`, `mapping`) |
| `core.dataset_row` | Uploaded rows (JSONB, typed by the mapping). | Uploads | Yes (`data`) |
| `core.source_ref` | Links between AIAD records and source records. | Mapping screens; link suggestions | No |
| `core.link_suggestion` | Suggested links with confidence and reason. | Link-suggestion job | Yes (`reason`) |

**Note on HubSpot (AIAD-289).** The page hook `map_hubspot` (`connectors/hubspot/core_mapping.py`) writes each page into `core` in the transaction of the raw write.

- A company goes to `core.company` with its name. A company without a name uses its domain. A company without both is skipped. The mapping never changes `client_id`.
- A deal goes to `core.deal`: name, pipeline, stage, amount, close date (the UTC day), owner and status. The status is `won`, `lost` or `open`. It comes from the HubSpot properties `hs_is_closed` and `hs_is_closed_won`, which HubSpot calculates for every pipeline. A deal without a name gets the name "Unnamed deal", so it still counts. `currency` keeps its default, `EUR`: the sync does not read a currency.
- An owner becomes a `core.person` with a `hubspot` row in `core.person_identity`. The `people.match` job then joins it to the person of another source with the same email. An owner whose person has another identity changes only the email of its own identity. Another identity is an identity of another source (MOCO, Jira, Entra ID), or a second HubSpot owner with the same email. A person that only one HubSpot owner stands for follows HubSpot: the mapper updates its email, and its name when HubSpot sends one. A new owner without a name gets the name "HubSpot owner" and its HubSpot ID, never its email. A new owner without a name and without an email is skipped.
- At the end of each run, `link_deal_companies` sets `company_id` of every deal from the stored `deal_company` records. A deal with more than one company uses the company with the lowest ID. A link that left `raw.record` leaves the deal at the next run end. An hourly sync does not remove a stored link: the nightly reconcile does. So when a deal moves to another company in HubSpot, the deal can show the old company for up to one day.
- At the end of each run, `label_deal_stages` sets `stage_label` and `stage_position` of every deal from the stored `pipeline_stage` records (migration 0066, AIAD-530). The position is the display order of the pipeline times 1000, plus the display order of the stage, so the stages of one pipeline stay together. The sync stores a display order from 0 to 999 only; another value counts as 0. When the HubSpot account has more than one pipeline, the stage name starts with the pipeline name, for example "Sales: Proposal". A deal whose stage is not stored, or is stored without a name, has no stage name; a screen then shows the stage ID.
- The reconcile job removes a deleted company and a deleted deal from `core`. It removes the identity of a deleted owner, and the person when no identity is left.

**Note on Asana.** The Asana connector writes the selected projects to `raw.record` and to `core.project` with `source = 'asana'`: name, status from the archived flag, start date and end date. It writes the tasks to `raw.record` and to `core.work_item` (migration 0068, AIAD-532): the subtype, the completed flag and time, the created time and the due date. Each selected project of a task is one row in `core.work_item_project`. When a page holds a task again, the mapper writes the links of that task again, so a task that left a project loses that link. The reconcile deletes a work item, with its links, when its task record leaves `raw.record`, and it deletes the links to a project that leaves. No Asana task is in `core.issue` or `core.task`, so the Jira figures and `curated.v_project_risk` do not change. A work item holds no name and no person. A task record holds the ID of the task, the IDs of its selected projects, the subtype, the completed flag and the dates. It holds no task name, no description, no section name (AIAD-527), no assignee and no other user data (AIAD-540, REQ-077). The Data sources card counts both entities with `core.admin_source_counts()`.

Functions that write `core` on behalf of an Admin are in section 7.

## 4. Tables in `app`

| Table | Holds | Migration | Personal data |
| --- | --- | --- | --- |
| `app.tenant` | Tenants. The column `status` (`onboarding` or `live`) is not read since migration 0061: a tenant is live when it has a `connector_credential` row. | 0002 | No (name reviewed) |
| `app.tenant_group_map` | Entra group object ID to tenant and role. | 0002 | No |
| `app.user_account` | App users: Entra object ID, name, email, roles. | 0002 | Yes (name, email, Entra object ID) |
| `app.web_session` | Hashed session IDs, user, active tenant, timestamps. | 0002 | Yes (`user_id`, linked to a user) |
| `app.connector` | Source configuration. `enabled` is a column. The `config` JSONB holds `paused` and the source keys. | 0008 | No |
| `app.sync_cursor` | Backfill checkpoint per source and entity. | 0008 | No |
| `app.sync_run` | Run log: kind, status, times, counts, error class. | 0008 | No (error text reviewed) |
| `app.source_budget` | Request budget per tenant and source. | 0009 | No |
| `app.job` | Job queue (lanes `high` and `low`, dedupe key, run-after time). | 0010 | No (payload reviewed) |
| `app.connector_credential` | Encrypted source access (`kind` `api_key` or `oauth`). | 0011 | No (encrypted secret) |
| `app.outbox_event` | Events written with each data change, read by the dispatcher. | 0012 | No (IDs and event type only) |
| `app.excluded_page` | TeamOS pages that the sync skips. | 0013 | Yes (`title`, may name a person) |
| `app.metric_definition` | Metric versions with status and approver. Not used since 2026-12-15: the definitions ship with the code. | 0016 | Yes (approver and creator names) |
| `app.audit_event` | One row per AI step, admin change and similar action. | 0025 | Yes (user, input summary with question text) |
| `app.dashboard` | Dashboards (title, owner). | 0026 | Yes (`title`, may name a person; owner linked to a user) |
| `app.dashboard_share` | Dashboard shares with Management users. | 0026 | Yes (`user_id`, linked to a user) |
| `app.widget` | Widget specs (JSONB) on a dashboard. | 0026 | No (`created_by` reviewed) |
| `app.chat_session` | Chat sessions and titles. | 0028 | Yes (`title`) |
| `app.ai_cap` | Monthly AI cost cap per tenant. | 0029 | No |
| `app.eval_case` | Evaluation questions, expected values and rubrics. | 0034 | Yes (question, expected value, rubric) |
| `app.eval_run` | Evaluation results (pass or fail, latency, tokens, cost). | 0034 | Yes (`answer_text`, not stored for the management set) |
| `app.widget_proposal` | AI widget proposals with spec hash and status. | 0035 | Yes (`user_id`, linked to a user) |
| `app.upload` | Upload record: file name, column mapping, storage name. | 0049 | Yes (`file_name`, `mapping`) |
| `app.oauth_state` | Hashed single-use OAuth `state` values (10 minutes), one row for each sign-in of each source. The column `code_verifier` holds the sealed PKCE code verifier; it is NULL for a provider without PKCE. | 0052, 0063 | Yes (hashed session ID; see section 9) |
| `app.alert_log` | Last alert per tenant and source (error class only). | 0055 | No |
| `app.risk_threshold` | Overdue and sprint-completion thresholds per tenant. | 0057 (AIAD-227) | No |

## 5. Tables in `agent`

| Table | Holds | Migration |
| --- | --- | --- |
| `agent.checkpoints` | LangGraph checkpoints. | 0024 |
| `agent.checkpoint_blobs` | LangGraph channel values. | 0024 |
| `agent.checkpoint_writes` | LangGraph pending writes. | 0024 |
| `agent.checkpoint_migrations` | LangGraph schema version. | 0024 |

The application never calls the library `setup()`. The tables come from migration 0024.

## 6. Tables and views in `curated`

| Object | Kind | Holds | Migration |
| --- | --- | --- | --- |
| `curated.agg_hours_daily` | Aggregate table | Hours per person, project and day. | 0014 |
| `curated.agg_capacity_daily` | Aggregate table | Available hours per person and day. | 0014 |
| `curated.agg_issue_daily` | Aggregate table | Issue counts per project and day. | 0023 |
| `curated.v_utilization` | View | Utilization per person. | 0014 |
| `curated.v_billable_ratio` | View | Billable ratio. | 0014 |
| `curated.v_hours_daily` | View | Hours per day and per person, team, client or project, with the name of each value. The widget queries read this view. | 0059 |
| `curated.v_budget_burn` | View | Budget burn per project. | 0014 |
| `curated.v_pipeline` | View | Pipeline (deals). No application code reads it since AIAD-531. | 0023 |
| `curated.v_deal` | View | One row per HubSpot deal: name, status (`open`, `won`, `lost`), amount, close date, stage name and stage position, owner name, company name and client ID. The deal metrics of the widget queries and their drill-down read this view. | 0067 |
| `curated.v_work_item` | View | One row per Asana task and project: subtype, completed flag and time, created time, due date, overdue flag, project name and client ID. No task name and no person. The task metrics of the widget queries and their drill-down read this view. | 0069 |
| `curated.v_absence_day` | View | One row per person and day of absence, with the names of the person and of the teams. Dates only, no reason. The drill-down of `absence_days` reads it. The chat tools refuse it, and `aiad_ai` has no SELECT on it (0071). | 0070, 0071 |
| `curated.v_absence_daily` | View | Absence days per day and per person or team, in the shape of `curated.v_hours_daily`. The metric `absence_days` reads it. The chat tools refuse it, and `aiad_ai` has no SELECT on it (0071). | 0070, 0071 |
| `curated.v_source_project` | View | One row per project of a source: name, source, status name, client name, start date and end date. The metric `notion_projects` and its drill-down read the Notion rows. | 0070 |
| `curated.v_delivery_health` | View | Delivery health per project, with the name of the project. | 0023, 0060 |
| `curated.v_entity_name` | View | Person name and ID, read by `resolve_entity`. | 0031, 0036 |
| `curated.v_knowledge_chunk` | View | Chunks, read by `search_knowledge`. | 0022 |
| `curated.v_client_360_link` | View | Confirmed source links of a client. | 0032 |
| `curated.v_client_360_hours` | View | Hours of a client. | 0032 |
| `curated.v_client_360_deal` | View | Deals of a client. The stage is the stage name from HubSpot, or the stage ID when AIAD has no name. | 0032, 0072 |
| `curated.v_client_360_delivery` | View | Delivery data of a client. | 0032 |
| `curated.v_client_360_teamos` | View | TeamOS project details of a client. | 0032, 0039, 0043 to 0045 |
| `curated.v_client_360_tasks` | View | One row for each Asana project that links to an AIAD project of a client: the number of open, overdue and completed tasks. Counts and project names only. | 0072 |
| `curated.v_project_360` | View | One row for each AIAD project and each app (MOCO, Jira or Asana) with a confirmed link to it, with the names of the linked projects of that app: the hours of the last 30 days (MOCO), the open and overdue issues (Jira), the open and overdue tasks (Asana). A figure covers all linked projects of the app, and a task of two linked Asana projects counts once. A figure of another app is NULL. The metric `project_overview` and its drill-down read it. | 0073 |
| `curated.v_drill_time_entry` | View | Records behind a widget value, with the names of the person, the teams and the project. | 0050, 0059 |
| `curated.v_drill_issue` | View | Records behind a widget value. | 0050 |
| `curated.v_drill_deal` | View | Records behind a widget value. No application code reads it since AIAD-531: the drill-down of a deal metric reads `curated.v_deal`. | 0050 |
| `curated.v_dataset` | View | Dataset name, upload date, mapping and row count. | 0053 |
| `curated.v_dataset_rows` | View | Uploaded rows. `run_curated_sql` refuses this view. | 0053 |
| `curated.v_project_risk` | View | Overdue and sprint-completion flags per project. | 0057 (AIAD-227) |

The views are owned by `aiad_curated_owner`. The migration that creates a view also sets its grants.

## 7. Functions

Each function has a fixed `search_path`. The functions marked SECURITY DEFINER take the tenant from `app.tenant_id` and check the role themselves.

| Function | Purpose | Migration |
| --- | --- | --- |
| `app.session_lookup(bytea, timestamptz, integer)` | Find a session by its hashed ID and apply the idle timeout. SECURITY DEFINER. | 0006, replaced in 0007 |
| `app.login_create_session(...)` | Create a web session at login. SECURITY DEFINER. | 0005, 0007 |
| `app.session_delete(bytea)` | Delete a session at logout. SECURITY DEFINER. | 0006 |
| `app.session_me(bytea)` | Read the user of a session. SECURITY DEFINER. | 0007 |
| `app.switch_tenant(bytea, bytea, text)` | Move a session to another tenant. SECURITY DEFINER. | 0007 |
| `app.worker_tenants()` | List the tenants for the scheduler. SECURITY DEFINER. | 0010 |
| `app.worker_entra_users()` | Read Entra users for people matching. SECURITY DEFINER. | 0019 |
| `app.agent_source_credential(text)` | Return one source ciphertext for a live lookup. Management only. SECURITY DEFINER. | 0033 |
| `app.store_refreshed_token(text, bytea, bytea)` | Store a refreshed OAuth token. SECURITY DEFINER. Allowed sources: `notion`, `asana`, `jira`, `hubspot`. | 0052, 0062 |
| `app.purge_oauth_state()` | Delete old OAuth `state` rows. SECURITY DEFINER. | 0052 |
| `app.purge_audit(integer)` | Delete audit rows older than the retention limit. SECURITY DEFINER. | 0054 |
| `app.purge_chat_sessions(integer)` | Delete chat sessions older than the retention limit. SECURITY DEFINER. | 0054 |
| `app.ensure_prebuilt_dashboard(text, jsonb)` | Create one standard dashboard or the dashboard of one app when it is missing. The title must be in its list. SECURITY DEFINER. | 0041, 0071 |
| `app.prebuilt_dashboard_count()` | Count the Management Overview of the tenant (Admin): 0 or 1. An app dashboard does not count. SECURITY DEFINER. | 0041, 0071 |
| `app.share_prebuilt_dashboards()` | Share the standard dashboards with Management users. SECURITY DEFINER. | 0047 |
| `core.admin_unmatched_people()` | List people without a complete link (Admin). SECURITY DEFINER. | 0019 |
| `core.admin_set_identities(uuid, text[], text[])` | Set the source IDs of a person (Admin). SECURITY DEFINER. | 0019 |
| `core.merge_orphan_person(uuid, uuid)` | Merge a person into another person. SECURITY DEFINER. | 0019 |
| `core.move_source_records(uuid, uuid, text)` | Move the source records of one person to another. SECURITY DEFINER. | 0019 |
| `core.admin_list_link_suggestions()` | List suggestions with their reasons (Admin). SECURITY DEFINER. | 0027 |
| `core.admin_decide_link_suggestion(uuid, boolean)` | Confirm or reject a suggestion (Admin). SECURITY DEFINER. | 0027, 0048 |
| `core.admin_list_registry(text)` | List registry records (Admin). SECURITY DEFINER. | 0030 |
| `core.admin_list_unlinked_records(text)` | List source records without a registry link (Admin). SECURITY DEFINER. | 0030 |
| `core.admin_create_registry_record(...)` | Create a registry client or project (Admin). SECURITY DEFINER. | 0030 |
| `core.admin_update_registry_record(...)` | Rename a registry record (Admin). SECURITY DEFINER. | 0030 |
| `core.admin_delete_registry_record(text, uuid)` | Delete a registry record and its links (Admin). SECURITY DEFINER. | 0030, 0048 |
| `core.admin_link_registry_record(...)` | Link a source record to a registry record (Admin). SECURITY DEFINER. | 0042 |
| `core.admin_source_counts()` | Count records per source and entity. Counts only (Admin). SECURITY DEFINER. | 0040 |
| `core.create_upload_dataset(uuid, text, jsonb)` | Create a dataset from an upload. SECURITY DEFINER. | 0051 |
| `core.load_dataset_rows(uuid, integer, jsonb)` | Load a batch of upload rows. SECURITY DEFINER. | 0051 |
| `core.replace_dataset(uuid, jsonb)` | Replace the mapping and rows of a dataset. SECURITY DEFINER. | 0053 |

## 8. Indexes that matter

| Index | Table | Kind | Migration |
| --- | --- | --- | --- |
| `document_chunk_embedding_idx` | `core.document_chunk` | HNSW, cosine on `embedding` | 0004 |
| `document_chunk_tsv_idx` | `core.document_chunk` | GIN on `tsv` | 0004 |
| `job_dedupe_open_idx` | `app.job` | Partial unique on (tenant, dedupe key) for queued and running jobs | 0010 |
| `job_ready_idx` | `app.job` | Partial, queued and running jobs | 0010 |
| `outbox_event_id_idx` | `app.outbox_event` | Unique on (tenant, event ID) | 0012 |
| `audit_event_tenant_time_idx` | `app.audit_event` | (tenant, time) | 0025 |
| `link_suggestion_status_idx` | `core.link_suggestion` | (tenant, status) | 0004 |

Most `core` tables also have btree indexes on (tenant, foreign key) and on (tenant, date). Migrations 0003 and 0004 create them.

## 9. Roles

| Role | Use |
| --- | --- |
| `aiad_owner` | Migrations, backups and the operator CLI. Bypasses RLS. |
| `aiad_app` | API. Also the worker, for the `agent.resume` job. |
| `aiad_worker` | Worker jobs, connectors and retention. |
| `aiad_ai` | Agent tools. Read only on `curated` views. NOLOGIN. |
| `aiad_curated_owner` | Owner of the curated views. NOLOGIN. |

The grants per role are in `docs/architecture.md`, section 3.3.

## 10. Components that use the 0056 and 0057 objects

- **Onboarding gate removed (Tech Lead 2026-12-16, migration 0061):** migration 0056 (AIAD-211) added the table `app.onboarding_checklist`, the function `app.complete_onboarding()` and the guard `ensure_onboarded`, which answered 409 on each connect and enable route while the tenant was not `live`. Migration 0061 drops the table and the function, and the guard and the endpoints `GET` and `PUT /api/admin/onboarding-checklist` are removed. An Admin connects a source with no checklist. `aiad tenants live-keys` and the management evaluation set take a tenant as live when it has stored access. Before, a tenant was also live when the checklist was complete; a tenant with a complete checklist and no stored access is not live any more. Backups from before migration 0061 hold the contact rows until the backup retention ends.
- **AIAD-227 (migration 0057):** `backend/src/aiad/api/risk.py` serves `GET /api/projects/at-risk`, which reads `curated.v_project_risk`. It serves `GET` and `PUT /api/settings/risk-thresholds`, which read and write `app.risk_threshold`. Management only. The margin and budget rules are not in the view.
