# AIAD user guide

This guide is for Management users and Admins.
It describes each screen and what you do on it.
The labels in bold match the labels on the screen.

To check a step, sign in to AIAD and find the screen in the menu.

## 1. Before you start

### 1.1 Terms

| Term | Meaning |
| --- | --- |
| Tenant | One workspace of AIAD. The menu shows the name of your tenant. |
| Dashboard | A page with widgets. |
| Widget | One chart, table or number on a dashboard. |
| Filter | A setting that limits the data of a dashboard. |
| Metric | A defined measure, for example hours. A widget shows a metric. |
| Drill-down | The list of records behind a value. |
| Client 360 | The page of one client. It shows the data of all linked sources. |
| Source | A tool that AIAD reads, for example MOCO. |
| Data source | The Admin screen that connects and manages the sources. |

### 1.2 Roles

Your role decides which screens you see.

| Role | What you can open |
| --- | --- |
| Management | Dashboards, Management Overview, Chat (Ask AI), Clients, file upload on the Data sources page, Metrics, records in drill-down |
| Admin | Data sources (with the Notion pages to leave out), AI usage and audit, mapping screens, Data freshness, Metrics |

One user can have both roles.
Your menu shows the items for your roles.

### 1.3 Menu

| Menu item | Who sees it in the menu | Who can open its data |
| --- | --- | --- |
| Home | All users | All users |
| Management Overview | All users | Management users |
| Dashboards | All users | Management users |
| Metrics | All users | Admins and Management users |
| Chat | All users | Management users |
| Clients | Management users | Management users |
| Data sources | Admins and Management users | Admins (source cards), Management users (uploaded files) |
| AI usage and audit | Admins | Admins |

An Admin who does not have the Management role sees the menu items Management Overview, Dashboards and Chat.
These pages do not load their data for that user.
Ask IT Operations to check your roles if you need these pages.

If you open a page that your role does not allow, the page shows a message.
Ask an Admin for access.

### 1.4 Sign in

Open AIAD and sign in.
If you see **No access**, your account is not in an AIAD group.
Ask IT Operations to add you.
Then sign in again.

### 1.5 Search

The top bar has a **Search** button.
Select it, or press Ctrl K, to open the search.
Type a part of a name.
The list shows the pages of your menu.
For Management users, the list also shows dashboards and clients.
Use the arrow keys to move in the list.
Press Enter to open the selected entry.
Press Escape to close the search.

## 2. Home

The **Home** page shows **Welcome to AIAD**, or **Welcome, <first name>**.

The page shows start cards for your role:

- **Dashboards** and **Ask AI**: all users.
- **Management Overview**: Management users only.

Management users also see:

- **Your dashboards**
- **Recent conversations**

Management users and Admins also see **Data freshness**.
This section shows each source with one status:

- **Fresh**
- **Stale**
- **Sync failed**
- **Never synced**

## 3. Dashboards

### 3.1 Dashboard list

Select **Dashboards** in the menu.

The list has two tabs:

- **My dashboards**: dashboards that you own.
- **Shared with me**: dashboards that another user shared with you.

Select a dashboard title to open it.

The **Management Overview** is not in the list. It has its own menu item.

Above the tabs, the part **From your apps** shows one ready dashboard for each connected app.
AIAD creates the dashboard of an app after the first import of that app.
You can read these dashboards but not change them.
The search of the top bar finds them too.

| Dashboard | Shows |
| --- | --- |
| MOCO | The hours and the absence days, in total, for each team, for each person and for each project. |
| Notion | The Notion projects, in total, for each status and for each client. |
| Jira | The delivery health of each project. |
| HubSpot | The deals, the open deals and the open deal value, in total, for each stage and for each owner. |
| Asana | The open and the overdue tasks, in total and for each project. |

To make a different view of an app, make your own dashboard and add the ready widgets of the app (section 3.8).
A card of a shared dashboard shows the badge **View only**: you can read the dashboard but not change it.

To create a dashboard:

1. Select **New dashboard**.
2. Enter a value in **Title**.
3. Under **Start with**, choose one option:
   - **A copy of the Management Overview**: the new dashboard has all its widgets.
   - **Widgets that I select**: select the ready widgets that you want.
4. Select **Create dashboard**.

The new dashboard opens with live data.
You can remove, arrange and add widgets later.

To rename or delete a dashboard that you own, open it and select **More actions**.

- **Rename**: enter the new title and select **Save**.
- **Delete**: select **Delete dashboard** to confirm.
  The dashboard and its widgets are deleted for you and for the users you shared it with.
  You cannot restore a deleted dashboard.

### 3.2 Management Overview

**Management Overview** is the prebuilt dashboard.
Select the name in the menu to open it.
It shows the hours logged in Moco (total, per team and per person), the deals, and the delivery health of each project.
The **Delivery health per project** table shows the name of each project.

