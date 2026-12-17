import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';

// The Asana card, the token path of step 1, Manage and the mapping name (AIAD-500). The API is mocked; the names are synthetic.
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

const card = (source: string, extra: Partial<Connector> = {}) =>
  ({
    source,
    enabled: false,
    status: 'not_connected',
    paused: false,
    lastSuccessAt: null,
    lastRun: null,
    counts: {},
    filters: {},
    oauthAvailable: false,
    firstImport: { state: 'none', runAfter: null },
    ...extra,
  }) as Connector;

function setup(cards: () => Connector[]) {
  const calls: { key: string; body: unknown }[] = [];
  const reply = (key: string): Response | undefined => {
    if (key === 'POST /api/admin/connectors/asana/connect')
      return Response.json({ ok: true, failureClass: null, entity: null, message: 'ok', readable: ['projects', 'tasks'] });
    if (key === 'GET /api/admin/connectors/asana/workspaces') return Response.json([{ id: '9001', name: 'Northwind Demo' }]);
    if (key === 'GET /api/admin/connectors/asana/projects?workspace=9001') return Response.json([{ id: '1001', name: 'Website relaunch' }]);
    if (key === 'PUT /api/admin/connectors/asana') return Response.json({ reconcileQueued: false });
    if (key === 'GET /api/admin/connectors/first-import-window') return Response.json({ insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' });
    if (key === 'POST /api/admin/connectors/asana/sync') return Response.json({ queued: true });
    return undefined;
  };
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
      if (key === 'GET /api/admin/connectors') return Response.json(cards());
      if (path.startsWith('/api/admin/sync-runs')) return Response.json([]);
      const response = reply(key);
      if (!response) return new Response(null, { status: 404 });
      calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return response;
    }),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/data-sources'] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { calls, ...view };
}
const headings = () => screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent);

it('[REQ-098] [REQ-088] the Asana card sits between Jira and HubSpot with its mark, its kind and what it imports', async () => {
  setup(() => ['moco', 'teamos', 'jira', 'asana', 'hubspot'].map((s) => card(s)));
  const heading = await screen.findByRole('heading', { level: 2, name: 'Asana' }, { timeout: 10_000 });
  expect(headings()).toEqual(['MOCO', 'TeamOS', 'Jira', 'Asana', 'HubSpot']);
  const asana = within(heading.closest('div.rounded-lg') as HTMLElement);
  expect(asana.getByText('Work management')).toBeInTheDocument();
  expect(asana.getByText('Imports projects and tasks.')).toBeInTheDocument();
  expect(asana.getByText('Not connected')).toBeInTheDocument();
  expect(heading.closest('div.rounded-lg')!.querySelector('img')).toHaveAttribute('src', expect.stringContaining('M18.78'));
  expect(asana.getByRole('button', { name: 'Connect Asana' })).toBeInTheDocument();
  // "Connect with Asana" is not part of this task: the card has no sign-in link.
  await userEvent.click(asana.getByRole('button', { name: 'Connect Asana' }));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).queryByRole('link', { name: 'Connect with Asana' })).not.toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Connect with Asana' })).not.toBeInTheDocument();
});

it('[REQ-089] [REQ-076] step 1 for Asana shows one token field with its help; paste works and "Show" shows the value', async () => {
  const { calls } = setup(() => [card('asana')]);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Asana' }, { timeout: 10_000 }));
  const dialog = await screen.findByRole('dialog');
  expect(dialog.querySelectorAll('input')).toHaveLength(1);
  const field = within(dialog).getByLabelText('Personal access token');
  expect(field).toHaveAttribute('type', 'password');
  expect(field).toHaveAccessibleDescription(/developer console of Asana.*all the rights of its user.*"Connect with Asana" is the better way/);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Enter the personal access token.')).toBeInTheDocument();
  expect(calls).toEqual([]);
  await userEvent.click(field);
  await userEvent.paste('synthetic-asana-value');
  expect(field).toHaveValue('synthetic-asana-value');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Show Personal access token' }));
  expect(field).toHaveAttribute('type', 'text');
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-098] [REQ-089] a passed test leads to the project choice and the first import; the connect call sends the token only', async () => {
  let saved = false;
  const { calls } = setup(() => [card('asana', saved ? { status: 'connected', enabled: true, filters: { workspaceGid: '9001', projects: ['1001'] } } : {})]);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect Asana' }, { timeout: 10_000 }));
  const dialog = await screen.findByRole('dialog');
  await userEvent.click(within(dialog).getByLabelText('Personal access token'));
  await userEvent.paste('synthetic-asana-value');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(within(dialog).getByText('AIAD can read: projects, tasks.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(screen.getByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toHaveFocus();
  await userEvent.click(await within(dialog).findByRole('checkbox', { name: 'Website relaunch' }));
  saved = true;
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The first import starts now.')).toBeInTheDocument();
  expect(screen.getByRole('heading', { level: 2, name: 'Connect Asana: First import' })).toHaveFocus();
  const posted = Object.fromEntries(calls.map((c) => [c.key, c.body]));
  expect(posted['POST /api/admin/connectors/asana/connect']).toEqual({ secret: 'synthetic-asana-value' });
  expect(posted['PUT /api/admin/connectors/asana']).toEqual({ enabled: true, workspaceGid: '9001', projects: ['1001'] });
});

it('[REQ-088] [REQ-095] a connected Asana card shows the counts of projects and tasks; Manage offers "Change what to sync"', async () => {
  setup(() => [
    card('asana', {
      status: 'connected',
      enabled: true,
      lastSuccessAt: '2026-12-08T13:05:00Z',
      counts: { project: 3, task: 1204 },
      filters: { workspaceGid: '9001', projects: ['1001'] },
      firstImport: { state: 'succeeded', runAfter: null, endedAt: '2026-12-08T13:05:00Z', counts: { project: 3, task: 1204 } },
    }),
  ]);
  const heading = await screen.findByRole('heading', { level: 2, name: 'Asana' }, { timeout: 10_000 });
  const asana = within(heading.closest('div.rounded-lg') as HTMLElement);
  expect(asana.getByText('projects')).toBeInTheDocument();
  expect(asana.getByText('3')).toBeInTheDocument();
  expect(asana.getByText('tasks')).toBeInTheDocument();
  expect(asana.getByText('1,204')).toBeInTheDocument();
  await userEvent.click(asana.getByRole('button', { name: 'Manage Asana' }));
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByRole('button', { name: 'Change what to sync' })).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Change what to sync' }));
  expect(await screen.findByRole('heading', { level: 2, name: 'Connect Asana: Choose what to sync' })).toHaveFocus();
  expect(await screen.findByRole('checkbox', { name: 'Website relaunch' })).toBeChecked();
});
