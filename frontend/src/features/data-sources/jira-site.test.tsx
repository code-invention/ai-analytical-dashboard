import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';
import { warmUpApp } from '@/test-warmup';

// The site choice of step 2 for Jira after a sign-in (AIAD-508). The API is mocked; the sites are synthetic.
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

const ALPHA = { id: 'aaaaaaaa-0000-4000-8000-000000000001', url: 'https://synthetic.atlassian.net', selectionKept: true };
const BETA = { id: 'bbbbbbbb-0000-4000-8000-000000000002', url: 'https://other-synthetic.atlassian.net', selectionKept: false };
const URL_STEP2 = '/admin/data-sources?connect=jira&step=2';

type Sites = { status: number; body: unknown };

function setup(sites: Sites | (() => Sites), cloudId?: string, url = URL_STEP2, signedIn = true) {
  const calls: { key: string; body: unknown }[] = [];
  let stored = cloudId;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      const key = `${init?.method ?? 'GET'} ${path}`;
      if (path === '/api/me') {
        const t = { id: 't', name: 'T', roles: ['admin'] };
        return Response.json({ userId: 'u1', activeTenant: t, roles: ['admin'], tenants: [t] });
      }
      if (path === '/api/freshness') return Response.json([]);
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (key === 'GET /api/admin/connectors') {
        const jira = { source: 'jira', status: signedIn ? 'connected' : 'not_connected', accessKind: signedIn ? 'oauth' : null, oauthAvailable: true, enabled: false, filters: stored ? { cloudId: stored } : {}, paused: false, lastSuccessAt: null, lastRun: null, counts: {}, firstImport: { state: 'none', runAfter: null } };
        return Response.json([jira] as Connector[]);
      }
      if (key === 'GET /api/admin/connectors/jira/sites') {
        const { status, body } = typeof sites === 'function' ? sites() : sites;
        return Response.json(body, { status });
      }
      if (key === 'PUT /api/admin/connectors/jira') {
        const body = JSON.parse(String(init?.body)) as { cloudId: string };
        calls.push({ key, body });
        stored = body.cloudId;
        return Response.json({ reconcileQueued: false });
      }
      if (key === 'POST /api/admin/connectors/jira/test') {
        calls.push({ key, body: undefined });
        return Response.json({ ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects'] });
      }
      return new Response(null, { status: 404 });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: [url] }))} />
    </QueryClientProvider>,
  );
  return { calls };
}

// One warm-up pass gives the first render and the first axe run their own hook budget.
beforeAll(async () => {
  setup({ status: 200, body: [ALPHA, BETA] });
  await axe(await screen.findByRole('dialog', {}, { timeout: 50_000 }));
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

const heading = () => screen.getByRole('heading', { level: 2, name: 'Connect Jira: Test' });

it('[REQ-097] a stored site that the list holds shows its address and runs the access test', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] }, ALPHA.id);
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(within(dialog).getByText(`Jira site: ${ALPHA.url}`)).toBeInTheDocument();
  expect(within(dialog).queryByRole('radio')).not.toBeInTheDocument();
  expect(calls.map((c) => c.key)).toEqual(['POST /api/admin/connectors/jira/test']);
});

it('[REQ-097] [REQ-076] with no stored site the choice shows first: heading focus, no start value, a keyboard user reaches each option', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] });
  const dialog = await screen.findByRole('dialog');
  const radios = await within(dialog).findAllByRole('radio');
  expect(radios.map((r) => (r as HTMLInputElement).checked)).toEqual([false, false]);
  expect(within(dialog).getByRole('radio', { name: ALPHA.url })).toBeInTheDocument();
  expect(within(dialog).getByRole('group', { name: 'Jira site' })).toBeInTheDocument();
  await waitFor(() => expect(heading()).toHaveFocus());
  expect(calls).toEqual([]);
  // Tab reaches the group; the arrow keys reach the other option.
  await userEvent.tab();
  if (!radios[0].matches(':focus')) await userEvent.tab();
  expect(radios[0]).toHaveFocus();
  await userEvent.keyboard('{ArrowDown}');
  expect(radios[1]).toHaveFocus();
  expect(radios[1]).toBeChecked();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-097] [REQ-076] a save without a choice shows a message on the group and sends nothing', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Use this site' }));
  expect(within(dialog).getByText('Select a Jira site.')).toBeInTheDocument();
  expect(within(dialog).getByRole('group', { name: 'Jira site' })).toHaveAccessibleDescription(/Select a Jira site\./);
  expect(calls).toEqual([]);
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-097] a site with a kept selection saves the ID only, then the test runs and the page shows the address', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('radio', { name: ALPHA.url }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(calls).toEqual([
    { key: 'PUT /api/admin/connectors/jira', body: { cloudId: ALPHA.id } },
    { key: 'POST /api/admin/connectors/jira/test', body: undefined },
  ]);
  expect(within(dialog).getByText(`Jira site: ${ALPHA.url}`)).toBeInTheDocument();
});

it('[REQ-097] a site whose selection is not kept has a note, and the save confirms the removal of the old projects', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] });
  const dialog = await screen.findByRole('dialog');
  const beta = await within(dialog).findByRole('radio', { name: BETA.url });
  expect(within(dialog).getAllByText('AIAD starts the project selection again for this site.')).toHaveLength(1);
  expect(beta).toHaveAccessibleDescription('AIAD starts the project selection again for this site.');
  await userEvent.click(beta);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(calls[0]).toEqual({ key: 'PUT /api/admin/connectors/jira', body: { cloudId: BETA.id, projects: [], confirmRemoval: true } });
});