If the prebuilt dashboard is not ready, the page says that an administrator must load it.
Ask an Admin.
An Admin can load the standard dashboard on the **Data sources** screen (see 8.5).

### 3.3 Filters

The **Dashboard filters** bar is at the top of a dashboard.

Use the bar to limit the data:

- **Period**: select **Today**, **This week**, **This month**, **This year**, **All time** or **Custom**.
  A week starts on Monday.
  The bar shows the first day and the last day of the period.
- **From** and **To**: select **Custom** to set your own date range. The start date must not be after the end date.
- **Clients**: type a name and select one or more clients.
  If you select no client, the widgets include all clients.
  The **Management Overview** has no **Clients** filter.

The dashboard applies each change immediately.
Select **All time** to remove the period.

A widget shows **Filter does not apply** when a filter does not apply to that widget.

### 3.4 Widgets

A widget has one of four types:

- **KPI**: one number.
- **Line chart**
- **Bar chart**
- **Table**

Some widgets show a status instead of data:

- **No data yet**: the widget has no data for the selected filters.
  If the source of the widget is not connected, the text also says **The source is not connected yet.**
- **Could not load this widget**: the query failed. Try again later.

Jira and HubSpot widgets appear only after that source is connected.
Until then, the dashboard does not show these widgets.

A KPI can show a target.
The KPI then shows **Above target**, **Below target** or **On target**.

A KPI can also show a change against an earlier period.
Choose the period in **Comparison period** when you add the widget (see 3.8).
The field shows only for metrics that have a time axis.
A comparison needs a date range in the filters.

For a chart, select **Show as table** to see the same values as a table.

### 3.5 Drill-down: records behind a value

Use drill-down to see the records behind a value.
Select one of these:

- A KPI number.
- A cell in a table.
- A value in a chart.
- A value button. Use the Tab key to reach it. The buttons appear below the widget when the keyboard focus reaches them. Each button shows the value only.

A panel opens with the heading **Records: <widget title>**.
If you selected a value, the heading also shows the name of that value.
The panel shows the records that match the value and the filters.
The records show names, for example the person, the team and the project of a time entry.
A deal shows its name, its stage, its status, its amount, its close date, its owner and its company.
An absence day shows its date, the person and the teams of the person.
A Notion project shows its name, its status, its client and its start date.
An Asana task shows its project, its type, its due date, its dates of creation and completion, and if it is overdue or completed. It shows no name. A task of two projects is one record for each project.
A row of **Projects across apps** shows one record for each linked app: the app, the names of the linked projects in that app, and the figures of that app.
A value without an ID, for example **No team**, has no records.

If there are too many records, the panel shows only the first records.
The panel then says **Showing the first <n> records. Narrow the filters to see the rest.**

If the widget groups by client, a link **Open Client 360** appears next to each value.

To close the panel, select **Close records panel** or press Escape.

Only Management users can open the records.

### 3.6 Export a table

On a table widget, select **Export CSV** to save the rows as a CSV file.

### 3.7 Move and resize widgets

You can change the layout of a dashboard that you own.
A dashboard that you do not own shows **View only**. You cannot change its layout.

- To move a widget, drag it.
- To resize a widget, drag its bottom right corner.
- To use the keyboard or to see the layout controls, select **Arrange**.
  The controls show these labels: **Move up**, **Move down**, **Move left**, **Move right**, **Make wider**, **Make narrower**, **Make taller** and **Make shorter**.
- To remove a widget, select **Arrange**, then **Remove widget** on the widget, and confirm.
  You can add the widget again later.
- Select **Arrange** again to hide the controls.

AIAD saves the layout after each change.
The page announces **Layout saved.**
If the save fails, the page shows **Could not save the layout. Try again.**

### 3.8 Add a widget

On a dashboard that you own, select **Add widget**.
The dialog **Add a widget** opens.

The dialog lists the ready widgets of each connected source, for example **Hours per team** from MOCO.
Select **Add** next to a widget. The widget appears on the dashboard, and the button shows **Added**.
You can add more than one widget. Select **Done** to close the dialog.
A Notion, Jira, HubSpot or Asana widget shows only when that source is connected.
The widget of the group **Across apps** shows when Jira or Asana is connected.

MOCO has these ready widgets:

- **Hours**: one number. **Hours per team**, **Hours per person** and **Hours per project**: one bar for each value.
- **Absence days**: one number. **Absence days per person** and **Absence days per team**: one bar for each value.

An absence day is a day on which a person is absent in MOCO. The widgets count the days in the period of the dashboard.
AIAD stores the dates only. It does not store the reason of an absence.
A day with an absence of half a day counts as one day.

Notion has these ready widgets:

