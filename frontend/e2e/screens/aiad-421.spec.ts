import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const client = { id: 'c1', name: 'Fabrikam Demo GmbH', links: [{ source: 'hubspot', sourceId: 'h1', name: 'Fabrikam Demo' }] };
const records = [
  { source: 'hubspot', sourceId: 'h2', name: 'Adventure Demo Ltd' },
  { source: 'notion', sourceId: 'n1', name: 'Tailspin Demo' },
];

async function mockApi(page: Page, withClient = true) {
  let clients = withClient ? [client] : [];
  let unlinked = records;
  const me = { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: ['admin'], activeTenant: tenant, tenants: [tenant] };
  await page.route('**/api/me', (route) => route.fulfill({ json: me }));
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/link-suggestions', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/admin/registry/clients/unlinked-records', (route) => route.fulfill({ json: unlinked }));
  await page.route('**/api/admin/registry/clients', (route) => route.fulfill({ json: clients }));
  await page.route('**/api/admin/registry/clients/c1/links', (route) => {
    const { sourceId } = route.request().postDataJSON() as { sourceId: string };
    const record = unlinked.find((u) => u.sourceId === sourceId)!;
    unlinked = unlinked.filter((u) => u !== record);
    clients = [{ ...client, links: [...client.links, record] }];
    return route.fulfill({ status: 201, json: {} });
  });
}

// A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015): the PNG is 1280 x 800.
async function open(browser: import('@playwright/test').Browser, withClient = true) {
  const context = await browser.newContext({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  const page = await context.newPage();
  await mockApi(page, withClient);
  await page.goto('/admin/mapping/clients');
  await expect(page.getByRole('heading', { level: 1, name: 'Map clients' })).toBeVisible();
  await expect(page.locator('[aria-busy="true"]')).toHaveCount(0);
  return { context, page };
}

async function shot(page: Page, folder: string, name: string) {
  const path = resolve('..', 'docs', 'design', 'screens', folder, `${name}-zoom200.png`);
  await page.screenshot({ path });
  const png = readFileSync(path);
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1280, 800]);
}

test.beforeEach(({ browserName }) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
});

test('[REQ-017] [REQ-076] the rename dialog at 200% zoom, with a field error', async ({ browser }) => {
  const { context, page } = await open(browser);
  await page.getByRole('button', { name: 'Rename Fabrikam Demo GmbH' }).click();
  await expect(page.getByLabel('Client name')).toBeFocused();
  await checkAxe(page);
  await shot(page, 'aiad-406', 'rename');
  await page.getByLabel('Client name').fill('');
  await page.getByRole('button', { name: 'Save name' }).click();
  await expect(page.getByText('Enter a name.')).toBeVisible();
  await expect(page.getByLabel('Client name')).toHaveAttribute('aria-invalid', 'true');
  await checkAxe(page);
  await shot(page, 'aiad-406', 'field-error');
  await context.close();
});

test('[REQ-017] [REQ-076] the delete dialog at 200% zoom', async ({ browser }) => {
  const { context, page } = await open(browser);
  await page.getByRole('button', { name: 'Delete Fabrikam Demo GmbH' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await checkAxe(page);
  await shot(page, 'aiad-406', 'delete');
  await context.close();
});

test('[REQ-017] [REQ-076] the link dialog at 200% zoom, with a field error and after a link', async ({ browser }) => {
  const { context, page } = await open(browser);
  await page.getByRole('button', { name: 'Link to a client for Tailspin Demo' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await checkAxe(page);
  await shot(page, 'aiad-405', 'dialog');
  await page.getByRole('button', { name: 'Link', exact: true }).click();
  await expect(page.getByText('Choose a client.')).toBeVisible();
  await checkAxe(page);
  await shot(page, 'aiad-405', 'dialog-error');
  await page.getByLabel('AIAD client', { exact: true }).selectOption({ label: 'Fabrikam Demo GmbH' });
  await page.getByRole('button', { name: 'Link', exact: true }).click();
  const toast = page.getByRole('status').filter({ hasText: 'Tailspin Demo is linked to Fabrikam Demo GmbH.' });
  await expect(toast).toBeVisible();
  await shot(page, 'aiad-405', 'toast');
  await context.close();
});

test('[REQ-017] [REQ-076] the Link to a client buttons are disabled without an AIAD client, at 200% zoom', async ({ browser }) => {
  const { context, page } = await open(browser, false);
  await expect(page.getByRole('button', { name: 'Link to a client for Tailspin Demo' })).toBeDisabled();
  await shot(page, 'aiad-405', 'disabled');
  await context.close();
});
