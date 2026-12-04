import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };
const hoursAgo = (h: number) => new Date(Date.now() - h * 3600 * 1000).toISOString();

async function mockApi(page: Page, withData: boolean) {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        name: 'Ada Lovelace',
        email: 'ada@example.test',
        activeTenant: tenant,
        roles: ['management'],
        tenants: [tenant],
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'csrf' } }));
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: withData
        ? [
            {
              source: 'moco',
              lastSuccessAt: hoursAgo(1),
              status: 'ok',
              message: '',
            },
            {
              source: 'hubspot',
              lastSuccessAt: hoursAgo(30),
              status: 'stale',
              message: 'Last sync is old',
            },
            {
              source: 'jira',
              lastSuccessAt: null,
              status: 'not_connected',
              message: '',
            },
          ]
        : [],
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({
      json: withData
        ? ['Revenue by month', 'Team utilization', 'Pipeline by stage'].map((title, i) => ({
            id: `00000000-0000-4000-8000-00000000000${i + 1}`,
            title,
            kind: 'own',
            editable: true,
            prebuilt: false,
          }))
        : [],
    }),
  );
  await page.route('**/api/chat/sessions', (route) =>
    route.fulfill({
      json: withData
        ? [
            { id: 's1', title: 'Hours by team', createdAt: hoursAgo(0.2) },
            {
              id: 's2',
              title: 'Open deals this quarter',
              createdAt: hoursAgo(26),
            },
          ]
        : [],
    }),
  );
}

// Axe crashes the Firefox page here (as in AIAD-318 to AIAD-324), so Firefox skips the scan.
async function shoot(page: Page, name: string, browserName: string) {
  if (browserName !== 'firefox') await checkAxe(page);
  await saveScreens(page, `aiad-326-${name}`);
}

test('[REQ-083] [REQ-013] [REQ-076] Home for a Management user with data', async ({ page, browserName }) => {
  await mockApi(page, true);
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Welcome, Ada' })).toBeVisible();
  await expect(
    page.getByRole('region', { name: 'Start here' }).getByRole('link', { name: 'Management Overview' }),
  ).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Data freshness' })).toBeVisible();
  await expect(page.getByText('Never synced', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Hours by team' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Team utilization' })).toBeVisible();
  await shoot(page, 'with-data', browserName);
});

test('[REQ-083] [REQ-076] Home for a new user with empty lists', async ({ page, browserName }) => {
  await mockApi(page, false);
  await page.goto('/');
  await expect(page.getByText('No dashboards yet')).toBeVisible();
  await expect(page.getByText('No conversations yet')).toBeVisible();
  await shoot(page, 'empty', browserName);
});
