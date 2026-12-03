---
description: Show project status - phase, gates, work items, environments, delivery metrics, token spend
---
Read `project/project.yaml`, `project/decisions/` and `docs/metrics.md`, and query the tracker with the `work-tracker` skill. Print:
- Current phase and gate statuses
- Work items by state (backlog / ready / in progress / in review / done), blocked items, PRs that wait for the Tech Lead's merge (Tech Lead merge paths), and the `Tech Lead check:` lines of the merged PRs (information only)
- Last Dev and Staging deploy (from CI)
- Delivery metrics for the last 14 days, measured as described in `docs/metrics.md`: change lead time, deployment frequency, change fail rate, failed deployment recovery time, deployment rework rate, backlog rework, median PR size and PRs over 400 lines
- Tech Lead interventions this phase, and token spend vs cap (per phase and top agents)
- Decisions needed from the Tech Lead
Keep it under 25 lines. Append the metrics row for the period to `docs/metrics.md` if it's a new week.
