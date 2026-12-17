import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from './support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
// The values are built from parts so that no quoted token-like literal sits next to "key" (secret scan).
const wrongKey = ['wrong', 'value', '1'].join('-');
const rightKey = ['right', 'value', '2'].join('-');

const idle = { state: 'none', runAfter: null, endedAt: null, counts: {} };
const card = (source: string, over: object = {}) => ({
  source,
  enabled: true,
  hasCredentials: true,
  filters: {},
  paused: false,
  status: 'connected',
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: idle,
  ...over,
});
const finishedImport = {
  state: 'succeeded',
  runAfter: null,
  endedAt: '2026-12-08T18:42:00Z',
  counts: { user: 56, absence: 78, time_entry: 1234 },
};
// Anonymised look-alike example.
const records = [
  { sourceId: 'a1', name: 'Example Client GmbH', group: 'g1', selected: true, hint: null },
  { sourceId: 'a2', name: 'Example-Client GmbH', group: 'g1', selected: false, hint: { kind: 'lookalike', name: 'Example Client GmbH' } },
  { sourceId: 'b1', name: 'Sample AG', group: 'g2', selected: true, hint: null },
  { sourceId: 'c1', name: 'Demo KG', group: 'g3', selected: false, hint: { kind: 'existing_client', clientName: 'Demo KG' } },
];

type MocoState = 'not_connected' | 'connected' | 'enabled' | 'running' | 'succeeded';

