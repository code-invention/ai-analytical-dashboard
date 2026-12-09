import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';
import { ConnectDialog } from './ConnectDialog';

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

const card = (source: string, extra: Partial<Connector> = {}): Connector =>
  ({
    source,
    enabled: true,
    status: 'connected',
    paused: false,
    lastSuccessAt: '2026-12-08T13:05:00Z',
    lastRun: null,
    counts: {},
    filters: {},
    firstImport: { state: 'succeeded', runAfter: null, endedAt: '2026-12-08T13:05:00Z', counts: {} },
    ...extra,
  }) as Connector;

const runs = [
  { id: 'r1', kind: 'incremental', status: 'failed', startedAt: '2026-12-08T13:00:00Z', endedAt: null, message: 'x', recordsWritten: 0 },
  { id: 'r2', kind: 'backfill', status: 'success', startedAt: '2026-12-07T13:00:00Z', endedAt: null, message: null, recordsWritten: 1200 },
];
const RUN_ID = '11111111-1111-4111-8111-111111111111';

type Handler = (init?: RequestInit) => Response | Promise<Response>;
function setup(initial: Connector[], routes: Record<string, Handler | Response> = {}) {
  let cards = initial;
  const calls: { key: string; body: unknown }[] = [];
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
      if (key === 'GET /api/admin/connectors') return Response.json(cards);
      if (path.startsWith('/api/admin/sync-runs')) return Response.json(runs);
      const route = routes[key];
      if (!route) return new Response(null, { status: 404 });
      calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return typeof route === 'function' ? route(init) : route.clone();
    }),
  );
  return { calls, setCards: (c: Connector[]) => (cards = c) };
}

async function open(name: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/data-sources'] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await userEvent.click(await screen.findByRole('button', { name: `Manage ${name}` }, { timeout: 5000 }));
  return { dialog: await screen.findByRole('dialog'), view };
}
const cardOf = async (name: string) => within((await screen.findByRole('heading', { level: 2, name })).closest('div.rounded-lg') as HTMLElement);
const noContent = () => new Response(null, { status: 204 });

it('[REQ-095] [REQ-058] [REQ-076] Manage shows the status, the last success, the runs and the last error', async () => {
  setup([card('moco', { status: 'sync_failed', lastRun: { status: 'failed', message: 'MOCO rejected the access. Replace the access.' } })]);
  const { dialog } = await open('MOCO');
  expect(within(dialog).getByText('Sync failed')).toBeInTheDocument();
  expect(within(dialog).getByText('Last successful sync: 8 Dec 2026, 14:05')).toBeInTheDocument();
  expect(within(dialog).getByText('MOCO rejected the access. Replace the access.')).toBeInTheDocument();
  const table = await within(dialog).findByRole('table', { name: 'Recent sync runs of MOCO' });
  expect(within(table).getAllByRole('row')).toHaveLength(3);
  expect(within(table).getByText('Failed')).toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-095] "Test again" shows the result', async () => {
  setup([card('moco')], { 'POST /api/admin/connectors/moco/test': Response.json({ ok: false, message: 'MOCO rejected the key.' }) });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('The access test failed. MOCO rejected the key.');
});

it('[REQ-095] "Pause sync" calls the API and the card says "Sync paused" and stays "Connected"', async () => {
  const api = setup([card('moco')], {
    'POST /api/admin/connectors/moco/pause': () => {
      api.setCards([card('moco', { paused: true })]);
      return noContent();
    },
  });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Pause sync' }));
  expect(await within(dialog).findByRole('button', { name: 'Resume sync' })).toBeInTheDocument();
  const moco = await cardOf('MOCO');
  expect(await moco.findByText('Sync paused')).toBeInTheDocument();
  expect(moco.getByText('Connected')).toBeInTheDocument();
});

it('[REQ-095] "Replace access" with a failing key keeps the old access and shows the message', async () => {
  const api = setup([card('moco')], {
    'POST /api/admin/connectors/moco/connect': Response.json({ ok: false, failureClass: 'access_rejected', entity: null, message: 'MOCO rejected the key.', readable: [] }),
  });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Replace access' }));
  const connect = await screen.findByRole('dialog', { name: /Connect MOCO/ });
  await userEvent.type(within(connect).getByLabelText('MOCO address'), 'example.mocoapp.com');
  await userEvent.type(within(connect).getByLabelText('API key'), 'new-key');
  await userEvent.click(within(connect).getByRole('button', { name: 'Next' }));
  expect(await within(connect).findByText('MOCO rejected the key.')).toBeInTheDocument();
  expect(api.calls.map((c) => c.key)).not.toContain('DELETE /api/admin/connectors/moco/credentials');
});