- **Notion projects**: the number of projects in the Notion projects database.
- **Notion projects per status** and **Notion projects per client**: one bar for each status or client. Projects without a status are in the bar **No status**. Projects without a client are in the bar **No client**.

HubSpot has these ready widgets:

- **Deals, all stages**, **Open deals** and **Open deal value**: one number each.
- **Open deals per stage** and **Open deal value per stage**: one bar for each stage. The stages show in the order of the HubSpot pipeline, not by value. If the tenant has more than one pipeline, the name of a stage starts with the name of its pipeline.
- **Deals per owner**: a table with one row for each deal owner. It shows the open deals, the won deals, the lost deals and the open deal value. Deals without an owner are in the row **No person**.

A stage shows its HubSpot name after the first sync that reads the pipelines. Before that, it shows its HubSpot ID.

Asana has these ready widgets:

- **Open tasks** and **Overdue tasks**: one number each.
- **Open tasks per project**: one bar for each Asana project.
- **Tasks per project**: a table with one row for each Asana project. It shows the open tasks, the overdue tasks and the completed tasks.

The Asana widgets show counts only. AIAD does not store the name of a task, and it does not read the assignee of a task.
A task that is in two projects counts in each project, and one time in the total.

The group **Across apps** has one ready widget:

- **Projects across apps**: a table with one row for each AIAD project that has a confirmed link to a MOCO, Jira or Asana project (see 9.3).
  It shows the MOCO hours of the last 30 days, the open and the overdue Jira issues, and the open and the overdue Asana tasks.

The figure of a project is the sum of its linked projects in that app.
A figure is empty when the project has no link to that app.
An AIAD project without a link has no row.

For a widget with a target, a comparison period or an uploaded dataset, select **Custom widget**.
Enter or choose these fields:

1. **Widget title**: required.
2. **Widget type**: **KPI**, **Line chart**, **Bar chart** or **Table**.
3. **Data source**: choose **Synced metric** or **Uploaded dataset**.

If you choose **Synced metric**:

- **Metric**: choose one metric.
- **Group by** (not for a KPI): choose **No grouping**, **Team**, **Person**, **Project**, **Stage**, **Client** or **Status**, where the metric has them. A deal metric has **Stage** and **Person**. The person is the deal owner. A task metric has **Project**. The absence days have **Team** and **Person**. The Notion projects have **Client** and **Status**.
- **Comparison period** (KPI only, and only for a metric with a time axis): choose **No comparison**, **Previous period** or **Same period last year**.
- **Target** (KPI only): enter a number, for example 120 or 0.8.

If you choose **Uploaded dataset**:

- **Dataset**: choose a dataset that a Management user of your tenant uploaded (see 7).
  The list shows the datasets of the whole tenant, not only the ones you uploaded.

Select **Add widget** to save the widget.
The widget appears on the dashboard.

Example: a KPI with the title **Hours last 30 days**, the metric of hours, and the date range **30 days**.

### 3.9 Share a dashboard

On a dashboard that you own, select **Share**.
The dialog **Share this dashboard** opens.

1. Enter the **User IDs** of the Management users to share with.
   Separate several IDs with commas.
2. Select **Share dashboard**.

Shared users open the dashboard from **Shared with me**.
They see the dashboard as **View only**.

Only Management users of your tenant can receive a shared dashboard.
If an ID is wrong, the dialog shows **Could not share. Check that every ID belongs to another Management user of your tenant.**

AIAD does not show a list of user IDs.
An Admin can find a user ID in the audit log (see 9.6).
Select **Open** on an entry of the user: the details show the **User ID**.
Only users with an audit entry appear there: an AI question, a tool call or an admin change.

### 3.10 Ask AI about a dashboard

On a dashboard, select **Ask AI**.
The **Chat** page opens.
The chat shows **About dashboard**, so the AI uses the dashboard as context.
The AI does not read the absence days. It can add an absence widget to a dashboard, and the widget shows the figures to you.
One limit applies: if your tenant syncs the employment contracts from MOCO, the AI can read the available hours of each person and day, and a day without available hours can be a day of absence.

## 4. Metrics

Select **Metrics** in the menu.

The page tells you how the application calculates each number that it shows.
The table has one row for each metric:

- **Metric**: the name of the metric.
- **Source**: the application that the data comes from.
- **Definition**: the calculation, in one or more short sentences.

The table lists these metrics:

| Metric | Source | Definition |
| --- | --- | --- |
| Hours | MOCO | All hours that people logged in MOCO, billable or not. A dashboard counts the days of its period. |
| Absence days | MOCO | The number of days on which a person is absent in MOCO, in the period of the dashboard. A day with an absence of half a day counts as one day. AIAD stores the dates only, and no reason of an absence. |
| Notion projects | Notion | The number of projects in the Notion projects database, in every status. |
| Deals | HubSpot | The number of all HubSpot deals, in every stage. |
| Open deals | HubSpot | The number of HubSpot deals that are not closed. HubSpot decides when a deal is closed: its stage is a won stage or a lost stage. A chart shows the stages in the order of the pipeline. |
| Open deal value | HubSpot | The sum of the amounts of all open HubSpot deals. A deal without an amount adds nothing. Amounts in different currencies are added as they are. |
| Deals by status | HubSpot | Four figures for each deal owner or stage: the open deals, the won deals, the lost deals, and the sum of the amounts of the open deals. |
| Open tasks | Asana | The number of Asana tasks that are not completed. A task of two projects counts in each project, and once in the total. |
| Overdue tasks | Asana | The number of open Asana tasks with a due date before today. |
| Tasks by status | Asana | Three figures for each Asana project: the open tasks, the overdue tasks and the completed tasks. The completed tasks start 24 months before the first import. |
| Projects across apps | MOCO, Jira, Asana | One row for each AIAD project with a linked MOCO, Jira or Asana project. Hours: the MOCO hours of the last 30 days. Issues: the open and the overdue Jira issues. Tasks: the open and the overdue Asana tasks. A figure is empty without a link to that app. If two or more projects of one app link to the AIAD project, the row shows their figures together, and an Asana task that is in two of them counts once. |
| Delivery health | Jira | Three figures for each Jira project: the overdue share, the sprint completion and the open bugs. |

The page is read-only.
A metric has no draft and no approval.
The application shows a new metric here when it calculates that metric.

## 5. Clients and Client 360 (Management users)

### 5.1 Clients list

Select **Clients** in the menu.

Use the **Search clients** box to search by client name.
The table column **Client** lists the clients.
Select a client name to open its Client 360 page.

Use **Previous** and **Next** to move between pages.

If there are no clients, the page shows **No clients yet**.
An Admin creates clients from the data sources (see 9.1).

### 5.2 Client 360 page

The Client 360 page shows the data of one client from the linked sources.

The top card shows the client and its key figures:

- **Linked sources**: one badge for each source that the tenant uses, **Notion**, **Jira**, **HubSpot** and **Asana**.
  A badge shows **linked** when the client has a confirmed link to that source.
  A badge shows **no linked record** when there is no link.
  The **Asana** badge shows **linked** when an Asana project has a confirmed link to a project of the client (see 9.3).
- **Projects**: the number of Notion projects of the client, and the number for each status.
- **People**: the number of persons in the teams of these projects.
- **Last update**: the date of the latest change of a project, and the name of that project.
- **Open deals** and **Delivery health**: these figures show when the tenant uses HubSpot and Jira.
- **Open tasks**: the number of open Asana tasks in the linked Asana projects, and the number of overdue tasks. A task that is in two linked Asana projects counts once in these figures.
  This figure shows when the tenant uses Asana.

The page has no MOCO part.
MOCO data for this release covers time entries only, and a time entry has no client.

Below the top card, the page shows these parts:

- **Projects**: one card for each Notion project that names this client.
  A project shows here when the **Client** property of its row in the Notion projects database names this client.
  A card shows:
  - The project name, its status, its start date and the date of its last change.
  - The button **Open in Notion**. It opens the project page in a new tab.
  - One button for each link of the project, for example **PRD**, **Figma** or **Board**. Each button opens a new tab.
  - The panels **Overview**, **Success criteria** and **Business value**.
    A line that starts with a dash in Notion shows as a list item.
    A long text shows its first five lines. Select **Show more** to read all of it, and **Show less** to shorten it again.
  - The table **Team** with the columns **Role**, **Name** and **Responsibilities**.
- **Open deals (HubSpot)**: the open deals with the columns **Deal**, **Stage**, **Amount** and **Close date**.
  The column **Stage** shows the name of the stage in HubSpot.
  If AIAD has no name for a stage, the column shows the ID of the stage.
  If a deal has no amount, the page shows **No amounts set**.
- **Jira delivery health**: the Jira projects of the client, with the columns **Project**, **Open issues**, **Overdue**, **Overdue share**, **Sprint completion** and **Open bugs**.
- **Asana tasks**: the Asana projects that link to a project of the client, with the columns **Project**, **Open tasks**, **Overdue** and **Completed**.
  A task that is in two linked Asana projects shows in the row of each project. The figure **Open tasks** in the header counts it once, so the header can show a lower number than the sum of the rows.
  This part shows when the tenant uses Asana.
  It shows counts only. AIAD does not store the name of a task, and it does not read the assignee of a task.
  A task of two linked Asana projects counts in each project.

If a source has no link, the page shows **No linked record**.
Only an Admin can confirm a link (see 9.2).
Ask an Admin to check the link.

## 6. Chat

### 6.1 Ask a question

Select **Chat** in the menu.
The page opens on a new conversation with the title **Ask about your data**.
The list of your conversations is on the left.

