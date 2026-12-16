# Tenant onboarding (AIAD-211, REQ-085)

Scope: a tenant that is not yet `live` (EW-Tec and futurebrains). The delivery team and the Admin of the tenant do all steps as configuration. No code change and no release is needed.

## What the checklist blocks

The checklist has four configuration items. While one is open, the tenant status stays `onboarding`. The API then answers 409 on each route that stores access or switches a connector on:

- `POST /api/admin/connectors/{source}/connect`
- `PUT /api/admin/connectors/{source}` with `enabled: true`
- `POST /api/admin/connectors/{source}/resume`
- `GET /api/admin/connectors/teamos/oauth/start`

The 409 body lists the open items by key. It holds no personal data.

The Notion sign-in callback (`GET /api/admin/connectors/teamos/oauth/callback`) is also guarded. It is a browser redirect, so it does not answer 409: it saves nothing and redirects to step 1 of the dialog with `oauth=failed`.

These actions stay open while the checklist is incomplete: read routes, pause, and remove access.

The four data steps show progress only. They never cause a 409.

## Configuration items

| Key | Done when | Who |
|---|---|---|
| `contact` | The named contact has a name and a valid email address. | Admin of the tenant |
| `sources` | The list of planned sources has at least one source. | Admin of the tenant |
| `entraGroups` | The group map holds one group for the Admin role and one for the Management role. | Delivery team, with the `aiad_owner` CLI |
| `excludedPages` | The Admin reviewed the excluded-pages list. An empty list is valid. | Admin of the tenant |

## Steps

1. Map the Entra groups of the tenant with the `aiad_owner` CLI. Use the Admin and the Management group.
2. The Admin opens the Onboarding page (`/admin/onboarding`) and reads the open items. The page uses `GET /api/admin/onboarding-checklist`. While a configuration item is open, the Data sources page names the open items and shows no Connect button.
3. The Admin saves the contact, the planned sources and the review flag with `PUT /api/admin/onboarding-checklist`. The body names only the fields to change.
4. Completion happens on a save. When all four items are done, the same save sets the tenant status to `live`. It writes one audit entry, `onboarding.completed`. The entry holds the Admin, the time and no contact data. If the delivery team maps the Entra groups last, the tenant stays `onboarding` until the Admin selects "Finish setup" on the Onboarding page. The button sends a save without values (`PUT {}`).
5. The Admin connects the sources on the Data sources page and starts the first import.
6. The Admin reviews the clients and checks the standard dashboards. The data steps change to `done` by themselves.

## Rules

- The checklist never re-opens. After completion, a save that turns a done item into an open one answers 422. A save that clears nothing always works. A live tenant keeps its connections.
- A change of the contact after completion is allowed. The status stays `live`.
- Only an Admin of the tenant reads and writes the checklist. Other roles get 403. A tenant never sees the checklist of another tenant.
- Tenants that had stored access (a `connector_credential` row) when migration 0056 ran, and tenants that were already `live`, are `live`. Their items may be open, and `complete` is `false` until the Admin fills them in. Check them with the same GET.

## Checks

- Before you start: `GET /api/admin/onboarding-checklist` shows `status: onboarding` and four open items.
- After step 4: the same call shows `status: live`, `complete: true`, and four `done` configuration items.
- Isolation: run `cd backend && uv run pytest -q tests/isolation` after you onboard a tenant.

## Operator commands that run as `aiad_owner`

These commands run as `aiad_owner`, which has BYPASSRLS. In `deploy/compose.yaml`, only the `db` and `migrate` services have `AIAD_OWNER_DB_PASSWORD`. Run them in the `migrate` service. Do not add the owner password to the `api` or `worker` service.

Run them as the deploy user with the deployed SHA. See `README.md`, "How to run a `docker compose` command on the VM". The file to import must be readable for the container user.

### `aiad tenant-groups set` (AIAD-124)

```
docker compose run --rm migrate aiad tenant-groups set <tenant> <management|admin> <group_object_id>
```

- Maps one Entra group object ID to a tenant and a role. The role is `management` or `admin` (`backend/src/aiad/cli.py`).
- A repeated call with the same values is safe. The output is `added` or `already set`.
- Exit `0`: the mapping was added or was already set.
- Exit `1`: the tenant is unknown.
- Exit `2`: the role is not valid, or `group_object_id` is empty.
- The CLI has no command that removes a mapping.

### `aiad excluded-pages import <tenant> <file>` (AIAD-135)

The compose file mounts no host folder into `migrate`. Mount the file as read-only, as the case import in `../runbook.md` does:

```
docker compose run --rm -v <absolute path of the file>:/tmp/pages.txt:ro migrate aiad excluded-pages import <tenant> /tmp/pages.txt
```

File rules (`backend/src/aiad/admin/excluded_pages.py`, `parse_import`):
- Plain text. One page ID per line.
- A page ID has 32 hexadecimal characters. A dash and capital letters are accepted. The code removes them.
- Blank lines and lines that start with `#` are skipped.
- A line with more than one word is an error, including a page ID with a comment after it. An error names the line number only.

Output on success: `<tenant>: <n> added, <m> already listed`.

Exit codes:
- `0`: the import ran.
- `1`: the tenant is unknown, the file cannot be read, a line is not valid, or the file has no page ID.
- `2`: the tenant is empty, or an argument is missing.

Effect: an import with at least one new page queues one TeamOS reconcile job for the tenant. The job removes the stored data of the excluded pages (REQ-009). Agree the import with the Admin before you run it.

### `aiad moco-areas` (AIAD-267, REQ-086)

```
docker compose run --rm migrate aiad moco-areas show <tenant>
docker compose run --rm migrate aiad moco-areas set <tenant> [--on <areas>] [--off <areas>]
```

- `show` lists every MOCO area with `on` or `off`. The default is `on` for `users`, `absences` and `time_entries` only.
- `set` takes area names with commas between them. Give `--on`, `--off` or both. Run it only after a Management decision and a reviewed change (OQ-47).
- The next MOCO run of that tenant uses the new state. Other tenants do not change.
- An area that is switched off is not fetched again. The stored records stay.
- Exit `1`: an unknown tenant or area, no `--on` and no `--off`, the same area in both lists, or a tenant configuration that cannot be read. Nothing is written. Exit `2`: an empty tenant or a missing argument.
