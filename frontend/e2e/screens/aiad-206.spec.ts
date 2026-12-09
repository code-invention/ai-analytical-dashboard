import { test, expect, type Page } from '@playwright/test';
import { checkAxe } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['admin', 'management'] };
const items = [
  ['1', 'question', null, 'ok', 'How many hours did the Example team book last week?'],
  ['2', 'tool_call', 'run_query', 'failed', null],
  ['3', 'admin_change', null, 'stopped', 'Connector settings changed'],
].map(([n, step, tool, status, content]) => ({
  id: `00000000-0000-4000-8000-00000000000${n}`,
  at: `2026-12-0${n}T09:15:00Z`,
  userId: `user-${n}`,
  step,
  tool,
  tokensIn: 1200,
  tokensOut: 340,
  costUsd: 0.0123,
  durationMs: 850,
  status,
  content,
}));
const usage = {
  granularity: 'day',
  buckets: [
    { date: '2026-12-03', tokens: 41000, costUsd: 1.25 },
    { date: '2026-12-02', tokens: 38500, costUsd: 1.1 },
    { date: '2026-12-01', tokens: 22000, costUsd: 0.7 },
  ],
  monthToDate: { tokens: 85000, costUsd: 3.05, monthlyTokenCap: 100000, monthlyCostCapUsd: 5, shareOfTokenCap: 0.85, shareOfCostCap: 0.61 },
};
const caps = { monthlyTokenCap: 100000, monthlyCostCapUsd: 5, monthToDateTokens: 85000, monthToDateCostUsd: 3.05, warning: true };

async function mockApi(page: Page) {
  await page.route('**/api/me', (r) =>
    r.fulfill({ json: { userId: 'u1', name: 'Ada Lovelace', email: 'ada@example.test', roles: tenant.roles, activeTenant: tenant, tenants: [tenant] } }),
  );
  await page.route('**/api/freshness', (r) => r.fulfill({ json: [] }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { token: 'x' } }));
  await page.route('**/api/admin/audit**', (r) => r.fulfill({ json: { items, nextCursor: null } }));
  await page.route('**/api/admin/ai-usage**', (r) => r.fulfill({ json: usage }));
  await page.route('**/api/admin/ai-caps', (r) => r.fulfill({ json: caps }));
}

const OUT = '../docs/design/screens/aiad-206';

for (const [label, viewport, scale] of [
  ['1280', { width: 1280, height: 800 }, 1],
  // A 1280 px window at 200% zoom has a 640 x 400 CSS pixel viewport (ADR-015).
  ['200pct', { width: 640, height: 400 }, 2],
] as const) {
  test(`[REQ-056] [REQ-059] [REQ-060] [REQ-076] audit, usage and caps screens at ${label}`, async ({ browser, browserName }) => {
    test.skip(browserName !== 'chromium', 'Chromium screenshots only');
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await mockApi(page);

    await page.goto('/admin/audit');
    await page.getByRole('button', { name: /^Open question entry/ }).click();
    await expect(page.getByText('How many hours did the Example team book last week?')).toBeVisible();
    await page.screenshot({ path: `${OUT}/audit-${label}.png`, fullPage: true });

    await page.goto('/admin/ai-usage');
    await expect(page.getByText('AI use is at 80% of a monthly cap or more.')).toBeVisible();
    await page.screenshot({ path: `${OUT}/usage-${label}.png`, fullPage: true });

    await page.goto('/admin/ai-caps');
    await expect(page.getByLabel('Monthly token cap')).toHaveValue('100000');
    await page.screenshot({ path: `${OUT}/caps-${label}.png`, fullPage: true });
    await context.close();
  });
}

test('[REQ-056] [REQ-059] [REQ-060] [REQ-076] the three screens have no serious axe violation', async ({ page, browserName }) => {
  test.skip(browserName === 'firefox', 'axe runs on Chromium');
  await mockApi(page);
  for (const [path, text] of [
    ['/admin/audit', 'Audit log entries'],
    ['/admin/ai-usage', 'AI usage per day'],
    ['/admin/ai-caps', 'Monthly token cap'],
  ]) {
    await page.goto(path);
    await expect(page.getByText(text, { exact: true }).first()).toBeAttached();
    await checkAxe(page);
  }
});