1. Type your question in the box at the bottom of the page.
2. Select the arrow button with the label **Send message**.

Press Enter to send the question.
Press Shift+Enter to start a new line.

You can also select a suggested question.
It appears in the box. Send it the same way.

Before the first step, the answer shows **Waiting for the answer**.
While the AI works, the answer shows a list of steps:

- A finished step has a check mark.
- The current step has a spinning icon.

An answer shows the label **AI-generated**.

The answer can show a table or a chart.
The page always shows this note: **AI can make mistakes. Check important information against the sources.**

### 6.2 Sources of an answer

An answer shows a list called **Sources**.
Select **Show queries and tool calls** to see the queries and the tool calls behind the answer.

### 6.3 Conversations

Select **New conversation** to open an empty conversation.
The conversation starts when you send the first question.
It then shows in the list, and the first question is its title.
A conversation without a question does not show in the list.

The list on the left groups your conversations:

- **Today**
- **Last 7 days**
- **Older**

Select a conversation in the list to read it or to continue it.
The top of the conversation shows its title and its start date.
The page keeps the newest message in view while the answer arrives.
Scroll up to read an earlier message.

### 6.4 Approve or reject a widget proposal

You can ask the AI to add a widget or to change a widget.
The AI then shows a proposal card:

- **Proposed new widget**: a new widget.
- **Proposed widget change**: a change. The card shows **Current widget** and **Proposed widget**.

Nothing changes on your dashboard until you decide.

- Select **Approve** to add the widget or the change.
  The page shows **Approved. The widget is on your dashboard.**
- Select **Reject** to keep the dashboard unchanged.
  The page shows **Rejected. Your dashboard is unchanged.**

If the proposal can no longer be decided, the page shows **This proposal can no longer be decided. Ask the AI for a new proposal.**
If the decision cannot be saved, the page shows **The decision could not be saved. Try again.**

### 6.5 Limits

Each tenant has a monthly AI limit.
If the limit is reached, the chat shows **The monthly AI limit is reached. Ask an administrator.**
Ask an Admin to check the limit (see 9.6).

If the AI assistant is not available, the page shows **The AI assistant is not available. Try again later.**

## 7. Upload data (Management users)

Select **Data sources** in the menu.
The card **Uploaded files** is on this page.
The upload has no page of its own.

The card shows the number of your files, the number of datasets and rows, and the time of the last upload.
Select **View files** to open the list of your datasets.
Each row shows the name of the dataset, the number of rows, the number of columns and the upload time.
If you have no dataset, the card shows **No files** and tells you what an upload brings.

Select **Upload a file** to start.
A dialog then shows three steps: **Upload**, **Check columns** and **Done**.
Select **Cancel** to close the dialog and go back to the card.

A user with the Management role and without the Admin role sees only this card on the page.

### 7.1 Upload a file

1. Under the heading **Choose a file**, select **Browse files** and choose a file.
   You can also drag a file onto the box.
   The file must be a CSV or XLSX file. It can be up to 20 MB.
2. The page shows the name and the size of the file.
   Select the **X** button to remove the file.
3. Select **Upload file**.

If the file is too large or has the wrong type, the page shows an error.
Choose another file.

### 7.2 Check the columns

The table **Column mapping** lists each column of your file.
For each column, you can change these values:

- **Keep**: clear this box to drop the column.
  A dropped column is not stored.
- **Name**: the name of the column in AIAD.
  Use 1 to 63 characters.
  Use lowercase letters, digits and underscore.
  Start with a letter.
  Two kept columns cannot have the same name.
- **Type**: **Text**, **Integer**, **Number**, **Date** or **Yes or no**.

Keep at least one column.
Read any warning in the **Notes** column.

Select **Confirm mapping** to save the dataset.
If a value is not valid, the page shows the marked columns.
Fix them, then confirm again.

### 7.3 Done

The page shows **The dataset is saved** and the number of saved rows.

Select one of these:

- **Go to dashboards**
- **Upload another file**
- **Close**: the dialog closes, and the card counts the new dataset.

To use the dataset, add a widget to a dashboard.
Choose **Uploaded dataset** as the data source (see 3.8).
You can also ask about the dataset in the chat.

### 7.4 Where the data goes

- The application stores the file on its server while you check the columns.
- When you confirm the mapping, the application saves the rows of the kept columns in its database as a dataset.
  A dropped column is not saved.
- Then the application deletes the file.
- If you do not confirm the mapping, the application deletes the file after 7 days.
- Only Management users of your workspace can read a dataset.

## 8. Admin: data sources

The source cards are for Admins only. Select **Data sources** in the menu.
The card **Uploaded files** on the same page is for Management users (see 7).

### 8.1 Source cards

