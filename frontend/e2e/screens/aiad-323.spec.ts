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
  widget('w4', 'line', 'Utilization', 8, 4),
  widget('w5', 'kpi', 'Open invoices', 0, 8),
];
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const results = [
  { widgetId: 'w1', columns: [{ name: 'Hours' }], rows: [[1234.5]], filterNotes: [] },
  {
    widgetId: 'w2',
    columns: [{ name: 'Month' }, { name: 'Hours' }],
    rows: months.map((m, i) => [m, 900 + i * 40]),
    filterNotes: [],
  },
  {
    widgetId: 'w3',
    columns: [{ name: 'Person' }, { name: 'Project' }, { name: 'Hours' }],
    rows: [
      ['Ada Example', 'Customer portal', 36.5],
      ['Grace Sample', 'Reporting', 28],
      ['Linus Demo', 'Data platform', 19.25],
    ],
    filterNotes: [],
  },
  {
    widgetId: 'w4',
    columns: [{ name: 'Month' }, { name: 'Utilization' }],
    rows: months.slice(0, 6).map((m, i) => [m, 62 + i * 3]),
    filterNotes: [],
  },
  { widgetId: 'w5', columns: [{ name: 'Open' }], rows: [], filterNotes: [] },
];

async function mockApi(page: Page, queryStatus = 200) {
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
    route.fulfill({ json: { id: 'd1', title: 'Delivery', kind: 'own', editable: false, widgets } }),
  );
  await page.route('**/api/query', (route) =>
    queryStatus === 200 ? route.fulfill({ json: { results } }) : route.fulfill({ status: queryStatus, json: {} }),
  );
}

test('[REQ-024] [REQ-034] [REQ-076] widgets: stat card, quiet charts, table and empty state', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page);
  await page.goto('/dashboards/d1');
  await expect(page.getByText('1,234.5')).toBeVisible();
  await expect(page.getByText('Above target')).toBeVisible();
  await expect(page.getByRole('img', { name: /Bar chart: Hours per month/ })).toBeVisible();
  await expect(page.getByRole('img', { name: /Line chart: Utilization/ })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'No data yet' })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Hours' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-323-widgets');
});

test('[REQ-024] a failed query shows the widget error state', async ({ page, browserName }) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, 500);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('alert').filter({ hasText: 'Could not load this widget' })).toHaveCount(widgets.length);
  await checkAxe(page);
  await saveScreens(page, 'aiad-323-failed');
});
