import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];

// The system dashboard: shared with every Management user, and never in a tab of the list.
const overview = { id: 'd1', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true };
const own = [
  { id: 'd2', title: 'Delivery health', kind: 'own', editable: true, prebuilt: false },
  { id: 'd3', title: 'Utilization by team', kind: 'own', editable: true, prebuilt: false },
  { id: 'd4', title: 'Billable hours', kind: 'own', editable: true, prebuilt: false },
  { id: 'd5', title: 'Absence planning', kind: 'own', editable: true, prebuilt: false },
];
const shared = [
  { id: 's1', title: 'Quarterly revenue review', kind: 'shared', editable: false, prebuilt: false },
  { id: 's2', title: 'Pipeline overview', kind: 'shared', editable: false, prebuilt: false },
];

const SOURCES = ['moco', 'jira', 'hubspot'].map((source) => ({
  source,
  lastSuccessAt: '2026-12-04T10:00:00Z',
  status: 'ok',
  message: '',
}));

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
  await page.route('**/api/freshness', (route) => route.fulfill({ json: SOURCES }));
  await page.route('**/api/dashboards', (route) =>
    route.request().method() === 'GET' ? route.fulfill({ json: dashboards }) : route.fulfill({ status: 500 }),
  );
}

test('[REQ-033] [REQ-076] both tabs list their dashboards as cards', async ({ page }) => {
  await mockApi(page, [overview, ...own, ...shared]);
  await page.goto('/dashboards');
  await expect(page.getByRole('heading', { level: 1, name: 'Dashboards' })).toBeVisible();
  await expect(page.getByText('6 dashboards')).toBeVisible();
  await expect(page.getByRole('tabpanel').getByRole('link', { name: 'Delivery health' })).toBeVisible();
  await expect(page.getByRole('tabpanel').getByRole('link', { name: 'Management Overview' })).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-mine');
  await page.getByRole('tab', { name: /Shared with me/ }).click();
  await expect(page.getByRole('link', { name: 'Pipeline overview' })).toBeVisible();
  // The Management Overview has its own menu item, so the tab does not repeat it.
  await expect(page.getByRole('tabpanel').getByRole('link', { name: 'Management Overview' })).toHaveCount(0);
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
  await mockApi(page, [overview, ...own]);
  await page.goto('/dashboards');
  const trigger = page.getByRole('button', { name: 'New dashboard' });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'New dashboard' });
  await expect(dialog.getByLabel('Title')).toBeFocused();
  // A new dashboard starts from something ready: the copy is the default.
  await expect(dialog.getByRole('radio', { name: 'A copy of the Management Overview' })).toBeChecked();
  await dialog.getByRole('button', { name: 'Create dashboard' }).click();
  await expect(dialog.getByRole('alert')).toHaveText('Enter a title.');
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-dialog');
  await dialog.getByRole('radio', { name: 'Widgets that I select' }).check();
  await dialog.getByRole('checkbox', { name: /Hours per team/ }).check();
  await expect(dialog.getByRole('checkbox', { name: /Delivery health per project/ })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-dialog-widgets');
  await page.keyboard.press('Escape');
  await expect(trigger).toBeFocused();
});

test('[REQ-033] [REQ-076] a dashboard of the user offers ready widgets, rename and delete', async ({ page }) => {
  await mockApi(page, own);
  // A full-width widget: the screenshot helper waits until the grid fills its container.
  const hours = { spec_version: 1, type: 'bar', title: 'Hours per team', query: { metric: 'hours', dimensions: ['team'] }, layout: { w: 12, h: 5 } };
  await page.route('**/api/dashboards/d2', (route) =>
    route.fulfill({
      json: { id: 'd2', title: 'Delivery health', kind: 'own', editable: true, widgets: [{ id: 'w1', x: 0, y: 0, spec: hours, sources: ['moco'] }] },
    }),
  );
  // The widget query is a POST: it needs the CSRF token.
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: [
          {
            widgetId: 'w1',
            columns: [{ name: 'team' }, { name: 'hours' }],
            rows: [['Platform', 160], ['Delivery', 149], ['Data', 138]],
            rowKeys: ['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000003'],
            filterNotes: [],
          },
        ],
      },
    }),
  );
  await page.goto('/dashboards/d2');
  await expect(page.getByRole('article', { name: 'Hours per team' })).toBeVisible();
  await page.getByRole('button', { name: 'Add widget' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a widget' });
  // The widget that the dashboard already has shows as added; the others take one click.
  await expect(dialog.getByRole('button', { name: 'Added: Hours per team' })).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Add Hours', exact: true })).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Add Delivery health per project' })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-add-widget');
  await dialog.getByRole('button', { name: 'Done' }).click();

  await page.getByRole('button', { name: 'More actions' }).click();
  await expect(page.getByRole('menuitem', { name: 'Rename' })).toBeVisible();
  await page.getByRole('menuitem', { name: 'Delete' }).click();
  const confirm = page.getByRole('dialog', { name: 'Delete this dashboard?' });
  await expect(confirm.getByRole('button', { name: 'Cancel' })).toBeFocused();
  await checkAxe(page);
  await saveScreens(page, 'aiad-317-delete');
  await confirm.getByRole('button', { name: 'Cancel' }).click();

  await page.getByRole('button', { name: 'Arrange' }).click();
  await expect(page.getByRole('button', { name: 'Remove widget' })).toBeVisible();
  await saveScreens(page, 'aiad-317-arrange');
});
