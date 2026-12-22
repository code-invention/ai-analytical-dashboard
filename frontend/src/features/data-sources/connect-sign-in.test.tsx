import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';
import { warmUpApp } from '@/test-warmup';

// The sign-in of each source that is not Notion (AIAD-494). The Notion tests are in connect-notion.test.tsx.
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

type Options = { oauth?: string[]; stored?: string[]; url?: string; failedCard?: string };

const ENDED = 'The Asana access ended. Connect Asana again.';

const card = (source: string, { oauth = [], stored = [], failedCard }: Options) =>
  ({
    source,
    status: failedCard === source ? 'sync_failed' : stored.includes(source) ? 'connected' : 'not_connected',
    accessKind: stored.includes(source) ? 'oauth' : null,
    oauthAvailable: oauth.includes(source),
    paused: false,
    lastSuccessAt: null,
    lastRun: failedCard === source ? { status: 'failed', message: ENDED } : null,
    counts: {},
    firstImport: { state: 'none', runAfter: null },
  }) as Connector;

function setup(options: Options) {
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
      if (path === '/api/admin/connectors') return Response.json(['moco', 'teamos', 'jira', 'asana', 'hubspot'].map((s) => card(s, options)));
      if (/^\/api\/admin\/connectors\/[a-z]+\/test$/.test(path)) {
        tests.push(path);
        return Response.json({ ok: true, failureClass: null, entity: null, message: 'ok', readable: path.includes('/hubspot/') ? ['owners', 'companies', 'deals'] : ['companies'] });
      }
      return new Response(null, { status: 404 });
    }),
  );
  const history = createMemoryHistory({ initialEntries: [options.url ?? '/admin/data-sources'] });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(history)} />
    </QueryClientProvider>,
  );
  return { history, tests };
}

const open = async (name: string) => {
  await userEvent.click(await screen.findByRole('button', { name: `Connect ${name}` }));
  return screen.findByRole('dialog');
};

// One warm-up pass gives the first render and the first axe run their own hook budget.
beforeAll(async () => {
  setup({ oauth: ['hubspot'] });
  await userEvent.click(await screen.findByRole('button', { name: 'Connect HubSpot' }, { timeout: 50_000 }));
  await axe(await screen.findByRole('dialog', {}, { timeout: 50_000 }));
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

const D2 = 'Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company.';

it.each([
  ['Jira', 'jira', 'Jira site address'],
  ['Asana', 'asana', 'Personal access token'],
  ['HubSpot', 'hubspot', 'Access token'],
])('[REQ-097] [REQ-099] [REQ-089] with the sign-in on, "Connect with %s" comes first and links to the start route of the source', async (name, source, keyLabel) => {
  setup({ oauth: [source] });
  const dialog = await open(name);
  const connect = within(dialog).getByRole('link', { name: `Connect with ${name}` });
  expect(connect).toHaveAttribute('href', `/api/admin/connectors/${source}/oauth/start`);
  expect(connect.getAttribute('href')).not.toMatch(/[?&](code|state|token)=/);
  // Decision D2: the help text names the account for the sign-in.
  expect(within(dialog).getByText(D2)).toBeInTheDocument();
  expect(within(dialog).queryByLabelText(keyLabel)).not.toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Next' })).not.toBeInTheDocument();
  const useKey = within(dialog).getByRole('button', { name: 'Use an API key instead' });
  expect(connect.compareDocumentPosition(useKey) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  await userEvent.click(useKey);
  const field = within(dialog).getByLabelText(keyLabel);
  await waitFor(() => expect(field).toHaveFocus());
  expect(within(dialog).getByRole('button', { name: 'Next' })).toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-089] [REQ-097] [REQ-099] with the sign-in off, step 1 for Jira, Asana and HubSpot shows the key fields only', async () => {
  setup({});
  for (const [name, keyLabel] of [
    ['Jira', 'Jira site address'],
    ['Asana', 'Personal access token'],
    ['HubSpot', 'Access token'],
  ]) {
    const dialog = await open(name);
    expect(within(dialog).getByLabelText(keyLabel)).toBeInTheDocument();
    expect(within(dialog).queryByText(`Connect with ${name}`)).not.toBeInTheDocument();
    expect(within(dialog).queryByRole('button', { name: 'Use an API key instead' })).not.toBeInTheDocument();
    expect(within(dialog).queryByText(/not set up/)).not.toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  }
});

it('[REQ-100] MOCO has no sign-in, also when the overview marks one', async () => {
  setup({ oauth: ['moco'] });
  const dialog = await open('MOCO');
  expect(within(dialog).getByLabelText('Account name')).toBeInTheDocument();
  expect(within(dialog).queryByText(/Connect with/)).not.toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Use an API key instead' })).not.toBeInTheDocument();
});

it.each([
  ['jira', 'stopped', 'Jira', 'You stopped the Jira connection.'],
  ['asana', 'stopped', 'Asana', 'You stopped the Asana connection.'],
  ['hubspot', 'failed', 'HubSpot', 'The HubSpot connection did not work.'],
])('[REQ-097] [REQ-099] [REQ-076] the return of %s with oauth=%s names the provider, says that AIAD saved nothing, clears the URL and focuses the message', async (source, value, name, title) => {
  const { history } = setup({ oauth: [source], url: `/admin/data-sources?connect=${source}&step=1&oauth=${value}` });
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText(title)).toBeInTheDocument();
  expect(within(dialog).getByText(`AIAD saved nothing. Connect with ${name} again, or use an API key.`)).toBeInTheDocument();
  expect(within(dialog).getByRole('link', { name: `Connect with ${name}` })).toBeInTheDocument();
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
  expect(history.location.href).not.toMatch(/oauth|step/);
  // The focus goes to the return message, not to the heading and not to the close button (REQ-076).
  expect(within(dialog).getByText(title).closest('[role="alert"]')).toHaveFocus();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-097] [REQ-090] the return with step=2 runs the access test of that source and sends no value', async () => {
  const { history, tests } = setup({ oauth: ['hubspot'], stored: ['hubspot'], url: '/admin/data-sources?connect=hubspot&step=2' });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(tests).toEqual(['/api/admin/connectors/hubspot/test']);
  expect(within(dialog).getByText('Step 2 of 4: Test')).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
});