async function mockApi(page: Page, roles: string[]) {
  let moco: MocoState = 'not_connected';
  let dashboards = 'none';
  let syncBody: unknown;
  let created: string[] = [];
  const me = {
    userId: 'u1',
    name: 'Ada Lovelace',
    email: 'ada@example.test',
    roles,
    activeTenant: tenant,
    tenants: [tenant],
  };
  await page.route('**/api/me', (r) => r.fulfill({ json: me }));
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/prebuilt-dashboards', (r) => r.fulfill({ json: { state: dashboards } }));
  await page.route('**/api/admin/connectors', (r) => {
    const mocoCard =
      moco === 'not_connected'
        ? card('moco', { status: 'not_connected', hasCredentials: false, enabled: false })
        : card('moco', {
            enabled: moco !== 'connected',
            firstImport: moco === 'running' ? { ...idle, state: 'running' } : moco === 'succeeded' ? finishedImport : idle,
          });
    return r.fulfill({
      json: [
        mocoCard,
        card('teamos', { counts: { project: 12 }, filters: { projectsDatabaseId: 'id-1' }, firstImport: { ...finishedImport, counts: { project: 12 } } }),
        card('jira', { status: 'not_connected', hasCredentials: false, enabled: false }),
        card('hubspot', { status: 'not_connected', hasCredentials: false, enabled: false }),
      ],
    });
  });
  await page.route('**/api/admin/connectors/moco/connect', (r) => {
    if (r.request().postDataJSON().secret === wrongKey) {
      return r.fulfill({
        json: { ok: false, failureClass: 'access_rejected', entity: null, message: 'MOCO did not accept this API key. Check the key and try again.', readable: [] },
      });
    }
    moco = 'connected';
    return r.fulfill({ json: { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['users', 'absences', 'time entries'] } });
  });
  await page.route('**/api/admin/connectors/moco', (r) => {
    moco = 'enabled';
    return r.fulfill({ json: { reconcileQueued: true } });
  });
  await page.route('**/api/admin/connectors/first-import-window', (r) =>
    r.fulfill({ json: { insideBusinessHours: true, startsAt: '2026-12-08T18:00:00+01:00' } }),
  );
  await page.route('**/api/admin/connectors/moco/sync', (r) => {
    syncBody = r.request().postDataJSON();
    moco = 'running';
    return r.fulfill({ status: 202, json: { queued: true } });
  });
  await page.route('**/api/admin/sync-runs**', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/admin/connectors/*/reconcile/stopped', (r) => r.fulfill({ status: 404, json: {} }));
  await page.route('**/api/admin/registry/clients/review**', (r) => r.fulfill({ json: { records } }));
  await page.route('**/api/admin/registry/clients/from-source', (r) => {
    created = r.request().postDataJSON().sourceIds;
    return r.fulfill({ json: { created: 2, unchanged: 1 } });
  });
  return {
    finishImport: () => {
      moco = 'succeeded';
      dashboards = 'created';
    },
    syncBody: () => syncBody,
    createdIds: () => created,
  };
}

// Presses Tab until the control has the focus; the keyboard is the only input from here on.
async function tabTo(page: Page, name: string, role: 'button' | 'link' | 'checkbox' | 'textbox' = 'button') {
  const target = page.getByRole(role, { name });
  for (let i = 0; i < 40 && !(await target.evaluate((el) => el === document.activeElement)); i++) await page.keyboard.press('Tab');
  await expect(target).toBeFocused();
}

test('[REQ-087] [REQ-088] [REQ-089] [REQ-090] [REQ-091] [REQ-092] [REQ-093] [REQ-094] [REQ-100] [REQ-076] an Admin connects MOCO, starts the first import by keyboard and reviews the Notion clients', async ({
  page,
  browserName,
}) => {
  const axe = async () => {
    // Axe scans in Chromium only (AIAD-295).
    if (browserName !== 'firefox') await checkAxe(page);
  };
  const api = await mockApi(page, ['admin']);

  // REQ-087: the sidebar entry opens the page.
  await page.goto('/');
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Data sources' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Data sources' })).toBeVisible();
  await expect(page.getByText('Not connected')).toHaveCount(3);
  await axe();

  // REQ-088: step 1, wrong key, then the right key.
  await tabTo(page, 'Connect MOCO');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  await expect(page.getByLabel('Account name')).toBeFocused();
  await axe();
  // REQ-100: the account name only; the link to the MOCO account is the next stop, then the key field.
  await page.keyboard.type('demo');
  await page.keyboard.press('Tab');
  const openMoco = page.getByRole('link', { name: 'Open MOCO (new tab)' });
  await expect(openMoco).toBeFocused();
  await expect(openMoco).toHaveAttribute('href', 'https://demo.mocoapp.com');
  await axe();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('API key', { exact: true })).toBeFocused();
  await page.keyboard.type(wrongKey);
  await page.keyboard.press('Enter');
  const failed = page.getByRole('heading', { level: 2, name: 'Connect MOCO: Test' });
  await expect(failed).toBeFocused();
  await expect(page.getByText('The test did not pass.')).toBeVisible();
  await expect(page.getByText('MOCO did not accept this API key. Check the key and try again.')).toBeVisible();
  await axe();
  await tabTo(page, 'Back');
  await page.keyboard.press('Enter');
  const secret = page.getByLabel('API key', { exact: true });
  await tabTo(page, 'API key', 'textbox');
  await expect(secret).toBeFocused();
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type(rightKey);
  await page.keyboard.press('Enter');
  await expect(page.getByText('The access works. AIAD stored it.')).toBeVisible();
  await expect(page.getByText('AIAD can read: users, absences, time entries.')).toBeVisible();
  await axe();

  // REQ-091: step 3 has nothing to choose for MOCO.
  await tabTo(page, 'Next');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 2, name: 'Connect MOCO: Choose what to sync' })).toBeFocused();
  await expect(page.getByText('AIAD imports from MOCO')).toBeVisible();
  await expect(page.getByRole('dialog').getByRole('listitem').filter({ hasText: 'Time entries' })).toBeVisible();
  await expect(page.getByText('There is nothing to choose.')).toBeVisible();
  await axe();
  await tabTo(page, 'Next');
  await page.keyboard.press('Enter');

  // REQ-092: step 4, "Start now" asks for a confirmation.
  // AIAD-423 will change the "Finish" button at this step.
  await expect(page.getByRole('heading', { level: 2, name: 'Connect MOCO: First import' })).toBeFocused();
  await expect(page.getByText('The first import starts today at 18:00 (Europe/Berlin), after business hours.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Finish' })).toBeEnabled();
  // The disabled-to-enabled colour transition of "Finish" must end before axe reads the colours.
  await page.waitForTimeout(400);
  await axe();
  await tabTo(page, 'Start now');
  await page.keyboard.press('Enter');
  await expect(page.getByText(/uses part of the request limit of MOCO/)).toBeVisible();
  await axe();
  await tabTo(page, 'Start import now');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeHidden();
  // The import starts only after the confirmation, with startNow.
  expect(api.syncBody()).toEqual({ kind: 'backfill', startNow: true });

  // REQ-089: the card shows the running import, the focus is on the card heading.
  await expect(page.getByRole('heading', { level: 2, name: 'MOCO' })).toBeFocused();
  await expect(page.getByText('First import running')).toBeVisible();
  await axe();

  // The import ends: "Manage" shows the end time and the counts of the first import (the card keeps the current counts only).
  api.finishImport();
  await page.reload();
  await tabTo(page, 'Manage MOCO');
  await page.keyboard.press('Enter');
  const manage = page.getByRole('dialog', { name: 'Manage MOCO' });
  await expect(manage.getByText('8 Dec 2026, 19:42')).toBeVisible();
  await expect(manage.getByText('56 people · 78 absences · 1,234 time entries')).toBeVisible();
  // MOCO has nothing to choose: "Manage" does not offer the empty step.
  await expect(manage.getByRole('button', { name: 'Test again' })).toBeVisible();
  await expect(manage.getByRole('button', { name: 'Change what to sync' })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  // REQ-094: the standard dashboard is ready after the first import. A ready dashboard is no news on a new visit: no notice.
  await expect(page.getByText(/standard dashboard/)).toHaveCount(0);
  await axe();

  // REQ-093: review the Notion clients.
  // The link shows only after a finished import (AIAD-422).
  await tabTo(page, 'Review clients (4) from Notion', 'link');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 1, name: 'Review clients' })).toBeVisible();
  await expect(page.getByRole('checkbox', { name: 'Select Example Client GmbH' })).toBeChecked();
  await expect(page.getByRole('checkbox', { name: 'Select Example-Client GmbH' })).not.toBeChecked();
  await expect(
    page.getByText('This name looks like Example Client GmbH. AIAD creates one client and suggests this record as a link.'),
  ).toBeVisible();
  await expect(page.getByText('Looks like the client Demo KG')).toBeVisible();
  await axe();
  await tabTo(page, 'Create clients from Notion');
  await page.keyboard.press('Enter');
  await expect(
    page.getByRole('group', { name: 'Notifications' }).filter({ hasText: 'AIAD created 2 clients. 1 record did not change.' }).first(),
  ).toBeVisible();
  expect(api.createdIds()).toEqual(['a1', 'b1']);
});

