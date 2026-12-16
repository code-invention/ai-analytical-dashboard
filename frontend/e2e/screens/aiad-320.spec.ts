import { test, expect, type Page } from '@playwright/test';
import { checkAxe, saveScreens } from '../support/screens';

// Synthetic data only (ADR-008): the API is mocked.
const tenant = { id: 't1', name: 'Northwind Demo', roles: ['management'] };
const daysAgo = (n: number) => new Date(Date.now() - n * 24 * 60 * 60 * 1000).toISOString();
const sse = (...events: object[]) => events.map((e) => `event: e\ndata: ${JSON.stringify(e)}\n\n`).join('');

const sessions = [
  { id: 's1', title: 'Hours by team', createdAt: daysAgo(0) },
  { id: 's2', title: 'Absences next week', createdAt: daysAgo(3) },
  { id: 's3', title: 'Billable ratio review', createdAt: daysAgo(30) },
];

async function mockApi(page: Page, history: { role: string; text: string }[] = []) {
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
    route.fulfill({ json: { session: sessions[0], messages: history } }),
  );
}

async function open(page: Page) {
  await page.goto('/chat');
  await page.getByRole('button', { name: 'Hours by team', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Your question' })).toBeVisible();
}

// Axe crashes the Firefox page here ("Page crashed", as in AIAD-318 and AIAD-319), so Firefox skips the scan.
async function shoot(page: Page, name: string, browserName: string) {
  if (browserName !== 'firefox') await checkAxe(page);
  await saveScreens(page, `aiad-320-${name}`);
}

test('[REQ-040] [REQ-076] the page opens on a new conversation; the first question starts the session', async ({
  page,
  browserName,
}) => {
  await mockApi(page);
  const posts: string[] = [];
  page.on('request', (request) => {
    if (request.method() === 'POST') posts.push(new URL(request.url()).pathname);
  });
  await page.route('**/api/chat/sessions', (route) =>
    route.request().method() === 'POST'
      ? route.fulfill({ status: 201, json: { id: 's9', title: '', createdAt: daysAgo(0) } })
      : route.fulfill({ json: sessions }),
  );
  await page.route('**/api/chat/sessions/s9/messages', (route) =>
    route.fulfill({
      contentType: 'text/event-stream',
      body: sse({ event: 'token', text: 'The teams logged 1,240 hours.' }, { event: 'done' }),
    }),
  );
  await page.goto('/chat');
  await expect(page.getByRole('heading', { name: 'Ask about your data' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Chat sessions' }).getByRole('listitem')).toHaveCount(3);
  expect(posts).toEqual([]);
  await shoot(page, 'welcome', browserName);

  await page.getByRole('textbox', { name: 'Your question' }).fill('How many hours did the teams log?');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('log', { name: 'Conversation' })).toContainText('The teams logged 1,240 hours.');
  await expect(page.getByRole('heading', { level: 2, name: 'How many hours did the teams log?' })).toBeVisible();
  expect(posts).toEqual(['/api/chat/sessions', '/api/chat/sessions/s9/messages']);
});

test('[REQ-035] [REQ-076] empty conversation with suggestions, grouped sidebar', async ({ page, browserName }) => {
  await mockApi(page);
  await open(page);
  const nav = page.getByRole('navigation', { name: 'Chat sessions' });
  for (const group of ['Today', 'Last 7 days', 'Older'])
    await expect(nav.getByRole('heading', { name: group })).toBeVisible();
  await expect(nav.getByRole('button', { name: 'Hours by team', exact: true })).toHaveAttribute('aria-current', 'true');
  await page.getByRole('button', { name: 'Who is absent next week?' }).click();
  await expect(page.getByRole('textbox', { name: 'Your question' })).toBeFocused();
  await page.getByRole('textbox', { name: 'Your question' }).fill('');
  await shoot(page, 'empty', browserName);
});

test('[REQ-035] [REQ-076] a conversation with two turns', async ({ page, browserName }) => {
  await mockApi(page, [
    { role: 'user', text: 'How many hours did the team book last month?' },
    { role: 'assistant', text: 'The team booked 1,240 hours last month, 82 percent of them billable.' },
    { role: 'user', text: 'Who is absent next week?' },
    { role: 'assistant', text: 'Two people are absent next week: Grace H. (Mon to Wed) and Alan T. (Fri).' },
  ]);
  await open(page);
  await expect(page.getByText('AI-generated')).toHaveCount(2);
  await shoot(page, 'two-turns', browserName);
});

test('[REQ-035] [REQ-076] a streaming answer shows the live step list', async ({ page, browserName }) => {
  await mockApi(page);
  // An open stream: Playwright cannot hold a fulfilled body open, so the page fetch is replaced for this route.
  await page.addInitScript(() => {
    const original = window.fetch.bind(window);
    window.fetch = (input, init) => {
      if (!String(input).endsWith('/messages')) return original(input, init);
      const encoder = new TextEncoder();
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          for (const text of ['Searched time entries', 'Reading absences'])
            controller.enqueue(encoder.encode(`data: ${JSON.stringify({ event: 'status', text })}\n\n`));
          controller.enqueue(
            encoder.encode(`data: ${JSON.stringify({ event: 'token', text: 'The team booked ' })}\n\n`),
          );
        },
      });
      return Promise.resolve(new Response(body, { headers: { 'Content-Type': 'text/event-stream' } }));
    };
  });
  await open(page);
  await page.getByRole('textbox', { name: 'Your question' }).fill('How many hours did the team book last month?');
  await page.keyboard.press('Enter');
  const steps = page.getByRole('list', { name: 'Progress' });
  await expect(steps).toContainText('Reading absences');
  await expect(page.getByRole('button', { name: 'Send message' })).toBeDisabled();
  await shoot(page, 'streaming', browserName);
});

test('[REQ-035] [REQ-076] an error answer', async ({ page, browserName }) => {
  await mockApi(page);
  await page.route('**/api/chat/sessions/s1/messages', (route) =>
    route.fulfill({
      contentType: 'text/event-stream',
      body: sse(
        { event: 'error', text: 'The answer took too long and was stopped. Send your question again.' },
        { event: 'done' },
      ),
    }),
  );
  await open(page);
  await page.getByRole('textbox', { name: 'Your question' }).fill('Show hours by team');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alert')).toContainText('The answer could not be completed');
  await shoot(page, 'error', browserName);
});
