import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin', 'management'] };
// The clock of the page is fixed: the chart shows the 30 days before this time.
const NOW = new Date('2026-12-16T10:00:00Z');
const items = [
  ['1', 'question', null, 'ok', 'How many hours did the Example team book last week?', 0],
  ['2', 'model_call', 'gpt-example-1', 'ok', null, 1540],
  ['3', 'tool_call', 'run_query', 'failed', null, 0],
  ['4', 'admin_change', 'connector.paused', 'ok', 'source=moco', 0],
].map(([n, step, tool, status, content, tokens]) => ({
  id: `00000000-0000-4000-8000-00000000000${n}`,
  at: `2026-12-1${n}T09:15:00Z`,
  userId: `user-${n}`,
  userName: n === '4' ? 'Grace Example' : 'Ada Example',
  step,
  tool,
  tokensIn: tokens,
  tokensOut: 0,
  costUsd: tokens ? 0.0123 : 0,
  durationMs: 850,
  status,
  content,
}));
const filters = {
  users: [
    { id: 'user-1', name: 'Ada Example' },
    { id: 'user-4', name: 'Grace Example' },
  ],
  tools: [
    { step: 'admin_change', name: 'connector.paused' },
    { step: 'model_call', name: 'gpt-example-1' },
    { step: 'tool_call', name: 'run_query' },
  ],
};
const usage = {
  granularity: 'day',
  buckets: [
    { date: '2026-12-03', tokens: 8200, costUsd: 0.31 },
    { date: '2026-12-04', tokens: 41000, costUsd: 1.25 },
    { date: '2026-12-08', tokens: 22000, costUsd: 0.7 },
    { date: '2026-12-15', tokens: 13800, costUsd: 0.79 },
  ],
  monthToDate: { tokens: 85000, costUsd: 3.05, monthlyTokenCap: 100000, monthlyCostCapUsd: 5, shareOfTokenCap: 0.85, shareOfCostCap: 0.61 },
};

async function mockApi(page: Page) {
  await page.clock.setFixedTime(NOW);
  await page.route('**/api/me', (r) =>
    r.fulfill({ json: { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: tenant.roles, activeTenant: tenant, tenants: [tenant] } }),
  );
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/audit?**', (r) => r.fulfill({ json: { items, nextCursor: null } }));
  await page.route('**/api/admin/audit/filters', (r) => r.fulfill({ json: filters }));
  await page.route('**/api/admin/ai-usage**', (r) => r.fulfill({ json: usage }));
}

const OUT = '../docs/design/screens/aiad-206';

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-056] [REQ-059] [REQ-060] [REQ-076] the AI usage and audit page at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page);

    await page.goto('/admin/ai');
    await expect(page.getByText('AI use is at 80% of a monthly cap or more.')).toBeVisible();
    await expect(page.getByRole('table', { name: 'Audit log entries' })).toBeVisible();
    await expect(page.getByRole('img', { name: /^Tokens per day\. Total: 85,000\. Highest: 41,000 on 4 Dec 2026\.$/ })).toBeVisible();
    await page.screenshot({ path: `${OUT}/ai-${label}.png`, fullPage: true });

    await page.getByRole('button', { name: /^Open Question entry/ }).click();
    await expect(page.getByRole('dialog', { name: 'Question' })).toContainText('How many hours did the Example team book last week?');
    await page.screenshot({ path: `${OUT}/ai-entry-${label}.png` });
    await page.getByRole('dialog').getByRole('button', { name: 'Close' }).last().click();

    await page.getByRole('button', { name: 'Edit caps' }).click();
    await expect(page.getByLabel('Monthly token cap')).toHaveValue('100000');
    await page.screenshot({ path: `${OUT}/ai-caps-${label}.png` });
    await context.close();
  });
}

test('[REQ-056] [REQ-059] [REQ-060] [REQ-076] the page and its two dialogs have no serious axe violation', async ({ page, browserName }) => {
  test.skip(browserName === 'firefox', 'axe runs on Chromium');
  await mockApi(page);
  await page.goto('/admin/ai');
  await expect(page.getByRole('table', { name: 'Audit log entries' })).toBeVisible();
  await page.getByRole('button', { name: 'Show the numbers' }).click();
  await expect(page.getByRole('table', { name: 'AI usage per day' })).toBeVisible();
  await checkAxe(page);

  await page.getByRole('button', { name: /^Open Admin change entry/ }).click();
  await expect(page.getByRole('dialog', { name: 'Admin change' })).toContainText('Sync paused');
  await checkAxe(page);
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: 'Edit caps' }).click();
  await expect(page.getByRole('dialog', { name: 'Monthly caps' })).toBeVisible();
  await checkAxe(page);
});

test('[REQ-056] the filters of the audit log apply at once and use names, not IDs', async ({ page }) => {
  await mockApi(page);
  const calls: URL[] = [];
  await page.route('**/api/admin/audit?**', (r) => {
    calls.push(new URL(r.request().url()));
    return r.fulfill({ json: { items, nextCursor: null } });
  });
  await page.goto('/admin/ai');
  await expect(page.getByRole('table', { name: 'Audit log entries' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Audit log entries' })).not.toContainText('user-1');

  await page.getByLabel('User', { exact: true }).selectOption({ label: 'Grace Example' });
  await page.getByLabel('Activity').selectOption({ label: 'Sync paused' });
  await expect.poll(() => calls.at(-1)?.searchParams.get('tool')).toBe('connector.paused');
  const last = calls.at(-1)!.searchParams;
  expect(last.get('userId')).toBe('user-4');
  expect(last.get('step')).toBe('admin_change');

  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect.poll(() => calls.at(-1)?.searchParams.has('userId')).toBe(false);
});
