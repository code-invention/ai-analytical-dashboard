import { test, expect } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const clients = [1, 2, 3, 4, 5, 6, 7, 8].map((n) => ({ id: `c${n}`, name: `Synthetic Client ${n}` }));

const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };

for (const [label, viewport] of [
  ['1280px', { width: 1280, height: 800 }],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200% zoom', { width: 640, height: 400 }],
] as const) {
  test(`[REQ-076] client select with the list open and two chips at ${label}`, async ({ page, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots and axe only');
    await page.setViewportSize(viewport);
    await page.route('**/api/me', (route) =>
      route.fulfill({
        json: {
          userId: 'u1',
          name: 'Ada Lovelace',
          email: 'ada@example.test',
          roles: ['management'],
          activeTenant: tenant,
          tenants: [tenant],
        },
      }),
    );
    await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'test-token' } }));
    await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
    await page.route('**/api/clients**', (route) => route.fulfill({ json: clients }));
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
              spec: { spec_version: 1, type: 'kpi', title: 'Hours', query: {}, layout: { w: 4, h: 4 } },
            },
          ],
        },
      }),
    );
    await page.route('**/api/query', (route) => route.fulfill({ json: { results: [] } }));
    await page.goto('/dashboards/d1');
    const box = page.getByRole('combobox', { name: 'Clients' });
    await box.click();
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('button', { name: /^Remove client/ })).toHaveCount(2);
    await page.keyboard.press('ArrowDown');
    await expect(box).toHaveAttribute('aria-activedescendant', /opt-c3$/);
    await expect(page.getByRole('option', { name: /Synthetic Client 3/ })).toBeInViewport();
    await checkAxe(page);
    await page.screenshot({ path: `test-results/screens/aiad-300-${label.replace(/\W+/g, '-')}.png` });
  });
}
