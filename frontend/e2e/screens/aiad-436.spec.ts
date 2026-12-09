import { readFile } from 'node:fs/promises';
import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const widgetQuery = { metric: 'hours' };
const csv = 'Person,Hours\r\nAda Example,12\r\nGrace Sample,8\r\n';

async function mockApi(page: Page, exportStatus = 200) {
  const exportBodies: unknown[] = [];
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
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [{ id: 'c1', name: 'Synthetic Client 1' }] }));
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Delivery',
        kind: 'own',
        editable: false,
        widgets: [
          {
            id: 'w1',
            x: 0,
            y: 0,
            createdBy: 'u1',
            spec: {
              spec_version: 1,
              type: 'table',
              title: 'Recent bookings',
              query: widgetQuery,
              layout: { w: 12, h: 9 },
            },
          },
        ],
      },
    }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: [
          {
            widgetId: 'w1',
            columns: [{ name: 'Person' }, { name: 'Hours' }],
            rows: [
              ['Ada Example', 12],
              ['Grace Sample', 8],
            ],
            filterNotes: [],
          },
        ],
      },
    }),
  );
  await page.route('**/api/query/export', (route) => {
    exportBodies.push(route.request().postDataJSON());
    return exportStatus === 200
      ? route.fulfill({ status: 200, contentType: 'text/csv', body: csv })
      : route.fulfill({ status: exportStatus, json: { title: 'Server error' } });
  });
  return exportBodies;
}

async function pickClient(page: Page) {
  await page.getByRole('combobox', { name: 'Clients' }).click();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Remove client Synthetic Client 1' })).toBeVisible();
}

test('[REQ-025] [REQ-076] Export CSV saves the file with the global filters, the table filter and the sort', async ({
  page,
  browserName,
}) => {
  const bodies = await mockApi(page);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('cell', { name: 'Ada Example' })).toBeVisible();
  if (browserName === 'chromium') await checkAxe(page);

  await pickClient(page);
  await page.getByRole('button', { name: '30 days' }).click();
  await page.getByRole('button', { name: 'Apply' }).click();
  await page.getByRole('searchbox', { name: 'Filter rows' }).fill('example');
  await page.getByRole('button', { name: 'Hours' }).press('Enter');
  await expect(page.getByRole('columnheader', { name: 'Hours' })).toHaveAttribute('aria-sort', 'descending');

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export CSV' }).press('Enter');
  const file = await download;
  expect(file.suggestedFilename()).toBe('Recent bookings.csv');
  expect(await readFile((await file.path()) as string, 'utf8')).toBe(csv);

  expect(bodies).toHaveLength(1);
  const body = bodies[0] as { query: unknown; globalFilters: { dateFrom?: string; clientIds?: string[] } };
  expect(body.query).toEqual(widgetQuery);
  expect(body.globalFilters.clientIds).toEqual(['c1']);
  expect(body.globalFilters.dateFrom).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  expect(body).toMatchObject({ tableFilter: 'example', sort: { column: 'Hours', direction: 'desc' } });
});

test('[REQ-025] a failed export shows an alert and the button works again', async ({ page }) => {
  await mockApi(page, 500);
  await page.goto('/dashboards/d1');
  const button = page.getByRole('button', { name: 'Export CSV' });
  await button.click();
  await expect(page.getByRole('alert').filter({ hasText: 'The export failed' })).toBeVisible();
  await expect(button).toBeEnabled();
});
