import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];

const metrics = [
  {
    key: 'hours',
    title: 'Hours',
    source: 'moco',
    definitionText: 'All hours that people logged in MOCO, billable or not. A dashboard counts the days of its period.',
  },
  { key: 'pipeline', title: 'Deals', source: 'hubspot', definitionText: 'The number of all HubSpot deals, in every stage.' },
  {
    key: 'delivery_health',
    title: 'Delivery health',
    source: 'jira',
    definitionText:
      'Three figures for each Jira project. Overdue share: the open issues whose sprint has ended, divided by all open issues. Sprint completion: the resolved issues divided by all issues of the latest started sprint. Open bugs: the unresolved issues of the type Bug.',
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
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/metrics', (route) => route.fulfill({ json: metrics }));
}

test.beforeEach(async ({ page }) => mockApi(page));

test('[REQ-020] [REQ-076] Metrics lists each metric with its source and its definition', async ({ page }) => {
  await page.goto('/metrics');
  const table = page.getByRole('table', { name: 'Metrics' });
  await expect(table.getByRole('row')).toHaveCount(4);
  await expect(table.getByRole('row', { name: /Deals HubSpot The number of all HubSpot deals/ })).toBeVisible();
  // Read only: no draft, no approval.
  await expect(page.getByRole('main').getByRole('button')).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-319-metrics');
});
