# Tenant onboarding (REQ-085)

Scope: a tenant that has no connected source yet (EW-Tec and futurebrains). The delivery team and the Admin of the tenant do all steps as configuration. No code change and no release is needed.

Since 2026-12-16 (Tech Lead decision, migration 0061) the app has no onboarding checklist and no gate. No route answers 409 because of an open setup item. The app stores no contact of a tenant.

## Steps

1. Map the Entra groups of the tenant with the `aiad_owner` CLI (`aiad tenant-groups set`, below). Use the Admin and the Management group. Without the Admin group, no user of the tenant can open the Data sources page.
2. Before the first TeamOS import, add the HR pages and the other pages that management named to the list of pages to leave out (REQ-057). This step is required when the tenant uses TeamOS: no checklist asks for it, and the first import indexes every shared page that is not on the list. On the Data sources page, select "Pages to leave out" on the TeamOS card, or use `aiad excluded-pages import` (below).
3. Only when the tenant connects HubSpot with the sign-in: add the HubSpot account ID of the tenant to the allow-list of the HubSpot app of Code Invention (private distribution, at most 10 accounts; decision D3). Do this before the Admin signs in. The Admin who signs in must be a super admin of the HubSpot account or have "HubSpot Marketplace access". This step starts when the HubSpot sign-in is open (`../runbook.md`, "Sign-in connections"); it is not confirmed with a registered app.
4. The Admin connects the sources on the Data sources page and starts the first import. For a source with a sign-in, the Admin signs in with the AIAD service user of the tenant, or with an admin account that stays in the company.
5. The Admin reviews the clients and checks the standard dashboard on the Data sources page.

## Rules

- A tenant is live when it has stored access for at least one source (a `connector_credential` row). `aiad tenants live-keys` and the management evaluation set use this rule. The column `app.tenant.status` is not read.
- A tenant never sees the sources or the data of another tenant.

## Checks

- After step 4: `docker compose run --rm migrate aiad tenants live-keys` lists the tenant.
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
