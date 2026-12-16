import { test, expect, type Page } from '@playwright/test';

// The API is mocked; the preview server only serves the SPA.
const tenants = [
  { id: 't1', name: 'Tenant One', roles: ['management'] },
  { id: 't2', name: 'Tenant Two', roles: ['management'] },
];
const meFor = (id: string) => ({
  userId: 'u1',
  activeTenant: tenants.find((t) => t.id === id),
  roles: ['management'],
  tenants,
});

async function mockSignedIn(page: Page) {
  await page.route('**/api/me', (route) => route.fulfill({ json: meFor('t1') }));
}

test('[REQ-050] a 401 sends the browser to the login URL with the current path', async ({ page }) => {
  await page.route('**/api/me', (route) => route.fulfill({ status: 401, json: { title: 'Unauthorized' } }));
  const login = page.waitForRequest((r) => new URL(r.url()).pathname === '/api/auth/login');
  await page.route('**/api/auth/login*', (route) => route.fulfill({ status: 200, body: 'login' }));
  await page.goto('/?view=week');
  const url = new URL((await login).url());
  expect(url.searchParams.get('returnTo')).toBe('/?view=week');
});

test('[REQ-052] a user in no group sees the no-access page', async ({ page }) => {
  await page.route('**/api/me', (route) => route.fulfill({ json: { access: 'none' } }));
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'No access' })).toBeVisible();
  await expect(page).toHaveURL(/\/no-access$/);
});

test('[REQ-051] a two-tenant user switches the tenant and data reloads', async ({ page }) => {
  await mockSignedIn(page);
  // The Home page lists the dashboards of the active tenant, so this call shows that the data reloads.
  let dashboardCalls = 0;
  await page.route('**/api/dashboards', (route) => {
    dashboardCalls += 1;
    return route.fulfill({ json: [] });
  });
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'tok-1' } }));
  let csrf: string | undefined;
  await page.route('**/api/me/active-tenant', (route) => {
    csrf = route.request().headers()['x-csrf-token'];
    return route.fulfill({ json: { ...meFor('t2'), csrfToken: 'tok-2' } });
  });
  await page.goto('/');
  const select = page.getByRole('combobox', { name: 'Tenant' });
  await expect(select).toHaveValue('t1');
  const before = dashboardCalls;
  await select.selectOption({ label: 'Tenant Two' });
  await expect(select).toHaveValue('t2');
  expect(csrf).toBe('tok-1');
  await expect.poll(() => dashboardCalls).toBeGreaterThan(before);
});

test('[REQ-050] sign-out posts with the CSRF token', async ({ page }) => {
  await mockSignedIn(page);
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'tok-1' } }));
  let csrf: string | undefined;
  await page.route('**/api/auth/logout', (route) => {
    csrf = route.request().headers()['x-csrf-token'];
    return route.fulfill({ status: 204 });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Account menu' }).click();
  await page.getByRole('menuitem', { name: 'Sign out' }).click();
  await expect.poll(() => csrf).toBe('tok-1');
});