it('[REQ-097] a site with no selection flag removes nothing: no note, and the save sends the ID only', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, { id: BETA.id, url: BETA.url }] });
  const dialog = await screen.findByRole('dialog');
  const beta = await within(dialog).findByRole('radio', { name: BETA.url });
  expect(within(dialog).queryByText('AIAD starts the project selection again for this site.')).not.toBeInTheDocument();
  await userEvent.click(beta);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(calls[0]).toEqual({ key: 'PUT /api/admin/connectors/jira', body: { cloudId: BETA.id } });
});

it('[REQ-097] "Back" during the save of the site stays on step 1: no test and no connect call follow', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] });
  // The save waits until the test lets it go.
  const answer = globalThis.fetch;
  const keys: string[] = [];
  let release = () => {};
  const gate = new Promise<void>((open) => (release = open));
  let saved: Promise<Response> | undefined;
  vi.stubGlobal('fetch', (path: string, init?: RequestInit) => {
    keys.push(`${init?.method ?? 'GET'} ${path}`);
    if (init?.method !== 'PUT') return answer(path, init);
    saved = gate.then(() => answer(path, init));
    return saved;
  });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('radio', { name: ALPHA.url }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  await waitFor(() => expect(saved).toBeDefined());
  await userEvent.click(within(dialog).getByRole('button', { name: 'Back' }));
  expect(within(dialog).getByText(/Step 1 of 4/)).toBeInTheDocument();
  const before = keys.filter((k) => k === 'GET /api/admin/connectors').length;
  release();
  await saved;
  // The page reads the stored config again after the save: from then on, a wrong call would be out.
  await waitFor(() => expect(keys.filter((k) => k === 'GET /api/admin/connectors').length).toBeGreaterThan(before));
  await new Promise((r) => setTimeout(r, 50));
  expect(calls.map((c) => c.key)).toEqual(['PUT /api/admin/connectors/jira']);
  expect(keys.filter((k) => k.startsWith('POST'))).toEqual([]);
  expect(within(dialog).getByText(/Step 1 of 4/)).toBeInTheDocument();
});

it('[REQ-097] "Continue setup" for a sign-in with no stored site shows the site choice first, then the test', async () => {
  const { calls } = setup({ status: 200, body: [ALPHA, BETA] }, undefined, '/admin/data-sources');
  await userEvent.click(await screen.findByRole('button', { name: 'Continue setup of Jira' }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('radio', { name: ALPHA.url }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(calls.map((c) => c.key)).toEqual(['PUT /api/admin/connectors/jira', 'POST /api/admin/connectors/jira/test']);
});

it('[REQ-097] "Continue setup" with a stored site goes to step 3 and asks for no site', async () => {
  setup({ status: 200, body: [ALPHA, BETA] }, ALPHA.id, '/admin/data-sources');
  await userEvent.click(await screen.findByRole('button', { name: 'Continue setup of Jira' }));
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText(/Step 3 of 4/)).toBeInTheDocument();
  expect(within(dialog).queryByRole('group', { name: 'Jira site' })).not.toBeInTheDocument();
});

it('[REQ-097] an empty list says that the account has no Jira site', async () => {
  setup({ status: 200, body: [] });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('This Atlassian account has no Jira site. Go back and sign in with an account that has one.')).toBeInTheDocument();
  expect(within(dialog).queryByRole('radio')).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Back' }));
  expect(within(dialog).getByRole('link', { name: 'Connect with Jira' })).toBeInTheDocument();
});

it('[REQ-097] a failed list call shows a message and "Try again" loads the list again', async () => {
  let fail = true;
  setup(() => (fail ? { status: 502, body: { detail: 'The site list could not be read.' } } : { status: 200, body: [ALPHA, BETA] }));
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('AIAD could not read the sites from Jira. Try again.')).toBeInTheDocument();
  fail = false;
  await userEvent.click(within(dialog).getByRole('button', { name: 'Try again' }));
  expect(await within(dialog).findByRole('radio', { name: ALPHA.url })).toBeInTheDocument();
});

it('[REQ-097] a 409 shows the text of the server', async () => {
  setup({ status: 409, body: { detail: 'The Jira access ended. Connect Jira again.' } });
  const dialog = await screen.findByRole('dialog');
  expect(await within(dialog).findByText('The Jira access ended. Connect Jira again.')).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Try again' })).toBeInTheDocument();
});

it('[REQ-097] [REQ-089] a failed save shows a message and keeps the choice', async () => {
  setup({ status: 200, body: [ALPHA] });
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(await within(dialog).findByRole('radio', { name: ALPHA.url }));
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => (path === '/api/auth/csrf' ? Response.json({ token: 'x' }) : new Response(null, { status: 500 }))),
  );
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use this site' }));
  expect(await within(dialog).findByText('AIAD could not save the site. Try again.')).toBeInTheDocument();
  expect(within(dialog).getByRole('radio', { name: ALPHA.url })).toBeChecked();
});

it('[REQ-097] [REQ-089] step 1 for Jira adds the Atlassian note to the text of decision D2, and the key path is unchanged', async () => {
  setup({ status: 200, body: [] }, undefined, '/admin/data-sources', false);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Jira' }));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByText('Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company.')).toBeInTheDocument();
  expect(within(dialog).getByText('The Atlassian approval page says that Atlassian did not review the app. This is normal for an app of one company.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Use an API key instead' }));
  expect(within(dialog).getByLabelText('Jira site address')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Service user email')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('API token')).toBeInTheDocument();
});
