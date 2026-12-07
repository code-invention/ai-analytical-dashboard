import { test, expect, type Page } from '@playwright/test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkAxe } from './support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const none = { status: 'no_linked_record' };
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };

// Every route in src/routes. A new route must be added here (the guard below fails otherwise).
const ROUTES = [
  { path: '/', h1: 'Welcome to AIAD' },
  { path: '/metrics' },
  { path: '/chat' },
  { path: '/dashboards' },
  { path: '/dashboards/overview' },
  { path: '/dashboards/capacity' },
  { path: '/dashboards/d1' },
  { path: '/clients' },
  { path: '/clients/c1' },
  { path: '/no-access' },
];
// Route patterns in the files that the list above covers by an example URL.
const PATTERNS = [
  '/',
  '/metrics',
  '/chat',
  '/dashboards',
  '/dashboards/overview',
  '/dashboards/capacity',
  '/dashboards/$id',
  '/clients',
  '/clients/$id',
  '/no-access',
];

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
  await page.route('**/api/metrics', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/chat/sessions', (route) => route.fulfill({ json: [] }));
  await page.route('**/api/clients**', (route) =>
    route.fulfill({
      json: route.request().url().includes('/360')
        ? {
            clientId: 'c1',
            name: 'Fabrikam Demo GmbH',
            links: [],
            hours: none,
            deals: none,
            delivery: none,
            teamos: none,
          }
        : [{ id: 'c1', name: 'Fabrikam Demo GmbH' }],
    }),
  );
  await page.route('**/api/dashboards', (route) =>
    route.fulfill({
      json: [
        {
          id: 'd1',
          title: 'Team Hours',
          kind: 'shared',
          editable: false,
          prebuilt: false,
        },
        { id: 'd2', title: 'Capacity and Delivery', kind: 'shared', editable: false, prebuilt: true },
        { id: 'd3', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true },
      ],
    }),
  );
  await page.route('**/api/dashboards/d1', (route) =>
    route.fulfill({
      json: {
        id: 'd1',
        title: 'Team Hours',
        kind: 'shared',
        editable: false,
        widgets: [],
      },
    }),
  );
  for (const [id, title] of [
    ['d2', 'Capacity and Delivery'],
    ['d3', 'Management Overview'],
  ]) {
    await page.route(`**/api/dashboards/${id}`, (route) =>
      route.fulfill({ json: { id, title, kind: 'shared', editable: false, widgets: [] } }),
    );
  }
  await page.route('**/api/query', (route) => route.fulfill({ json: { results: [] } }));
}

function routePaths(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const file = join(dir, name);
    if (statSync(file).isDirectory()) return routePaths(file);
    if (!name.endsWith('.tsx') || name.includes('.test.')) return [];
    return [...readFileSync(file, 'utf8').matchAll(/^\s*path: '([^']+)'/gm)].map((m) => m[1]);
  });
}

test('[REQ-076] the route list covers every route in src/routes', () => {
  expect(routePaths(fileURLToPath(new URL('../src/routes', import.meta.url))).sort()).toEqual([...PATTERNS].sort());
});

for (const { path } of ROUTES) {
  test(`[REQ-076] [REQ-083] ${path} has no serious or critical axe violation and no untranslated key`, async ({
    page,
    browserName,
  }) => {
    await mockApi(page);
    await page.goto(path);
    await expect(page.getByRole('main')).toBeVisible();
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    // REQ-083: the interface is English only, so a dotted lower-case token (for example "chat.empty.title") is a missing translation.
    const text = await page.locator('body').innerText();
    expect(text.match(/(?<![@\w.])[a-z][a-z0-9]*(?:\.[a-z][a-z0-9]*){2,}(?![@\w])/g) ?? []).toEqual([]);
    // Axe crashes the Firefox page on several screens (AIAD-318 to AIAD-322), so Firefox skips the scan.
    if (browserName !== 'firefox') await checkAxe(page);
  });
}
