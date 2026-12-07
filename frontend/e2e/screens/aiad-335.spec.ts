import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const widget = (id: string, title: string, sources: string[], x: number, y: number, w = 4, type = 'kpi') => ({
  id,
  x,
  y,
  createdBy: 'u1',
  sources,
  spec: { spec_version: 1, type, title, query: { metric: id }, layout: { w, h: 3 } },
});
// The saved layout of the "moved" case: Billable hours and Utilization sit where Delivery health was.
const widgets = (moved = false) => [
  widget('w1', 'Billable hours', ['moco'], 0, 0),
  widget('w2', 'Delivery health', ['jira'], 4, 0),
  widget('w3', 'Open deals', ['hubspot'], 8, 0),
  widget('w4', 'Utilization', ['moco'], moved ? 4 : 0, moved ? 0 : 3),
  widget('w5', 'Recent bookings', ['moco'], 0, 6, 12, 'table'),
];
const entry = (source: string) => ({ source, lastSuccessAt: '2026-12-04T10:00:00Z', status: 'ok', message: '' });

async function mockApi(page: Page, connectors: string[], moved = false) {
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
  await page.route('**/api/freshness', (route) => route.fulfill({ json: connectors.map(entry) }));
  await page.route('**/api/dashboards', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({ json: { id: 'd1', title: 'Delivery', kind: 'own', editable: true, widgets: widgets(moved) } }),
  );
  await page.route('**/api/query', (route) => {
    const items = route.request().postDataJSON().items as { widgetId: string }[];
    return route.fulfill({
      json: {
        results: items.map((i, n) =>
          i.widgetId === 'w5'
            ? {
                widgetId: i.widgetId,
                columns: [{ name: 'Person' }, { name: 'Project' }, { name: 'Hours' }],
                rows: [
                  ['Ada Example', 'Customer portal', 36.5],
                  ['Grace Sample', 'Reporting', 28],
                ],
                filterNotes: [],
              }
            : { widgetId: i.widgetId, columns: [{ name: 'Value' }], rows: [[120 + n * 17]], filterNotes: [] },
        ),
      },
    });
  });
}

test('[REQ-033] [REQ-076] all connectors enabled: every widget shows', async ({ page, browserName }) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'jira', 'hubspot']);
  await page.goto('/dashboards/d1');
  for (const name of ['Billable hours', 'Delivery health', 'Open deals', 'Utilization'])
    await expect(page.getByRole('heading', { name })).toBeVisible();
  await checkAxe(page);
  await saveScreens(page, 'aiad-335-all-connectors');
});

test('[REQ-033] [REQ-076] Jira and HubSpot not enabled: their widgets are not in the page', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco']);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('heading', { name: 'Billable hours' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Utilization' })).toBeVisible();
  await expect(page.locator('.react-grid-layout').getByText('Delivery health')).toHaveCount(0);
  await expect(page.locator('.react-grid-layout').getByText('Open deals')).toHaveCount(0);
  await expect(page.getByText('No data yet')).toHaveCount(0);
  await checkAxe(page);
  await saveScreens(page, 'aiad-335-no-jira-hubspot');
});

test('[REQ-026] a layout saved without Jira does not overlap when Jira is enabled again', async ({
  page,
  browserName,
}) => {
  test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
  await mockApi(page, ['moco', 'jira', 'hubspot'], true);
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('heading', { name: 'Delivery health' })).toBeVisible();
  await expect.poll(() => page.locator('.react-grid-item').count()).toBe(5);
  const boxes = await page.locator('.react-grid-item').evaluateAll((items) =>
    items.map((el) => {
      const r = el.getBoundingClientRect();
      return { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
    }),
  );
  for (const [i, a] of boxes.entries())
    for (const b of boxes.slice(i + 1))
      expect(a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1).toBe(false);
});