The page has one card for each source: **MOCO**, **Notion**, **Jira**, **Asana** and **HubSpot**.
The card **Uploaded files** is the last card of the same grid, and every card has the same height.
Each source card shows the logo of the product and the kind of the product.
The **Notion** card connects the Notion workspace of your company, for example TeamOS.

A card shows one status:

- **Not connected**
- **Connected**
- **Sync failed**

A connected card shows the number of records that AIAD holds, one figure for each type of record.
The bottom line of the card shows the time of the last sync, or **Not synced yet**.
If the sync is stopped, the bottom line also shows **Sync paused**.
If the first import waits or runs, the card shows **First import scheduled for <time>** or **First import running**.
A card that is not connected shows in one line what AIAD imports from the source.

Each card has one button:

- **Connect**: the source is not connected yet.
- **Continue setup**: the source is connected, but its first import did not start yet. The connect dialog opens at the first open step, with your saved choices.
- **Manage**: the source is connected and imported.

If a source has client records to review, the card shows **Review clients (<n>)**.
The **Notion** card also shows **Pages to leave out** (see 9.5).

The page also has the links **Map clients**, **Map projects** and **Map people**.

### 8.2 Connect a source

Select **Connect** on a card.
The dialog **Connect <source>** opens.
It has four steps: **Access**, **Test**, **Choose what to sync** and **First import**.
A line above a progress bar shows the step, for example **Step 1 of 4: Access**.

**Step 1: Access.** You connect a source with a sign-in or with an API key.

*Sign-in.* If the sign-in for the source is set up for your environment, step 1 shows the button **Connect with <provider>** first.
The providers are Notion, Jira, Asana and HubSpot. MOCO has no sign-in.

1. Select **Connect with <provider>**. The page of the provider opens.
2. Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company.
3. Approve the access. AIAD asks for read access only.
4. The provider sends you back to AIAD. AIAD stores the access. The dialog opens at step 2 and tests the access.

You type no address, no email and no token.
For Jira, the Atlassian approval page says that Atlassian did not review the app. This is normal for an app of one company.

- If you stop on the page of the provider, AIAD shows **You stopped the <provider> connection.** AIAD saved nothing.
- If the sign-in fails, AIAD shows **The <provider> connection did not work.** AIAD saved nothing.
- In the two cases, select **Connect with <provider>** again, or use an API key.

If step 1 does not show the button, the sign-in is not set up for your environment. Use an API key.
For Notion, the button is always visible. When the sign-in is not set up, you cannot select it, and a note says so. The key fields show below it.
The sign-in can be set up for Notion and Asana. The sign-in for Jira and HubSpot follows.

*API key.* If step 1 shows the sign-in button, select **Use an API key instead** to see the fields.
Enter the fields for the source:

- **MOCO**: **Account name** and **API key**.
  The account name is the first part of your MOCO address. For `example.mocoapp.com`, enter `example`.
  The dialog shows three steps to get the key. **Open MOCO** opens your MOCO account in a new tab.
  Use an API key with read-only access.
- **Jira**: **Jira site address**, **Service user email** and **API token**.
  Use the AIAD service user, not a personal account.
- **Asana**: **Personal access token**.
  Create the token in the developer console of Asana. Use the AIAD service user.
  The token has all the rights of its user. The sign-in is the better way when it is available.
- **HubSpot**: **Access token**.
  The app needs read scopes only.
- **Notion**: **Integration secret**.
  Use the secret of an internal Notion integration with read access only.

With an API key, select **Next**.
AIAD tests the access.
If the test passes, the page shows **The access works. AIAD stored it.**
If the test fails, the page shows **The test did not pass.**
The message says what AIAD cannot read.
If the source names a permission that it asks for, the message shows the name, for example **Asana asks for the permission users:read.**
Give this message to IT Operations.
Select **Back** to change the values, or **Test again** to test again.

With an API key, AIAD keeps no value until the test passes.

**Step 2: Test.** Select **Next** after the test passes.

*Jira site.* After a Jira sign-in, AIAD must know the Jira site that it reads.
If your Atlassian account has one site, AIAD uses it and shows **Jira site: <address>**.
If the account has more than one site, step 2 shows the list first:

1. Select the site that AIAD reads.
2. Select **Use this site**. AIAD stores the site and tests the access.

A site can show the note **AIAD starts the project selection again for this site.**
The projects that you selected before belong to another site. If you select this site, select the projects again in step 3.
If the account has no Jira site, AIAD says so. Select **Back** and sign in with an account that has a Jira site.
If you close the dialog before you select a site, select **Continue setup** on the card. The list shows again.

*Old connection.* If the new access replaced a sign-in, AIAD can show **The old connection can still be active.**
The new access is stored. The provider can still list the old AIAD connection.
If the old connection was for another account, remove it in the settings of the provider.

**Step 3: Choose what to sync.**

