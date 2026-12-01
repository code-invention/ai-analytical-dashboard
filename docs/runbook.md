# Runbook

This file grows with the operations runbook (AIAD-222). It holds the setup rules that code depends on.

## TeamOS (Notion) integration setup

- Connect the Notion integration at a workspace-root page. Every ancestor of a shared page must stay readable by the integration.
- Reason: the excluded-pages check (REQ-057) walks the ancestors of each page. An ancestor that the integration cannot read (Notion answers 404) counts as excluded, and the connector then drops the page. If the integration is connected below an unshared page, the sync stores nothing.
- The worker sends the header `Notion-Version: 2022-06-28` (`NOTION_VERSION` in `aiad.connectors.teamos.connector`).
- Before the first sync on Dev (AIAD-102), check that the property names in `connectors/teamos/mapping.py` match the TeamOS databases.

## Source credentials (AIAD-270)

The Admin API stores `secret` and `account` encrypted. The worker builds the request header from them.

- **MOCO:** `secret` is the API key. The worker sends `Authorization: Token token=<secret>`.
- **Jira:** `account` is the email. `secret` is the API token. The worker sends HTTP Basic auth.
- **TeamOS (Notion):** `secret` is the integration token. The worker sends `Authorization: Bearer <secret>` and `Notion-Version`.

## HubSpot incremental sync limit (AIAD-153)

HubSpot CRM search returns at most 10,000 results per query. If a HubSpot incremental run fails
with a 400 error on the `after` token, run a backfill for the tenant. The backfill uses the list
endpoints, which have no such limit.
