import { act, render, screen, waitFor, within } from '@testing-library/react';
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
function setup(initial: Connector[], routes: Record<string, Handler | Response> = {}, runsReply: () => Response = () => Response.json(runs)) {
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
      if (path.startsWith('/api/admin/sync-runs')) return runsReply();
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
  const client = new QueryClient();
  const view = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await userEvent.click(await screen.findByRole('button', { name: `Manage ${name}` }, { timeout: 5000 }));
  return { dialog: await screen.findByRole('dialog'), view, client };
}
const cardOf = async (name: string) => within((await screen.findByRole('heading', { level: 2, name })).closest('div.rounded-lg') as HTMLElement);
const noContent = () => new Response(null, { status: 204 });

it('[REQ-095] [REQ-058] [REQ-076] Manage shows the status, the last success, the runs and the last error', async () => {
  setup([card('moco', { status: 'sync_failed', lastRun: { status: 'failed', message: 'MOCO rejected the access. Replace the access.' } })]);
  const { dialog } = await open('MOCO');
  expect(within(dialog).getByText('Sync failed')).toBeInTheDocument();
  expect(within(dialog).getByText('Last successful sync').nextElementSibling).toHaveTextContent('8 Dec 2026, 14:05');
  const error = within(dialog).getByRole('region', { name: 'Last error' });
  expect(error).toHaveTextContent('MOCO rejected the access. Replace the access.');
  const table = await within(dialog).findByRole('table', { name: 'Recent sync runs of MOCO' });
  expect(within(table).getAllByRole('row')).toHaveLength(3);
  expect(within(table).getByText('Failed')).toBeInTheDocument();
  // A start time has no year and stays on one line.
  expect(within(table).getByText('8 Dec, 14:00')).toHaveClass('whitespace-nowrap');
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-095] Manage shows no "Last error" part when no run failed', async () => {
  setup([card('moco')], {}, () => Response.json([runs[1]]));
  const { dialog } = await open('MOCO');
  await within(dialog).findByRole('table');
  expect(within(dialog).queryByText('Last error')).not.toBeInTheDocument();
  expect(within(dialog).queryByText('No error.')).not.toBeInTheDocument();
});

// The card showed this line until 2026-12-16 (Tech Lead, page review: less text on the cards).
it('[REQ-093] Manage shows the end time of the first import in Berlin time and its counts', async () => {
  const firstImport = { state: 'succeeded', runAfter: null, endedAt: '2026-12-08T18:42:00Z', counts: { time_entry: 1234, user: 56, absence: 78 } } as const;
  setup([card('moco', { firstImport })]);
  const { dialog } = await open('MOCO');
  const line = within(dialog).getByText('First import').nextElementSibling;
  expect(line).toHaveTextContent('8 Dec 2026, 19:42');
  expect(line).toHaveTextContent('1,234 time entries · 56 people · 78 absences');
  // The card keeps the current counts only.
  expect((await cardOf('MOCO')).queryByText(/Import finished|19:42/)).not.toBeInTheDocument();
});

