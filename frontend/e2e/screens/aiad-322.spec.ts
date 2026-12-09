import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const titles = ['Hours billed', 'Open projects', 'Active clients', 'Overdue issues', 'Utilisation', 'Open deals'];
const widgets = titles.map((title, i) => ({
  id: `w${i + 1}`,
  x: (i % 3) * 4,
  y: Math.floor(i / 3) * 3,
  createdBy: 'u1',
  spec: {
    spec_version: 1,
    type: 'kpi',
    title,
    query: {},
    layout: { w: 4, h: 3 },
  },
}));

// axe crashes the Firefox page in these specs (same as AIAD-318); Chromium covers them.
test.skip(({ browserName }) => browserName === 'firefox', 'axe crashes the Firefox page');

async function mockApi(page: Page, editable: boolean) {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        activeTenant: tenants[0],
        roles: ['management'],
        tenants,
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: [
        {
          source: 'moco',
          lastSuccessAt: new Date().toISOString(),
          status: 'ok',
          message: 'Data is current.',
        },
      ],
    }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Delivery overview',
        kind: 'own',
        editable,
        widgets,
      },
    }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: widgets.map((w, i) => ({
          widgetId: w.id,
          columns: [{ name: 'value', type: 'number' }],
          rows: [[(i + 1) * 128]],
          filterNotes: [],
        })),
      },
    }),
  );
}

async function open(page: Page, editable = true) {
  await mockApi(page, editable);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('heading', { level: 1, name: 'Delivery overview' })).toBeVisible();
  await expect(page.getByText('Loading the widget data')).toHaveCount(0);
}

test('[REQ-033] [REQ-076] an editable dashboard with Arrange off shows a clean view', async ({ page }) => {
  await open(page);
  await expect(page.getByText('Updated just now')).toBeVisible();
  for (const name of ['Ask AI about this dashboard', 'Arrange', 'Share', 'Add widget'])
    await expect(page.getByRole(name.startsWith('Ask') ? 'link' : 'button', { name })).toBeVisible();
  await expect(page.getByRole('article')).toHaveCount(6);
  // Only the drill-down value buttons (AIAD-195) may be in the grid; no layout control.
  await expect(page.getByRole('region', { name: 'Dashboard widgets' }).getByRole('button', { name: /^(?!.*show records)/i })).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-322-arrange-off');
});

test('[REQ-026] [REQ-076] Arrange on shows the layout buttons on every widget', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: 'Arrange' }).click();
  await expect(page.getByRole('button', { name: 'Move right' })).toHaveCount(6);
  await checkAxe(page);
  await saveScreens(page, 'aiad-322-arrange-on');
});

test('[REQ-033] [REQ-076] the Share dialog opens over the page', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: 'Share', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Share this dashboard' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-322-share-dialog');
});

test('[REQ-033] a view-only dashboard has no Share, Add widget or Arrange control', async ({ page }) => {
  await open(page, false);
  await expect(page.getByText('View only')).toBeVisible();
  for (const name of ['Arrange', 'Share', 'Add widget'])
    await expect(page.getByRole('button', { name, exact: true })).toHaveCount(0);
  await checkAxe(page);
});
