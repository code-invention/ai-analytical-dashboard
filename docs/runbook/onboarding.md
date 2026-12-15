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
4. Completion happens on a save. When all four items are done, the same save sets the tenant status to `live`. It writes one audit entry, `onboarding.completed`. The entry holds the Admin, the time and no contact data. If the delivery team maps the Entra groups last, the tenant stays `onboarding` until the Admin saves once more (`PUT {}`).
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
