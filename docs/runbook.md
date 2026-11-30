# Runbook

This file grows with the operations runbook (AIAD-222). It holds the setup rules that code depends on.

## TeamOS (Notion) integration setup

- Connect the Notion integration at a workspace-root page. Every ancestor of a shared page must stay readable by the integration.
- Reason: the excluded-pages check (REQ-057) walks the ancestors of each page. An ancestor that the integration cannot read (Notion answers 404) counts as excluded, and the connector then drops the page. If the integration is connected below an unshared page, the sync stores nothing.
- The worker sends the header `Notion-Version: 2022-06-28` (`NOTION_VERSION` in `aiad.connectors.teamos.connector`).
- Before the first sync on Dev (AIAD-102), check that the property names in `connectors/teamos/mapping.py` match the TeamOS databases.
