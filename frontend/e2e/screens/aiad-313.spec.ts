import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [
  { id: 't1', name: 'Northwind Demo', roles: ['management'] },
  { id: 't2', name: 'Contoso Demo', roles: ['management'] },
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
  await page.route('**/api/freshness', (route) =>
    route.fulfill({
      json: [
        { source: 'moco', lastSuccessAt: '2026-12-04T08:15:00Z', status: 'ok', message: 'Data is current.' },
        { source: 'jira', lastSuccessAt: '2026-12-04T08:10:00Z', status: 'ok', message: 'Data is current.' },
      ],
    }),
  );
  await page.route('**/api/metrics', (route) =>
    route.fulfill({
      json: [
        {
          key: 'billable_ratio',
          definition_status: 'approved',
          version: 2,
          definitionText: 'Billable hours divided by booked hours.',
          approvedBy: 'u2',
          approverName: 'Grace Hopper',
          approvedAt: '2026-11-20T09:00:00Z',
          latestVersion: 2,
          pendingDraft: false,
        },
        {
          key: 'utilization',
          definition_status: 'draft',
          version: null,
          definitionText: null,
          approvedBy: null,
          approverName: null,
          approvedAt: null,
          latestVersion: 1,
          pendingDraft: true,
        },
      ],
    }),
  );
}

test.beforeEach(async ({ page }) => mockApi(page));

test('[REQ-083] [REQ-076] Home sits in the app shell', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Welcome to AIAD' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Home' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await expect(page.getByRole('region', { name: 'Data freshness' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-313-home');
});

test('[REQ-083] [REQ-076] Metrics sits in the app shell', async ({ page }) => {
  await page.goto('/metrics');
  await expect(page.getByRole('heading', { level: 1, name: 'Metrics' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Metrics' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await checkAxe(page);
  await saveScreens(page, 'aiad-313-metrics');
});

test('[REQ-076] the account menu opens by keyboard and Esc returns focus to the trigger', async ({ page }) => {
  await page.goto('/');
  const trigger = page.getByRole('button', { name: 'Account menu' });
  await trigger.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('menuitem', { name: 'Sign out' })).toBeFocused();
  await expect(page.getByText('Ada Lovelace').first()).toBeVisible();
  await saveScreens(page, 'aiad-313-account-menu');
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
});