it('[REQ-095] [REQ-091] "Change what to sync" shows only for a source with a choice: not for MOCO and HubSpot', async () => {
  setup([card('moco'), card('hubspot'), card('jira', { filters: { projects: ['AAA'] } })]);
  const first = await open('MOCO');
  expect(within(first.dialog).getByRole('button', { name: 'Test again' })).toBeInTheDocument();
  expect(within(first.dialog).queryByRole('button', { name: 'Change what to sync' })).not.toBeInTheDocument();
  await userEvent.click(within(first.dialog).getAllByRole('button', { name: 'Close' })[1]);
  await userEvent.click(screen.getByRole('button', { name: 'Manage HubSpot' }));
  expect(within(await screen.findByRole('dialog')).queryByRole('button', { name: 'Change what to sync' })).not.toBeInTheDocument();
  await userEvent.click(within(screen.getByRole('dialog')).getAllByRole('button', { name: 'Close' })[1]);
  await userEvent.click(screen.getByRole('button', { name: 'Manage Jira' }));
  expect(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Change what to sync' })).toBeInTheDocument();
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
  await userEvent.type(within(connect).getByLabelText('Account name'), 'example');
  await userEvent.type(within(connect).getByLabelText('API key'), 'new-key');
  await userEvent.click(within(connect).getByRole('button', { name: 'Next' }));
  expect(await within(connect).findByText('MOCO rejected the key.')).toBeInTheDocument();
  expect(api.calls.map((c) => c.key)).not.toContain('DELETE /api/admin/connectors/moco/credentials');
  expect((await cardOf('MOCO')).getByText('Connected')).toBeInTheDocument();
});

it('[REQ-076] the manage dialog opens with the focus on its heading', async () => {
  setup([card('moco')]);
  const { dialog } = await open('MOCO');
  expect(within(dialog).getByRole('heading', { name: 'Manage MOCO' })).toHaveFocus();
});

it('[REQ-095] [REQ-076] "Keep access" closes the warning and the focus returns to "Remove access"', async () => {
  setup([card('moco')]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Keep access' }));
  await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Remove access' })).toHaveFocus());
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

it('[REQ-095] [REQ-076] a removal with a warning of the server shows the warning on the page until the Admin closes it', async () => {
  const warning = 'AIAD deleted the stored access, but Notion did not confirm the end of it. Remove the AIAD connection in Notion under Settings, then Connections.';
  const api = setup([card('teamos')], {
    'DELETE /api/admin/connectors/teamos/credentials': () => {
      api.setCards([card('teamos', { status: 'not_connected' })]);
      return Response.json({ warning });
    },
  });
  const { dialog } = await open('Notion');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const alert = (await screen.findByText('Remove the AIAD connection in the source too.')).closest('[role="alert"]') as HTMLElement;
  expect(within(alert).getByText(warning)).toBeInTheDocument();
  expect((await axe(alert)).violations).toEqual([]);
  await userEvent.click(within(alert).getByRole('button', { name: 'Close the message' }));
  expect(screen.queryByText(warning)).not.toBeInTheDocument();
});

it('[REQ-095] a removal without a warning shows no message on the page', async () => {
  const api = setup([card('moco')], {
    'DELETE /api/admin/connectors/moco/credentials': () => {
      api.setCards([card('moco', { status: 'not_connected' })]);
      return noContent();
    },
  });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(screen.queryByText('Remove the AIAD connection in the source too.')).not.toBeInTheDocument();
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
  expect(within(dialog).getByRole('button', { name: 'Confirm the cleanup' })).toBeEnabled();
  expect(within(dialog).queryByText(/absence/)).not.toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Confirm the cleanup' }));
  // A confirmation comes first: Cancel has the focus and nothing is sent.
  expect(within(dialog).getByRole('button', { name: 'Keep the records' })).toHaveFocus();
  expect(api.calls.filter((c) => c.key.endsWith('/reconcile/confirm'))).toHaveLength(0);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove the records' }));
  expect(await within(dialog).findByText('AIAD queued the cleanup.')).toBeInTheDocument();
  await waitFor(() => expect(within(dialog).getByRole('heading', { name: 'Manage MOCO' })).toHaveFocus());
  expect(api.calls.filter((c) => c.key.endsWith('/reconcile/confirm'))).toEqual([{ key: 'POST /api/admin/connectors/moco/reconcile/confirm', body: { runId: RUN_ID } }]);
  // The run stays stopped until the worker starts a new reconcile: a second click sends no second POST.
  const again = within(dialog).getByRole('button', { name: 'Confirm the cleanup' });
  expect(again).toBeDisabled();
  await userEvent.click(again);
  expect(api.calls.filter((c) => c.key.endsWith('/reconcile/confirm'))).toHaveLength(1);
});

const STOPPED = 'GET /api/admin/connectors/moco/reconcile/stopped';
const stoppedBody = () => Response.json({ runId: RUN_ID, entities: { user: { stored: 50, toDelete: 40 } } });

it('[REQ-095] [REQ-009] a paused source disables "Confirm the cleanup" and says to resume first', async () => {
  const api = setup([card('moco', { paused: true })], { [STOPPED]: stoppedBody });
  const { dialog } = await open('MOCO');
  const button = await within(dialog).findByRole('button', { name: 'Confirm the cleanup' });
  expect(button).toBeDisabled();
  expect(within(dialog).getByText(/Select "Resume sync" first/)).toBeInTheDocument();
  await userEvent.click(button);
  expect(api.calls.filter((c) => c.key.endsWith('/reconcile/confirm'))).toHaveLength(0);
});

it('[REQ-095] [REQ-076] "Keep the records" closes the confirmation and the focus returns to "Confirm the cleanup"', async () => {
  setup([card('moco')], { [STOPPED]: stoppedBody });
  const { dialog } = await open('MOCO');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Confirm the cleanup' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Keep the records' }));
  await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Confirm the cleanup' })).toHaveFocus());
});

it('[REQ-095] a 409 on the cleanup confirm names both causes', async () => {
  setup([card('moco')], { [STOPPED]: stoppedBody, 'POST /api/admin/connectors/moco/reconcile/confirm': new Response(null, { status: 409 }) });
  const { dialog } = await open('MOCO');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Confirm the cleanup' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove the records' }));
  expect(await within(dialog).findByText(/already queued, or the sync is paused/)).toBeInTheDocument();
});

