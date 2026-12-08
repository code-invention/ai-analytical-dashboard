import { test, expect } from '@playwright/test';

const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin'] };
const suggestion = (id: string, record: string) => ({
  id,
  entityType: 'client',
  aiadRecord: { id: 'c1', name: 'Contoso Demo' },
  sourceRecord: { source: 'hubspot', sourceId: id, name: record },
  confidence: 0.9,
  reason: 'The names match.',
});

test('[REQ-076] [REQ-017] a keyboard-only walk confirms and rejects suggestions and keeps the focus', async ({ page }) => {
  let list = [suggestion('a', 'Contoso Ltd'), suggestion('b', 'Contoso Europe')];
  await page.route('**/api/me', (r) =>
    r.fulfill({ json: { userId: 'u1', activeTenant: tenant, roles: ['admin'], tenants: [tenant] } }),
  );
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/link-suggestions', (r) => r.fulfill({ json: list }));
  await page.route('**/api/admin/link-suggestions/*/*', (r) => {
    list = list.filter((s) => !r.request().url().includes(`/${s.id}/`));
    return r.fulfill({ status: 204 });
  });
  await page.goto('/admin/mapping/clients');
  const confirmA = page.getByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' });
  await confirmA.focus();
  // Tab order inside a row: Confirm, then Reject.
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Reject link of Contoso Ltd to Contoso Demo' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Confirm link of Contoso Europe to Contoso Demo' })).toBeFocused();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await expect(page.getByRole('heading', { level: 2, name: 'Link suggestions' })).toBeFocused();
  await expect(page.getByText('No link suggestions')).toBeVisible();
});
