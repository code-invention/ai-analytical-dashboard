import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/data-sources');

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

const card = (source: string, oauthAvailable = false, stored = false) =>
  ({
    source,
    status: stored ? 'connected' : 'not_connected',
    accessKind: stored ? 'oauth' : null,
    oauthAvailable,
    paused: false,
    lastSuccessAt: null,
    lastRun: null,
    counts: {},
    firstImport: { state: 'none', runAfter: null },
  }) as Connector;

const okTest = { ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects'] };
const badTest = { ok: false, failureClass: 'permission_missing', entity: 'projects', message: 'The access cannot read projects. Share the pages with AIAD.', readable: [] };

function setup(oauthAvailable: boolean, url = '/admin/data-sources', stored = false, testReply: object = okTest) {
  const tests: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/me') {
        const t = { id: 't', name: 'T', roles: ['admin'] };
        return Response.json({ userId: 'u1', activeTenant: t, roles: ['admin'], tenants: [t] });
      }
      if (path === '/api/freshness') return Response.json([]);
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/admin/connectors')
        return Response.json([card('moco'), card('teamos', oauthAvailable, stored), card('jira'), card('hubspot')]);
      if (path === '/api/admin/connectors/teamos/test') {
        tests.push(path);
        return Response.json(testReply);
      }
      return new Response(null, { status: 404 });
    }),
  );
  const history = createMemoryHistory({ initialEntries: [url] });
  const router = makeRouter(history);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { history, tests };
}

// The first test renders the cards, opens the first dialog and runs axe on it. One warm-up pass gives that cost its
// own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  setup(true);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Notion' }, { timeout: 50_000 }));
  await axe(await screen.findByRole('dialog', {}, { timeout: 50_000 }));
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

it('[REQ-096] [REQ-089] with Notion sign-in on, "Connect with Notion" comes first and links to the API start', async () => {
  setup(true);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Notion' }));
  const dialog = await screen.findByRole('dialog');
  const connect = within(dialog).getByRole('link', { name: 'Connect with Notion' });
  expect(connect).toHaveAttribute('href', '/api/admin/connectors/teamos/oauth/start');
  expect(connect.getAttribute('href')).not.toMatch(/[?&](code|state|token)=/);
  expect(within(dialog).getByText(/select only the pages that AIAD needs/)).toBeInTheDocument();
  expect(within(dialog).queryByLabelText('Integration secret')).not.toBeInTheDocument();
  const useKey = within(dialog).getByRole('button', { name: 'Use an API key instead' });
  expect(connect.compareDocumentPosition(useKey) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  await userEvent.click(useKey);
  const field = within(dialog).getByLabelText('Integration secret');
  await waitFor(() => expect(field).toHaveFocus());
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-096] [REQ-076] with Notion sign-in off, the button is disabled with a visible reason and the key fields stay', async () => {
  setup(false);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Notion' }));
  const dialog = await screen.findByRole('dialog');
  const button = within(dialog).getByRole('button', { name: 'Connect with Notion' });
  expect(button).toBeDisabled();
  expect(within(dialog).getByText(/Notion sign-in is not set up for this environment/)).toBeVisible();
  expect(button).toHaveAccessibleDescription(/not set up/);
  expect(within(dialog).getByLabelText('Integration secret')).toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Use an API key instead' })).not.toBeInTheDocument();
});

it.each([
  ['stopped', 'You stopped the Notion connection.'],
  ['failed', 'The Notion connection did not work.'],
])('[REQ-096] [REQ-076] the return with oauth=%s says that AIAD saved nothing, clears the URL and focuses the message', async (value, title) => {
  const { history } = setup(true, `/admin/data-sources?connect=teamos&step=1&oauth=${value}`);
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText(title)).toBeInTheDocument();
  expect(within(dialog).getByText(/AIAD saved nothing/)).toBeInTheDocument();
  expect(within(dialog).getByRole('link', { name: 'Connect with Notion' })).toBeInTheDocument();
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
  expect(history.location.href).not.toMatch(/oauth|step/);
  // One rule for every source since AIAD-494: the focus goes to the return message (REQ-076).
  expect(within(dialog).getByText(title).closest('[role="alert"]')).toHaveFocus();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-096] [REQ-090] the return with step=2 runs the access test, shows the result and clears the URL', async () => {
  const { history, tests } = setup(true, '/admin/data-sources?connect=teamos&step=2', true);
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(within(dialog).getByText(/AIAD can read: projects/)).toBeInTheDocument();
  expect(tests).toHaveLength(1);
  expect(within(dialog).getByText('Step 2 of 4: Test')).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Next' })).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
});

it('[REQ-096] an unknown query value opens nothing', async () => {
  setup(true, '/admin/data-sources?connect=other&oauth=evil');
  await screen.findByRole('button', { name: 'Connect Notion' });
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('[REQ-096] [REQ-076] the footer shows no stray text and "Next" only after "Use an API key instead"', async () => {
  setup(true);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Notion' }));
  const dialog = await screen.findByRole('dialog');
  expect(dialog.textContent).not.toMatch(/keyShown|&&/);
  expect(within(dialog).queryByRole('button', { name: 'Next' })).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use an API key instead' }));
  const next = within(dialog).getByRole('button', { name: 'Next' });
  expect(next).toHaveAttribute('form', 'connect-form');
  expect(document.getElementById('connect-form')).not.toBeNull();
  await userEvent.click(next);
  expect(await within(dialog).findByText('Enter the integration secret.')).toBeInTheDocument();
});

it('[REQ-096] a crafted step=2 link without stored Notion access shows no success text', async () => {
  const { history } = setup(true, '/admin/data-sources?connect=teamos&step=2', false);
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).queryByText(/access stored|access works/i)).not.toBeInTheDocument();
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
});

it('[REQ-096] [REQ-090] a failed access test after the return shows the reason, with "Back" and "Test again"', async () => {
  const { tests } = setup(true, '/admin/data-sources?connect=teamos&step=2', true, badTest);
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText(/cannot read projects/)).toBeInTheDocument();
  expect(within(dialog).queryByText(/The access works/)).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  await waitFor(() => expect(tests).toHaveLength(2));
  expect(within(dialog).getByRole('button', { name: 'Back' })).toBeInTheDocument();
});
