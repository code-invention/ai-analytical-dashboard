import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

// The shell needs a signed-in user; mock /api/me so these tests do not depend on a backend.
test.beforeEach(async ({ page }) => {
  const tenants = [
    { id: 't1', name: 'Tenant One', roles: ['management'] },
    { id: 't2', name: 'Tenant Two', roles: ['management'] },
  ];
  await page.route('**/api/me', (route) =>
    route.fulfill({ json: { userId: 'u1', activeTenant: tenants[0], roles: ['management'], tenants } }),
  );
});

test('[REQ-076] [REQ-083] shell has no serious or critical axe violation', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Welcome to AI Analytical Dashboard' })).toBeVisible();
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([]);
});

test('[REQ-076] every shell control gets a visible focus by keyboard', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('main')).toBeVisible();
  for (const control of [
    page.getByRole('link', { name: 'Skip to main content' }),
    page.getByRole('combobox', { name: 'Tenant' }),
    page.getByRole('link', { name: 'Home', exact: true }).first(),
  ]) {
    await page.keyboard.press('Tab');
    await expect(control).toBeFocused();
    const { outlineStyle, outlineWidth } = await control.evaluate((el) => {
      const style = getComputedStyle(el);
      return { outlineStyle: style.outlineStyle, outlineWidth: style.outlineWidth };
    });
    expect(outlineStyle).not.toBe('none');
    expect(outlineWidth).toBe('2px');
  }
});

test('[REQ-083] uses the 1280 px minimum width', async ({ page }) => {
  await page.goto('/');
  const minWidth = await page.evaluate(() => getComputedStyle(document.documentElement).minWidth);
  expect(minWidth).toBe('1280px');
});
