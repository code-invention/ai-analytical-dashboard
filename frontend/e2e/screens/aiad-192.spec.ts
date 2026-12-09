import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const widget = (id: string, type: string, title: string, x: number, y: number, query = {}, w = 4) => ({
  id,
  x,
  y,
  createdBy: 'u1',
  spec: { spec_version: 1, type, title, query, layout: { w, h: 9 } },
});
const widgets = [widget('w1', 'table', 'Recent bookings', 0, 0, { metric: 'hours' }, 12)];
const people = ['Ada Example', 'Grace Sample', 'Linus Demo', 'Edsger Test'];
const results = [
  {
    widgetId: 'w1',
    columns: [{ name: 'Person' }, { name: 'Project' }, { name: 'Hours' }],
    rows: Array.from({ length: 23 }, (_, i) => [people[i % 4], `Project ${(i % 5) + 1}`, 40 - i]),
    filterNotes: [],
  },
];

async function mockApi(page: Page) {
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
  // Every request with a date range returns the same rows with 100 more hours per earlier request.
  let ranged = 0;
  await page.route('**/api/query', (route) => {
    const body = route.request().postDataJSON() as { globalFilters?: { dateFrom?: string } };
    const bump = body.globalFilters?.dateFrom ? ++ranged * 100 : 0;
    const [first] = results;
    return route.fulfill({
      json: { results: [{ ...first, rows: first.rows.map(([a, b, h]) => [a, b, (h as number) + bump]) }] },
    });
  });
}

test('[REQ-025] [REQ-076] table widget: sort, filter, group and page with the keyboard', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page);
  await page.goto('/dashboards/d1');
  const rows = page.getByRole('row');
  await expect(page.getByText('Page 1 of 3')).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-192-table');

  await page.getByRole('button', { name: 'Hours' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('columnheader', { name: 'Hours' })).toHaveAttribute('aria-sort', 'descending');
  await page.getByRole('button', { name: 'Next page' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Page 2 of 3')).toBeVisible();

  await page.getByRole('searchbox', { name: 'Filter rows' }).fill('grace');
  await expect(rows).toHaveCount(6 + 1);
  await page.getByRole('combobox', { name: 'Group by' }).selectOption({ label: 'Project' });
  await expect(page.getByRole('button', { name: /Project 1 \(1\)/ })).toBeVisible();
  // Sorting while grouped sorts the column that was clicked.
  await page.getByRole('button', { name: 'Person' }).press('Enter');
  await expect(page.getByRole('columnheader', { name: 'Person' })).toHaveAttribute('aria-sort', 'ascending');
  await saveScreens(page, 'aiad-192-grouped');

  // The export button is live since AIAD-436; the download is tested in aiad-436.spec.ts.
  await expect(page.getByRole('button', { name: 'Export CSV' })).toBeVisible();
  await checkAxe(page);
});

test('[REQ-025] the table keeps its filter and grouping when a global filter changes and shows the new data on page 1', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page);
  await page.goto('/dashboards/d1');
  await page.getByRole('button', { name: 'Next page' }).press('Enter');
  await expect(page.getByText('Page 2 of 3')).toBeVisible();
  await page.getByRole('button', { name: '30 days' }).click();
  await page.getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByText('Page 1 of 3')).toBeVisible();
  await expect(page.getByRole('cell', { name: '140', exact: true })).toBeVisible();

  await page.getByRole('searchbox', { name: 'Filter rows' }).fill('grace');
  await page.getByRole('combobox', { name: 'Group by' }).selectOption({ label: 'Project' });
  await page.getByRole('button', { name: '90 days' }).click();
  await page.getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByRole('searchbox', { name: 'Filter rows' })).toHaveValue('grace');
  await expect(page.getByRole('combobox', { name: 'Group by' })).toHaveValue('1');
  await expect(page.getByRole('button', { name: /Project 1 \(1\)/ })).toBeVisible();
  await page.getByRole('button', { name: /Project 2 \(2\)/ }).click();
  await expect(page.getByRole('cell', { name: /^2\d\d$/ }).first()).toBeVisible();
});