it('[REQ-095] "Resume sync" calls the API and the card drops "Sync paused"', async () => {
  const api = setup([card('moco', { paused: true })], {
    'POST /api/admin/connectors/moco/resume': () => {
      api.setCards([card('moco')]);
      return noContent();
    },
  });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Resume sync' }));
  expect(await within(dialog).findByRole('button', { name: 'Pause sync' })).toBeInTheDocument();
  expect(api.calls.filter((c) => c.key.endsWith('/resume'))).toHaveLength(1);
});

it('[REQ-095] a failed "Remove access" shows the message and leaves the warning', async () => {
  setup([card('moco')], { 'DELETE /api/admin/connectors/moco/credentials': new Response(null, { status: 500 }) });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('AIAD could not do this. Try again in a moment.');
  expect(within(dialog).getByRole('button', { name: 'Test again' })).toBeInTheDocument();
  await waitFor(() => expect(within(dialog).getByRole('heading', { name: 'Manage MOCO' })).toHaveFocus());
});

it('[REQ-058] a failed runs call shows a message, and no run shows "No run yet."', async () => {
  setup([card('moco')], {}, () => new Response(null, { status: 500 }));
  const first = await open('MOCO');
  expect(await within(first.dialog).findByText(/could not load the runs/)).toBeInTheDocument();
  first.view.unmount();
  setup([card('moco')], {}, () => Response.json([]));
  const second = await open('MOCO');
  expect(await within(second.dialog).findByText('No run yet.')).toBeInTheDocument();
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

it('[REQ-091] [REQ-095] [REQ-009] the Admin removes an unlisted Jira project behind the removal warning and the PUT carries confirmRemoval', async () => {
  const api = jiraStep(['AAA', 'OLD']);
  const group = await screen.findByRole('group', { name: 'Saved projects that AIAD cannot list' });
  expect(group).toHaveAccessibleDescription(/archived or not readable/);
  await userEvent.click(within(group).getByRole('checkbox', { name: 'Remove OLD' }));
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(await screen.findByText(/AIAD removes the stored data of OLD/)).toBeInTheDocument();
  expect(api.calls.some((c) => c.key.startsWith('PUT'))).toBe(false);
  await userEvent.click(screen.getByRole('button', { name: 'Save and remove' }));
  await waitFor(() => expect(api.calls.find((c) => c.key.startsWith('PUT'))?.body).toEqual({ enabled: true, projects: ['AAA'], confirmRemoval: true }));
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

it('[REQ-095] "Remove access" shows no old error of a failed "Test again"', async () => {
  setup([card('moco')], { 'POST /api/admin/connectors/moco/test': Response.json({ ok: false, message: 'MOCO rejected the key.' }) });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('The access test failed.');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  expect(within(dialog).getByText(/The data that AIAD saved stays/)).toBeInTheDocument();
  expect(within(dialog).queryByText(/The access test failed/)).not.toBeInTheDocument();
});

it('[REQ-095] [REQ-076] Escape in the "Remove access" step returns to the main view, the dialog stays open and the focus is on the opener', async () => {
  setup([card('moco')]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove access' }));
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog', { name: 'Manage MOCO' })).toBeInTheDocument();
  await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Remove access' })).toHaveFocus());
  expect(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)).toBeEnabled();
  // A second Escape, now in the main view, closes the dialog.
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('[REQ-095] [REQ-076] Escape in the cleanup step returns to the main view, the dialog stays open and the focus is on the opener', async () => {
  setup([card('moco')], { [STOPPED]: stoppedBody });
  const { dialog } = await open('MOCO');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Confirm the cleanup' }));
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog', { name: 'Manage MOCO' })).toBeInTheDocument();
  await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Confirm the cleanup' })).toHaveFocus());
});

it('[REQ-095] a refetch to no stopped run while the cleanup step is open shows the main view with Close', async () => {
  let stopped = true;
  setup([card('moco')], { [STOPPED]: () => (stopped ? stoppedBody() : new Response(null, { status: 404 })) });
  const { dialog, client } = await open('MOCO');
  await userEvent.click(await within(dialog).findByRole('button', { name: 'Confirm the cleanup' }));
  // Only the X button of the heading is there: the footer Close is hidden in a confirm step.
  expect(within(dialog).getAllByRole('button', { name: 'Close' })).toHaveLength(1);
  stopped = false;
  await act(async () => {
    await client.invalidateQueries({ queryKey: ['admin', 'reconcile-stopped'] });
  });
  expect(await within(dialog).findByRole('button', { name: 'Test again' })).toBeInTheDocument();
  expect(within(dialog).getAllByRole('button', { name: 'Close' })).toHaveLength(2);
  expect(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)).toBeEnabled();
});

it('[REQ-095] Close is disabled while an action runs, and "Test again" shows the testing status', async () => {
  let release: (r: Response) => void = () => undefined;
  setup([card('moco')], { 'POST /api/admin/connectors/moco/test': () => new Promise<Response>((res) => (release = res)) });
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  expect(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)).toBeDisabled();
  expect(within(dialog).getByRole('status')).toHaveTextContent('Testing the access…');
  release(Response.json({ ok: true, message: '' }));
  expect(await within(dialog).findByText('The access works.')).toBeInTheDocument();
  expect(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)).toBeEnabled();
  expect(within(dialog).queryByText('Testing the access…')).not.toBeInTheDocument();
});

it('[REQ-095] after an action the sync-runs query refetches', async () => {
  let runCalls = 0;
  setup([card('moco')], { 'POST /api/admin/connectors/moco/test': Response.json({ ok: true, message: '' }) }, () => {
    runCalls += 1;
    return Response.json(runs);
  });
  const { dialog } = await open('MOCO');
  await within(dialog).findByRole('table');
  const before = runCalls;
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  await within(dialog).findByText('The access works.');
  await waitFor(() => expect(runCalls).toBeGreaterThan(before));
});

it('[REQ-076] the runs table follows the Artifact table: header style, row borders and 44 px cells', async () => {
  setup([card('moco')]);
  const { dialog } = await open('MOCO');
  const table = await within(dialog).findByRole('table', { name: 'Recent sync runs of MOCO' });
  const [header, firstRow] = within(table).getAllByRole('row').map((r) => r);
  expect(header).toHaveClass('bg-bg-subtle');
  expect(within(header).getAllByRole('columnheader')[0]).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  expect(firstRow).toHaveClass('border-t', 'border-border-subtle');
  expect(within(firstRow).getAllByRole('cell')[0]).toHaveClass('h-11');
});
