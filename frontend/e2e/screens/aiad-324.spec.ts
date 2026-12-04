import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };
const sessions = [{ id: 's1', title: 'Hours by team', createdAt: new Date().toISOString() }];
const answer = [
  'The team booked **1,240 hours** last month. Highlights:',
  '- Alpha booked the most hours\n- Gamma stayed below plan',
  '| Team | Hours | Billable |\n| --- | --- | --- |\n| Alpha | 520 | 88% |\n| Beta | 410 | 81% |\n| Gamma | 310 | 74% |',
  'Query used:',
  '```sql\nselect team, sum(hours) from time_entries group by team\n```',
].join('\n\n');
const sources = {
  metrics: [
    { key: 'billable_hours', version: '3', draft: false },
    { key: 'utilization', version: '1', draft: true },
  ],
  freshness: [
    { source: 'moco', lastSuccessAt: new Date(Date.now() - 2 * 3600 * 1000).toISOString() },
    { dataset: 'Budget plan', uploadedAt: new Date(Date.now() - 3 * 24 * 3600 * 1000).toISOString() },
  ],
  queries: ['select team, sum(hours) from time_entries group by team'],
  toolCalls: ['get_metric', 'run_sql'],
};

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
  await page.route('**/api/chat/sessions', (route) => route.fulfill({ json: sessions }));
  await page.route('**/api/chat/sessions/s1', (route) =>
    route.fulfill({ json: { session: sessions[0], messages: [] } }),
  );
  await page.route('**/api/chat/sessions/s1/messages', (route) =>
    route.fulfill({
      contentType: 'text/event-stream',
      body: [
        { event: 'token', text: answer },
        { event: 'sources', sources },
        { event: 'done' },
      ]
        .map((e) => `data: ${JSON.stringify(e)}\n\n`)
        .join(''),
    }),
  );
}

async function ask(page: Page) {
  await mockApi(page);
  await page.goto('/chat');
  await page.getByRole('button', { name: 'Hours by team' }).click();
  await page.getByRole('textbox', { name: 'Your question' }).fill('Show hours by team');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('table')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Copy answer' })).toBeVisible();
}

// Axe crashes the Firefox page here (as in AIAD-318 to AIAD-320), so Firefox skips the scan.
async function shoot(page: Page, name: string, browserName: string) {
  if (browserName !== 'firefox') await checkAxe(page);
  await saveScreens(page, `aiad-324-${name}`);
}

test('[REQ-035] [REQ-036] [REQ-076] markdown answer with collapsed sources', async ({ page, browserName }) => {
  await ask(page);
  await expect(page.locator('ul > li', { hasText: 'Alpha booked the most hours' })).toBeVisible();
  await expect(page.getByRole('list', { name: 'Sources' }).getByRole('listitem')).toHaveCount(4);
  await shoot(page, 'collapsed', browserName);
});

test('[REQ-036] [REQ-076] the queries and tool calls open by keyboard', async ({ page, browserName }) => {
  await ask(page);
  const summary = page.getByText('Show queries and tool calls');
  await summary.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('run_sql')).toBeVisible();
  await expect(page.locator('details pre code')).toContainText('from time_entries');
  await shoot(page, 'expanded', browserName);
});
