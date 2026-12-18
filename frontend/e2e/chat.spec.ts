import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const tenant = { id: 't1', name: 'Tenant One', roles: ['management'] };

// No backend: /api/me, the session routes and the SSE message route are mocked.
test.beforeEach(async ({ page }) => {
  await page.route('**/api/me', (route) =>
    route.fulfill({
      json: {
        userId: 'u1',
        activeTenant: tenant,
        roles: ['management'],
        tenants: [tenant],
      },
    }),
  );
  await page.route('**/api/auth/csrf', (route) => route.fulfill({ json: { token: 'csrf' } }));
  await page.route('**/api/query', (route) =>
    route.fulfill({
      json: { results: [{ widgetId: 'chat', columns: [{ name: 'team', type: 'text' }, { name: 'hours', type: 'number' }], rows: [['Alpha', 120]] }] },
    }),
  );
  await page.route('**/api/chat/sessions', (route) =>
    route.fulfill({
      json: [
        {
          id: 's1',
          title: 'Team hours',
          createdAt: '2026-11-01T10:00:00+00:00',
        },
      ],
    }),
  );
  await page.route('**/api/chat/sessions/s1', (route) =>
    route.fulfill({ json: { session: { id: 's1' }, messages: [] } }),
  );
});

const sse = (...events: object[]) => events.map((e) => `event: e\ndata: ${JSON.stringify(e)}\n\n`).join('');

async function ask(page: import('@playwright/test').Page, body: string) {
  await page.route('**/api/chat/sessions/s1/messages', (route) =>
    route.fulfill({ contentType: 'text/event-stream', body }),
  );
  await page.goto('/chat');
  await page.getByRole('button', { name: 'Team hours' }).click();
  await page.getByRole('textbox', { name: 'Your question' }).fill('How many hours?');
  await page.keyboard.press('Enter');
}

test('[REQ-035] streams the answer text and a widget into the conversation', async ({ page, browserName }) => {
  await ask(
    page,
    sse(
      { event: 'status', text: 'run_curated_sql' },
      { event: 'token', text: 'The team logged ' },
      { event: 'token', text: '120 hours.' },
      {
        event: 'widget',
        // The chart of the tool show_chart: its ID, its conversation and its spec; no SQL for a metric.
        widget: {
          id: 'c0',
          sessionId: 's1',
          spec: { spec_version: 1, type: 'table', title: 'Hours by team', query: { metric: 'billable_hours' } },
          sql: null,
        },
      },
      { event: 'done' },
    ),
  );
  const log = page.getByRole('log', { name: 'Conversation' });
  await expect(log).toContainText('The team logged 120 hours.');
  await expect(log.getByRole('table')).toContainText('Alpha');
  const axe = new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']);
  // Firefox only: the content process crashes in the axe scan once a widget has rendered (PR #178).
  // Excluding only the widget section does not avoid the crash, so the chat panel is excluded; the header
  // is still scanned. Chromium scans everything. Remove this exclude when AIAD-295 finds the root cause.
  if (browserName === 'firefox') axe.exclude('main section');
  const { violations } = await axe.analyze();
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([]);
});

test('[REQ-072] shows the stop message when the stream ends with an error event', async ({ page }) => {
  await ask(page, sse({ event: 'error', text: 'The answer took too long and was stopped.' }, { event: 'done' }));
  await expect(page.getByRole('alert')).toContainText('The answer took too long and was stopped.');
});

test('[REQ-042] a chat opened from a dashboard sends the dashboard ID with the message', async ({ page }) => {
  const id = '11111111-1111-4111-8111-111111111111';
  let body: unknown;
  await page.route('**/api/chat/sessions/s1/messages', (route) => {
    body = route.request().postDataJSON();
    return route.fulfill({ contentType: 'text/event-stream', body: sse({ event: 'done' }) });
  });
  await page.goto(`/chat?dashboardId=${id}`);
  await page.getByRole('button', { name: 'Team hours' }).click();
  await page.getByRole('textbox', { name: 'Your question' }).fill('Add a KPI');
  await page.keyboard.press('Enter');
  await expect.poll(() => body).toEqual({ text: 'Add a KPI', dashboardId: id });
});