it('[REQ-095] "Remove access" warns that the data stays, then the card shows "Not connected"', async () => {
  const api = setup([card('moco')], {
    'DELETE /api/admin/connectors/moco/credentials': () => {
      api.setCards([card('moco', { status: 'not_connected' })]);
      return noContent();
    },
  });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  expect(within(dialog).getByText(/The data that AIAD saved stays/)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Keep access' })).toHaveFocus();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  const moco = await cardOf('MOCO');
  await waitFor(() => expect(moco.getByText('Not connected')).toBeInTheDocument());
  expect(api.calls.filter((c) => c.key.startsWith('DELETE'))).toHaveLength(1);
});

it('[REQ-095] [REQ-009] a stopped cleanup shows the counts per type and "Confirm the cleanup" calls the API once with the run ID', async () => {
  const api = setup([card('moco')], {
    'GET /api/admin/connectors/moco/reconcile/stopped': Response.json({
      runId: RUN_ID,
      entities: { user: { stored: 50, toDelete: 40 }, absence: { stored: 10, toDelete: 0 } },
    }),
    'POST /api/admin/connectors/moco/reconcile/confirm': Response.json({ queued: true }, { status: 202 }),
  });
  const { dialog } = await open('MOCO');
  expect(await within(dialog).findByText('40 people')).toBeInTheDocument();
  expect(within(dialog).queryByText(/absence/)).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Confirm the cleanup' }));
  expect(await within(dialog).findByText('AIAD queued the cleanup.')).toBeInTheDocument();
  expect(api.calls.filter((c) => c.key.endsWith('/reconcile/confirm'))).toEqual([{ key: 'POST /api/admin/connectors/moco/reconcile/confirm', body: { runId: RUN_ID } }]);
});

function jiraStep(saved: string[]) {
  const cards = [card('jira', { filters: { projects: saved } })];
  const api = setup(cards, {
    'GET /api/admin/connectors/jira/projects': Response.json([{ key: 'AAA', name: 'Alpha', selected: true, selectable: true }]),
    'PUT /api/admin/connectors/jira': Response.json({ reconcileQueued: true }),
    'GET /api/admin/connectors/first-import-window': Response.json({ insideBusinessHours: false, startsAt: '2026-12-08T20:00:00+01:00' }),
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ConnectDialog source="jira" tenantId="t" startAt="sync" onClose={vi.fn()} />
    </QueryClientProvider>,
  );
  return api;
}

it('[REQ-091] a saved Jira project that the list no longer returns stays in the save unless the Admin removes it', async () => {
  const api = jiraStep(['AAA', 'OLD']);
  await userEvent.click(await screen.findByRole('button', { name: 'Next' }));
  await waitFor(() => expect(api.calls.some((c) => c.key.startsWith('PUT'))).toBe(true));
  expect(api.calls.find((c) => c.key.startsWith('PUT'))?.body).toEqual({ enabled: true, projects: ['AAA', 'OLD'] });
});

it('[REQ-091] the Admin removes an unlisted Jira project behind the removal warning', async () => {
  const api = jiraStep(['AAA', 'OLD']);
  await userEvent.click(await screen.findByRole('checkbox', { name: 'Remove OLD' }));
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(await screen.findByText(/AIAD removes the stored data of OLD/)).toBeInTheDocument();
  expect(api.calls.some((c) => c.key.startsWith('PUT'))).toBe(false);
  await userEvent.click(screen.getByRole('button', { name: 'Save and remove' }));
  await waitFor(() => expect(api.calls.find((c) => c.key.startsWith('PUT'))?.body).toEqual({ enabled: true, projects: ['AAA'] }));
});

it('[REQ-058] a Connected source with a failed run shows the message of that run as the last error', async () => {
  setup([card('moco')]);
  const { dialog } = await open('MOCO');
  expect(await within(dialog).findByText('x')).toBeInTheDocument();
  expect(within(dialog).queryByText('No error.')).not.toBeInTheDocument();
});

it('[REQ-095] a failed check for a stopped cleanup shows an alert', async () => {
  setup([card('moco')], { 'GET /api/admin/connectors/moco/reconcile/stopped': new Response(null, { status: 503 }) });
  const { dialog } = await open('MOCO');
  expect(await within(dialog).findByText(/could not check for a stopped cleanup/)).toHaveAttribute('role', 'alert');
});

it('[REQ-091] [REQ-095] "Change what to sync" from Manage opens step 3 with the saved selection', async () => {
  setup([card('jira', { filters: { projects: ['AAA'] } })], {
    'GET /api/admin/connectors/jira/projects': Response.json([
      { key: 'AAA', name: 'Alpha', selected: true, selectable: true },
      { key: 'BBB', name: 'Beta', selected: false, selectable: true },
    ]),
  });
  const { dialog } = await open('Jira');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Change what to sync' }));
  const connect = await screen.findByRole('dialog', { name: 'Connect Jira: Choose what to sync' });
  expect(await within(connect).findByRole('checkbox', { name: 'Alpha' })).toBeChecked();
  expect(within(connect).getByRole('checkbox', { name: 'Beta' })).not.toBeChecked();
});