- **MOCO** and **HubSpot**: nothing to choose.
  The step shows a list of what AIAD imports.
  For MOCO, this is users, absences and time entries.
  For HubSpot, this is companies, deals and owners.
- **Notion**: select one or more databases that hold your projects, 20 at most. Or paste a Notion link: AIAD adds its database to your selection.
- **Jira**: select the Jira projects that AIAD imports.
- **Asana**: if the account has more than one workspace, select the **Workspace** first.
  Then select the projects under **Asana projects**. AIAD imports the tasks of these projects.
  If the list has more than 10 projects, use the search field to find a project. **Select all** selects each project in the list.
  AIAD imports no task name, no description and no comment.

Select **Next**.

**Step 4: First import.** Outside business hours, the first import starts at once. Select **Finish** to end the setup.
Inside business hours, the import waits until business hours end.
The step then also shows **Start now**.
Select **Start now** only when the source can take the extra load.
A confirmation opens. Select **Start import now** to start the import, or **Cancel** to keep the wait.
Select **Finish** to end the setup.

### 8.3 Manage a source

Select **Manage** on a connected card.
The panel **Manage <source>** shows:

- The status of the source.
- **Last successful sync**
- **First import**: the end time of the first import and the number of records that it brought in.
- **Last error**: this part shows only when a run failed.
  For a source that you connected with a sign-in, the text can say that the source refused a request of AIAD. Then select **Test again** to see the cause.
- **Recent runs**: the type, the result, the start time and the number of records saved.

The panel has these buttons:

- **Test again**: tests the stored access.
  After a failed sync, the test can show what the source refuses and which permission it asks for.
- **Replace access**: enters a new access.
- **Change what to sync**: changes the projects (Jira, Asana) or the databases (Notion).
  If you remove a project, AIAD asks you to confirm. AIAD then removes the project and its records at the next reconciliation.
  If you remove a Notion database with many projects, AIAD can stop the cleanup first. See "Confirm a cleanup" below.
  If you add a Notion database after the first import, AIAD imports all its projects. In business hours, the import waits until they end.
  If the sync is paused, resume it before you add a database.
  MOCO and HubSpot have nothing to choose, so their panels do not have this button.
- **Pause sync** or **Resume sync**: stops or starts the sync.
- **Remove access**: stops the sync and deletes the stored access.
  This button is at the bottom of the panel. A confirmation opens first.
  The data that AIAD saved stays.
  Connect the source again to sync it again.
  After a sign-in access, the page can show **Remove the AIAD connection in the source too.**
  AIAD deleted the stored access, but the provider can still list the AIAD connection.
  The message says where to remove it in the settings of the provider.

**Confirm a cleanup.** If the source returns far fewer records than AIAD stores, AIAD stops the cleanup.
The panel shows **AIAD stopped a cleanup** and lists the records.
Resume the sync first if it is paused.
Then select **Confirm the cleanup**, and select **Remove the records** or **Keep the records**.
A removed record cannot be restored.

### 8.4 When an access ended

A sign-in access can end. Possible causes:

- A person removed the AIAD connection in the settings of the provider.
- The account that signed in has no access any more.
- Jira only: the sync was paused for more than 90 days.

The card then shows **Sync failed**. The panel shows **The <provider> access ended. Connect <source> again.**
Select **Manage**, then **Replace access**, and sign in again.
AIAD keeps your choices of step 3. Exception: after a Jira sign-in for another site, select the projects again.

### 8.5 Standard dashboard

AIAD creates the standard dashboard **Management Overview** after the first import.
AIAD also creates one dashboard for each connected app, after the first import of that app (section 3.1). These dashboards have no notice and need no step.
Until then, the **Data sources** page shows a notice.
When the dashboard is ready, the notice goes away. The page shows no notice on later visits.
If the dashboard is missing after an import, the page says so. Select **Create now**.
If AIAD could not create the dashboard, the page says so. Select **Try again**.

## 9. Admin: review and mapping screens

### 9.1 Review clients

On a source card, select **Review clients (<n>)**.

1. Select the records that AIAD turns into clients. Each record has a **Select <name>** box.
2. Select **Create clients from <source>**.

If several records have alike names, AIAD creates one client.
AIAD suggests the other records as links to that client.
A record that matches an existing client is shown as a link suggestion.

### 9.2 Map clients

The page **Map clients** has three parts:

- **Link suggestions**: select **Confirm** or **Reject** for each suggested link.
  A rejected link does not come back.
- **AIAD clients**: select **Rename** or **Delete** for a client.
  Deleting a client removes its links.
  Its source records show as unlinked again.
- **Unlinked source records**: select **Create client** to make a client from a record,
  or select **Link to a client** to link the record to a client that exists.

### 9.3 Map projects