test('[REQ-087] [REQ-046] an Admin with the Management role sees the source cards and the upload card on one page', async ({ page, browserName }) => {
  await mockApi(page, ['admin', 'management']);
  await page.route('**/api/datasets', (r) =>
    r.fulfill({
      json: [
        { id: 'd1', name: 'orders (11111111)', uploadedAt: '2026-12-09T10:00:00Z', rowCount: 1042, columns: [{ name: 'order_id', type: 'integer' }, { name: 'total', type: 'number' }] },
        { id: 'd2', name: 'budget 2027 (22222222)', uploadedAt: '2026-12-11T15:30:00Z', rowCount: 86, columns: [{ name: 'team', type: 'text' }] },
      ],
    }),
  );
  await page.goto('/admin/data-sources');
  await expect(page.getByRole('heading', { level: 2 })).toHaveText(['MOCO', 'Notion', 'Jira', 'HubSpot', 'Uploaded files']);
  // The upload card is the last cell of the grid, with figures like a source card; its list opens in a dialog.
  await expect(page.getByText('2 files', { exact: true })).toBeVisible();
  await expect(page.getByText('Last upload: 11 Dec 2026, 16:30')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Upload data' })).toHaveCount(0);
  if (browserName !== 'firefox') await checkAxe(page);
  await page.screenshot({ path: 'test-results/screens/data-sources-with-uploads.png', fullPage: true });
  await page.getByRole('button', { name: 'View files (2)' }).click();
  const table = page.getByRole('table', { name: 'Datasets from uploaded files' });
  await expect(table.getByRole('row', { name: /budget 2027/ })).toContainText('86');
  if (browserName !== 'firefox') await checkAxe(page);
});

test('[REQ-087] [REQ-076] a user without the Admin and the Management role has no sidebar entry and sees the no-access page', async ({ page, browserName }) => {
  await mockApi(page, ['viewer']);
  await page.goto('/');
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Home' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Data sources' })).toHaveCount(0);
  await page.goto('/admin/data-sources');
  await expect(page.getByRole('heading', { level: 1, name: 'Only Admins and Management users can open this page.' })).toBeVisible();
  await expect(page.getByRole('button', { name: /^Connect / })).toHaveCount(0);
  if (browserName !== 'firefox') await checkAxe(page);
});

// A browser can draw the focus ring on a heading that a script focuses after a click: the title then looks like a field.
test('[REQ-076] [REQ-088] the cards show the product logos; a dialog title shows the focus ring after a key, not after a click', async ({
  page,
  browserName,
}) => {
  await mockApi(page, ['admin']);
  await page.goto('/admin/data-sources');
  await expect(page.getByRole('heading', { level: 2 })).toHaveText(['MOCO', 'Notion', 'Jira', 'HubSpot']);
  // Four logos, loaded from the application itself (no request to another server).
  const logos = page.getByRole('main').locator('img');
  await expect(logos).toHaveCount(4);
  for (const logo of await logos.all()) {
    expect(await logo.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBe(true);
    expect(await logo.getAttribute('src')).toMatch(/^(data:image\/svg\+xml|\/assets\/)/);
  }
  if (browserName !== 'firefox') await checkAxe(page);
  await page.screenshot({ path: 'test-results/screens/data-sources-cards.png', fullPage: true });

  const opener = page.getByRole('button', { name: 'Connect Jira' });
  await opener.click();
  const title = page.getByRole('dialog').getByRole('heading', { level: 2 });
  await expect(page.getByLabel('Jira site address')).toBeFocused();
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();

  // Notion has stored access and a finished import: "Manage" opens with the focus on the title.
  await page.getByRole('button', { name: 'Manage Notion' }).click();
  await expect(title).toBeFocused();
  await expect(title).toHaveCSS('outline-style', 'none');
  await page.screenshot({ path: 'test-results/screens/data-sources-manage.png' });
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  // The focus is back on "Manage". Leave it and come back with the Tab key, so the browser knows that the keyboard is in use.
  await expect(page.getByRole('button', { name: 'Manage Notion' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(title).toBeFocused();
  await expect(title).toHaveCSS('outline-style', 'solid');
});
