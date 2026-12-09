import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenants = [{ id: 't1', name: 'Northwind Demo', roles: ['management'] }];
const CLIENT = '11111111-1111-4111-8111-111111111111';

test.skip(({ browserName }) => browserName === 'firefox', 'axe crashes the Firefox page');

async function open(page: Page) {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: { userId: 'u1', name: 'Ada Lovelace', activeTenant: tenants[0], roles: ['management'], tenants },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
  await page.route('**/api/clients**', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Delivery overview',
        kind: 'own',
        editable: true,
        widgets: [
          {
            id: 'w1',
            x: 0,
            y: 0,
            createdBy: 'u1',
            spec: {
              spec_version: 1,
              type: 'kpi',
              title: 'Hours billed',
              query: { metric: 'hours' },
              layout: { w: 4, h: 3 },
            },
          },
        ],
      },
    }),
  );
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: {
        results: [{ widgetId: 'w1', columns: [{ name: 'hours', type: 'number' }], rows: [[128]], filterNotes: [] }],
      },
    }),
  );
  await page.route('**/api/query/drilldown', (route) =>
    route.fulfill({
      json: {
        columns: [
          { name: 'entry_date', type: 'date' },
          { name: 'hours', type: 'number' },
          { name: 'client_id', type: 'uuid' },
        ],
        rows: [['2026-01-05', 7.5, CLIENT]],
        truncated: false,
        rowLimit: 500,
        filterNotes: [],
      },
    }),
  );
  await page.goto('/dashboards/d1');
  await expect(page.getByRole('heading', { level: 1, name: 'Delivery overview' })).toBeVisible();
}

test('[REQ-028] [REQ-076] a KPI opens the records panel with a Client 360 link and no axe violation', async ({
  page,
}) => {
  await open(page);
  await page.getByRole('button', { name: /Show records for hours/ }).click();
  const panel = page.getByRole('dialog', { name: 'Records: Hours billed' });
  await expect(panel.getByText('7.5')).toBeVisible();
  await expect(panel.getByRole('link', { name: /Open Client 360/ })).toHaveAttribute('href', `/clients/${CLIENT}`);
  await expect(panel.getByRole('heading', { name: 'Records: Hours billed' })).toBeFocused();
  await checkAxe(page);
});

test('[REQ-028] [REQ-076] a dialog opened over the panel is not covered by it', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: /Show records for hours/ }).click();
  const panel = page.getByRole('dialog', { name: 'Records: Hours billed' });
  await expect(panel).toBeVisible();
  // The panel covers the Share button at this width, so open the dialog with the keyboard.
  await page.getByRole('button', { name: 'Share', exact: true }).focus();
  await page.keyboard.press('Enter');
  const share = page.getByRole('dialog', { name: 'Share this dashboard' });
  await expect(share).toBeVisible();
  // A real click on a control in the right half of the dialog: it works only when the dialog is on top of the panel.
  const box = (await share.boundingBox())!;
  const panelBox = (await panel.boundingBox())!;
  expect(box.x + box.width).toBeGreaterThan(panelBox.x);
  await share.getByRole('button').last().click({ trial: true });
  const topAtDialogRight = await page.evaluate(
    ([x, y]) => document.elementFromPoint(x, y)?.closest('[role="dialog"]')?.getAttribute('aria-labelledby') ?? null,
    [box.x + box.width - 8, box.y + box.height / 2],
  );
  const shareId = await share.getAttribute('aria-labelledby');
  expect(topAtDialogRight).toBe(shareId);
  // The overlay covers the panel: a point on the panel outside the dialog hits the overlay, not the panel.
  const overPanel = await page.evaluate(
    ([x, y]) => document.elementFromPoint(x, y)?.closest('[role="dialog"]')?.getAttribute('aria-labelledby') ?? null,
    [panelBox.x + panelBox.width - 8, panelBox.y + panelBox.height - 8],
  );
  const panelId = await panel.getAttribute('aria-labelledby');
  expect(overPanel).not.toBe(panelId);
});
