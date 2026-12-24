---
key: AIAD-488
type: story
title: REQ-098 Connect Asana and sync its projects and tasks
status: backlog
parent: AIAD-363
labels:
  - backend
  - frontend
  - risk:high
---
As an Admin of a company that works in Asana, I want to connect Asana on the Data sources page in the same way as the other sources, so that AIAD holds the Asana projects of my company and I can link them to clients.

## Acceptance criteria
- Given the Data sources page, when an Admin opens it, then it shows a card "Asana" between Jira and HubSpot, with the Asana logo, the kind "Work management" and, without saved access, the line "Imports projects and tasks." The card has the states, the counts (projects and tasks) and the actions of REQ-088.
- Given step 1 for Asana on the API key path, when the dialog shows it, then it shows one field, the Asana personal access token, and the help text says where the Admin creates the token, that the token has all the rights of its user, and that "Connect with Asana" is the better way when it is available (REQ-089, REQ-099).
- Given Asana access from step 1, when the test runs, then AIAD checks that Asana accepts the access and that the access can read projects and tasks, and the result uses the failure classes and the message rules of REQ-090 (for example "Asana accepted the access. AIAD can read projects and tasks.").
- Given a passed test and an account with one Asana workspace, when step 3 opens, then AIAD uses that workspace and shows its name. Given an account with two or more workspaces, when step 3 opens, then the Admin selects one workspace first.
- Given a workspace, when step 3 lists the projects, then it lists the projects of the workspace that are not archived, by name, with a "Select all" control and a search field for more than 10 projects, and "Next" needs at least one selected project.
- Given the first import, when it runs, then AIAD imports the selected projects, each open task in them and each task in them that was completed in the last 24 months (REQ-007).
- Given a connected Asana source, when the hourly sync runs, then AIAD updates the projects and the tasks that changed in the selected projects (REQ-008).
- Given a task that is in two or more selected projects, when AIAD stores it, then AIAD keeps one record of the task, and the record lists each selected project of the task. A project that is not selected is not in the record.
- Given the nightly reconciliation, when a task left all selected projects, was deleted in Asana, or belongs only to a project that the Admin deselected, then AIAD removes it, and the mass-delete guard applies (REQ-009, REQ-095).
- Given a stored Asana project, when AIAD stores it, then the record holds only the ID, the name, the archived flag, the start date, the due date and the created and modified times.
- Given a stored Asana task, when AIAD stores it, then the record holds only the ID, the IDs of its selected projects with the section name in each of them, the assignee ID, the subtype (task, milestone or approval), the completed flag and time, the created and modified times and the due date. (Replaced: AIAD-527 removed the section name, and AIAD-540 removed the assignee ID. REQ-098 has the current list.)
- Given any Asana response, when AIAD stores a record, then it stores no task name, no description, no comment, no attachment, no custom field, no subtask, no project notes, no project member, and no name or email of an Asana user (REQ-077).
- Given the Asana connector, when it runs, then it sends GET requests only, and only to `app.asana.com` (REQ-002, REQ-067).
- Given imported Asana projects, when an Admin opens the project mapping screen, then the Asana projects show with the source name "Asana", and the link suggestions of REQ-017 include them.
- Given a tenant with Asana tasks, when AIAD computes delivery health, the at-risk flags and every other figure that comes from Jira issues, then no figure changes because of an Asana task.
- Given a connected Asana source, when the Admin selects "Manage", then "Change what to sync" shows step 3 with the current selection, and a change that removes data needs the confirm step of REQ-091 (REQ-095).
- Given the Asana sync, when it runs, then it stays inside the quota rule of REQ-011.

## Notes
- Requirement: REQ-098 in docs/requirements.md (user story). Added 2026-12-17 (Tech Lead decision: Asana is a data source; main session).
- Priority: Should (proposed, OQ-59). PRD reference: 4.1, 4.11 (Asana is not in the PRD; the Tech Lead adds a dated note).
- Not part of this story (decision D1, OQ-58): Asana tasks and people in the shared model, an Asana metric and widget, an Asana section in Client 360, an Asana live lookup, Asana text in the knowledge index, and webhooks. Changed 2026-12-23 (Tech Lead, main session; OQ-58 D1): Asana tasks in the shared model and an Asana metric and widget are in scope, in the tasks AIAD-532 and AIAD-533.
- Tasks: AIAD-495 to AIAD-500, the external item AIAD-501 and the documents task AIAD-510. Briefs in docs/tasks/.

## Definition of done
Tests tagged [REQ-098], docs, reviewed, deployed to Dev.

## Log
- 2026-12-17 (main-session): created
- 2026-12-23 (main-session): Scope changed (Tech Lead, main session; OQ-58 D1 in docs/open-questions.md): Asana tasks go into the shared model, with an Asana metric and widgets (AIAD-532, AIAD-533). Two counting rules are a proposal of the main session until the Tech Lead confirms them.
