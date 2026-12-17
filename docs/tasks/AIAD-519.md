# AIAD-519: Notion: the name "Notion" in the pages, and more than one projects database

**Story:** AIAD-356 · **Requirement IDs:** REQ-091, REQ-005, REQ-030, REQ-088 · **Labels:** backend, frontend · **Estimate:** M
**Risk:** risk:high — a change of the selection removes stored projects after a confirmation.
**Depends on:** none
**Branch:** `feat/AIAD-519-notion-name-and-databases` off `development`

## Goal
Each page names the source "Notion". In step 3, the Admin selects each Notion database that holds projects, not one only. Source: page review of the Tech Lead, 2026-12-17.

## Decisions in this task
- **Name:** texts only. The API name `teamos`, the internal name `notion`, the routes and the registered redirect URI do not change. The tool descriptions of the agent do not change.
- **Databases, not pages:** AIAD already reads each page that the access can see. The choice in step 3 says which databases hold projects.
- **Storage:** `projectsDatabaseId` stays the first database, so a stored selection needs no migration. `moreProjectsDatabaseIds` holds the others. The limit is 20 databases, because the access test reads each one.
- **One client name is one client** in all projects databases. `clientKeyDatabaseId` keeps the client keys when the first database changes, so the reviewed client links stay.
- **A saved database that the list does not hold** leaves the selection after the removal warning. When the list is cut at 500 databases, it stays.

## Done when
- [ ] Given the Data sources page, Client 360, the mapping pages and the Metrics page, then each shows "Notion" and no "TeamOS".
- [ ] Given two selected databases, when a sync runs, then the rows of each are projects, and the same client name gives one client.
- [ ] Given a stored selection of one database, then it works with no change.
- [ ] Given a database that leaves the selection, then the warning names it, and the save follows the confirmation.
- [ ] Given a database that the Admin adds after the first import, then AIAD queues a full import, because an incremental run does not read its older rows.
- [ ] Given a new first database, then the keys of the clients do not change.
- [ ] Coverage ≥ 80% on the changed lines; lint, types and CI green.
