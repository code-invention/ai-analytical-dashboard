import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };
const clients = Array.from({ length: 30 }, (_, i) => ({
  id: `00000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
  name: `Client ${String(i + 1).padStart(2, '0')} GmbH`,
}));

async function mockApi(page: Page) {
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
  await page.route('**/api/freshness', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/clients**', (route) => {
    const q = new URL(route.request().url()).searchParams.get('q')?.toLowerCase();
    route.fulfill({ json: q ? clients.filter((c) => c.name.toLowerCase().includes(q)) : clients });
  });
}

// Axe crashes the Firefox page here (as in AIAD-318 to AIAD-320), so Firefox skips the scan.
async function shoot(page: Page, name: string, browserName: string) {
  if (browserName !== 'firefox') await checkAxe(page);
  await saveScreens(page, `aiad-321-${name}`);
}

test('[REQ-030] [REQ-076] clients list, page 1 of 30 clients', async ({ page, browserName }) => {
  await mockApi(page);
  await page.goto('/clients');
  await expect(page.getByText('30 clients')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Client 25 GmbH' })).toBeVisible();
  await expect(page.getByText('1–25 of 30')).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Clients' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await shoot(page, 'list', browserName);
});

test('[REQ-030] [REQ-076] a search with no match', async ({ page, browserName }) => {
  await mockApi(page);
  await page.goto('/clients');
  await page.getByRole('searchbox', { name: 'Search clients' }).fill('zzz');
  await expect(page.getByRole('heading', { name: 'No client matches your search' })).toBeVisible();
  await shoot(page, 'no-match', browserName);
});