it('[REQ-099] [REQ-090] the return of Asana with step=2 runs the access test of Asana and sends no value', async () => {
  const { tests } = setup({ oauth: ['asana'], stored: ['asana'], url: '/admin/data-sources?connect=asana&step=2' });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(tests).toEqual(['/api/admin/connectors/asana/test']);
});

it('[REQ-099] the Asana card shows the text of the server when the refresh of the access failed', async () => {
  setup({ oauth: ['asana'], stored: ['asana'], failedCard: 'asana' });
  expect(await screen.findByText(ENDED)).toBeInTheDocument();
});

it('[REQ-097] step 1 for HubSpot has the text of decision D2 only, with no role label', async () => {
  setup({ oauth: ['hubspot'] });
  const dialog = await open('HubSpot');
  const help = within(dialog).getByText(D2);
  expect(help.textContent).toBe(D2);
  expect(help.nextElementSibling).toBeNull();
  expect(within(dialog).queryByText(/super admin|permission to install/i)).not.toBeInTheDocument();
});

it('[REQ-097] [REQ-006] the return of HubSpot with step=2 shows that AIAD can read owners, companies and deals', async () => {
  setup({ oauth: ['hubspot'], stored: ['hubspot'], url: '/admin/data-sources?connect=hubspot&step=2' });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('AIAD can read: owners, companies, deals.')).toBeInTheDocument();
});

const OLD_GRANT = 'AIAD saved the new access. HubSpot can still list the old AIAD connection. If the old connection was for another account, remove it in the settings of HubSpot.';

it.each(['failed', 'none'])('[REQ-095] [REQ-097] [REQ-076] the return with revoke=%s tells the Admin to remove the old connection, and the flag leaves the URL', async (flag) => {
  const { history } = setup({ oauth: ['hubspot'], stored: ['hubspot'], url: `/admin/data-sources?connect=hubspot&step=2&revoke=${flag}` });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  const alert = within(dialog).getByText('The old connection can still be active.').closest('[role="alert"]') as HTMLElement;
  expect(within(alert).getByText(OLD_GRANT)).toBeInTheDocument();
  await waitFor(() => expect(history.location.search).toBe(''));
  expect((await axe(dialog)).violations).toEqual([]);
});

it.each([
  ['without the flag', { oauth: ['hubspot'], stored: ['hubspot'], url: '/admin/data-sources?connect=hubspot&step=2' }],
  ['with a crafted flag and no stored sign-in access', { oauth: ['hubspot'], url: '/admin/data-sources?connect=hubspot&step=2&revoke=failed' }],
  ['with another value of the flag', { oauth: ['hubspot'], stored: ['hubspot'], url: '/admin/data-sources?connect=hubspot&step=2&revoke=x' }],
])('[REQ-095] the return %s shows no warning about an old connection', async (_case, options) => {
  setup(options);
  const dialog = await screen.findByRole('dialog');
  await within(dialog).findByText(/Step [12] of 4/);
  expect(within(dialog).queryByText('The old connection can still be active.')).not.toBeInTheDocument();
});

it('[REQ-097] a crafted step=2 link without a stored sign-in access shows no success text', async () => {
  const { tests } = setup({ oauth: ['jira'], url: '/admin/data-sources?connect=jira&step=2' });
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  expect(within(dialog).queryByText(/access works/i)).not.toBeInTheDocument();
  expect(tests).toHaveLength(0);
});

it.each([
  ['a source whose sign-in is off', '/admin/data-sources?connect=jira&step=1&oauth=failed'],
  ['a source without a sign-in', '/admin/data-sources?connect=moco&step=1&oauth=stopped'],
])('[REQ-097] a crafted return link for %s opens nothing', async (_case, url) => {
  setup({ url });
  await screen.findByRole('button', { name: 'Connect Jira' });
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