The page **Map projects** works like **Map clients**.
It has the parts **Link suggestions**, **AIAD projects** and **Unlinked source projects**.
Select **Create project** or **Link to a project** for an unlinked source project.
A project from Asana shows the source name **Asana**.

### 9.4 Map people

The page **Map people** lists **Unmatched people**.
These people have an identity in fewer than two sources.

To link a person by hand:

1. Select **Set identities** for the person.
2. Enter the ID of the person in each source.
   Leave a field empty to skip that source.
3. Select **Save identities**.

A save replaces the earlier manual links of the person.
Enter every ID again, also for a source that is already linked.

### 9.5 Notion pages to leave out

AIAD reads every Notion page that you share with the AIAD integration.
In Notion, a share of a page also shares every page under it.
The list **Pages to leave out** keeps a page, and every page under it, out of AIAD.
The list has no page of its own: the **Notion** card on the page **Data sources** opens it.
The card shows the list with and without a connection, so that you can fill the list before the first import.

1. On the **Notion** card, select **Pages to leave out**.
2. In Notion, open the page and copy its link.
3. Paste the link into **Notion page link**.
4. Select **Leave out**.

AIAD skips the page from now on.
The data that AIAD already stored for the page is removed at the next reconciliation.

The list shows no page title and no page ID, because AIAD stores nothing of a page that you leave out.
Each row has a number and the date of the entry.
Select **Open in Notion** to see which page a row means.
Notion shows the page only if you have access to it.

To remove a page from the list, select **Remove** and confirm with **Remove from the list**.
The confirmation also has the link **Open in Notion**, so that you can see which page comes back.
AIAD imports the page again, with every page under it, at the next sync.

### 9.6 AI usage and audit

The page **AI usage and audit** shows how much the AI is used, the monthly caps and the audit log.
Only Admins can open it.
Until 2026-12-16 these were three pages: Audit log, AI usage and AI caps.

**This month**

Two cards show the tokens and the cost of the current month.
With a cap, a card shows the share of the cap as a bar and as a text, for example **85% of the cap of 100,000**.
Without a cap, the card shows **No cap set**.

If AI use reaches 80% of a monthly cap, the page shows a warning and the card shows **Near the cap**.
At 100%, the card shows **Cap reached** and the AI stops answering until the next month.

**Usage over time**

The chart shows one bar for each day of the last 30 days.
A day without AI use has no bar.
The times are in UTC.

- Select **Tokens** or **Cost** to change what the bars show.
- Select **Day** or **Month** to group the bars. **Month** shows the last 12 months.
- Move the pointer over a bar to see its date, tokens and cost.
- Select **Show the numbers** to see the tokens and the cost of each day or month as a table.

**Monthly caps**

Select **Edit caps** at the top of the page.
The dialog has two fields:

- **Monthly token cap**
- **Monthly cost cap (USD)**

Leave a field empty for no limit.
Select **Save caps**.
A saved cap applies from the next question.

**Audit log**

The audit log lists the AI questions, the AI steps and the admin changes of your tenant.
The newest entries come first.
Each entry shows the time, the name of the user, the activity and the status.
An AI model call also shows its tokens.

Use the filters above the list. A filter applies at once.

- **User**: the users who have an entry.
- **Activity**: a type of entry (for example **Questions** or **Admin changes**), or one tool or one change.
- **From** and **To**: a date range.

Select **Clear filters** to remove the filters.

Select **Open**, or select the row, to see the details of an entry.
The details also show the **User ID** of the user.
Select **Load more** to see older entries.

The content of an entry appears only for Management users.
An Admin who is not a Management user sees the message **You need the Management role to see the content.**

## 10. Messages and what to do

| Message | What to do |
| --- | --- |
| **No access**: your account is in no AIAD group. | Ask IT Operations to add you. Then sign in again. |
| **Only Admins can open this page.** | Ask an Admin for access, or use another page. |
| **Only Management users can upload data.** | Ask a Management user to upload the file. |
| **The source is not connected yet.** | Ask an Admin to connect the source. |
| **The <provider> access ended. Connect <source> again.** | Admin: select **Manage**, then **Replace access**, and connect again (see 8.4). |
| **You stopped the <provider> connection.** or **The <provider> connection did not work.** | AIAD saved nothing. Admin: connect again, or use an API key (see 8.2). |
| **The old connection can still be active.** | Admin: if the old connection was for another account, remove it in the settings of the provider. |
| **Remove the AIAD connection in the source too.** | Admin: remove the AIAD connection at the place that the message names. |
| **The monthly AI limit is reached. Ask an administrator.** | Ask an Admin to check the AI caps. |
| **Could not load ...** | Try again. Reload the page if the message stays. |

## 11. Help

Ask an Admin for help with access, sources and links.
Ask an Admin to check the AI limits.

Do not type passwords, API keys or tokens in the chat.
