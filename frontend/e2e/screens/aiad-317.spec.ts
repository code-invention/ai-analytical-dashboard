import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];

const own = [
  { id: 'd1', title: 'Management Overview', kind: 'own', editable: true, prebuilt: true },
  { id: 'd2', title: 'Delivery health', kind: 'own', editable: true, prebuilt: false },
  { id: 'd3', title: 'Utilization by team', kind: 'own', editable: true, prebuilt: false },
  { id: 'd4', title: 'Billable hours', kind: 'own', editable: true, prebuilt: false },
  { id: 'd5', title: 'Absence planning', kind: 'own', editable: true, prebuilt: false },
];
const shared = [
  { id: 's1', title: 'Quarterly revenue review', kind: 'shared', editable: false, prebuilt: false },
  { id: 's2', title: 'Pipeline overview', kind: 'shared', editable: false, prebuilt: false },
];

async function mockApi(page: Page, dashboards: unknown[]) {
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
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards', (route) =>
    route.request().method() === 'GET' ? route.fulfill({ json: dashboards }) : route.fulfill({ status: 500 }),
  );
}

test('[REQ-033] [REQ-076] both tabs list their dashboards as cards', async ({ page }) => {
  await mockApi(page, [...own, ...shared]);
  await page.goto('/dashboards');
  await expect(page.getByRole('heading', { level: 1, name: 'Dashboards' })).toBeVisible();
  await expect(page.getByText('7 dashboards')).toBeVisible();
  await expect(page.getByRole('tabpanel').getByRole('link', { name: 'Management Overview' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-mine');
  await page.getByRole('tab', { name: /Shared with me/ }).click();
  await expect(page.getByRole('link', { name: 'Pipeline overview' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-shared');
});

test('[REQ-033] [REQ-076] the empty state offers New dashboard', async ({ page }) => {
  await mockApi(page, []);
  await page.goto('/dashboards');
  await expect(page.getByRole('heading', { name: 'No dashboards yet' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-empty');
});

test('[REQ-033] [REQ-076] the create dialog opens, validates and closes with Esc', async ({ page }) => {
  await mockApi(page, own);
  await page.goto('/dashboards');
  const trigger = page.getByRole('button', { name: 'New dashboard' });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'New dashboard' });
  await expect(dialog.getByLabel('Title')).toBeFocused();
  await dialog.getByRole('button', { name: 'Create dashboard' }).click();
  await expect(dialog.getByRole('alert')).toHaveText('Enter a title.');
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-dialog');
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
});
