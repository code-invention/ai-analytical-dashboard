import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const widget = (id: string, type: string, title: string, x: number, y: number, query = {}, w = 4) => ({
  id,
  x,
  y,
  createdBy: 'u1',
  spec: { spec_version: 1, type, title, query, layout: { w, h: 4 } },
});
const widgets = [
  widget('w1', 'kpi', 'Billable hours', 0, 0, { target: 1200 }),
  widget('w2', 'bar', 'Hours per month', 4, 0, {}, 8),
  widget('w3', 'table', 'Recent bookings', 0, 4, {}, 8),
  widget('w4', 'kpi', 'Open tickets', 8, 4),
];
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'];
const data = {
  w1: {
    widgetId: 'w1',
    columns: [{ name: 'Hours' }],
    rows: [[1234.5]],
    filterNotes: [],
  },
  w2: {
    widgetId: 'w2',
    columns: [{ name: 'Month' }, { name: 'Hours' }],
    rows: months.map((m, i) => [m, 900 + i * 40]),
    filterNotes: [],
  },
  w3: {
    widgetId: 'w3',
    columns: [{ name: 'Person' }, { name: 'Project' }, { name: 'Hours' }],
    rows: [
      ['Ada Example', 'Customer portal', 36.5],
      ['Grace Sample', 'Reporting', 28],
    ],
    filterNotes: [],
  },
  w4: {
    widgetId: 'w4',
    columns: [{ name: 'Open' }],
    rows: [],
    filterNotes: [],
    freshness: [{ source: 'jira', lastSuccessAt: null, status: 'not_connected' }],
  },
};

async function mockApi(page: Page, onQuery: (count: number) => Promise<unknown> | void) {
  let count = 0;
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        email: 'ada@example.test',
        activeTenant: tenants[0],
        roles: ['management'],
        tenants,
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Delivery',
        kind: 'own',
        editable: false,
        widgets,
      },
    }),
  );
  await page.route('**/api/query', async (route) => {
    count += 1;
    await onQuery(count);
    await route.fulfill({
      json: {
        results: Object.values(data).filter((r) => r.widgetId !== 'w3' || count > 1),
      },
    });
  });
  return () => count;
}

test('[REQ-024] [REQ-076] slow query: each widget shows a skeleton with the loading text', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, () => new Promise(() => {}));
  await page.goto('/dashboards/d1');
  await expect(page.getByText('Loading the widget data')).toHaveCount(widgets.length);
  await checkAxe(page);
  await saveScreens(page, 'aiad-338-loading');
});

test('[REQ-024] [REQ-076] a missing result shows the error state and Retry (mouse) loads it', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  const queries = await mockApi(page, async () => {});
  await page.goto('/dashboards/d1');
  await expect(page.getByText('1,234.5')).toBeVisible();
  await expect(page.getByRole('alert')).toContainText('Could not load this widget');
  await expect(page.getByText('The source is not connected yet.')).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-338-states');
  await page.getByRole('button', { name: 'Retry' }).click();
  await expect(page.getByRole('cell', { name: 'Ada Example' })).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(queries()).toBe(2);
});

test('[REQ-024] [REQ-076] Retry works by keyboard', async ({ page }) => {
  const queries = await mockApi(page, async () => {});
  await page.goto('/dashboards/d1');
  const retry = page.getByRole('button', { name: 'Retry' });
  await retry.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('cell', { name: 'Ada Example' })).toBeVisible();
  expect(queries()).toBe(2);
});
