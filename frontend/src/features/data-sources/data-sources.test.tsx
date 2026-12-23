import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import notion from '@/assets/sources/notion.svg';
import { makeRouter } from '@/router';
import { SourceCard } from './SourceCard';
import { StandardDashboardsNotice } from './StandardDashboardsNotice';
import { prebuiltKey } from './prebuilt-dashboards';
import type { Connector } from './api';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/data-sources');

// jsdom has no showModal and close.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});

afterEach(() => vi.unstubAllGlobals());

const base = { paused: false, lastSuccessAt: null, lastRun: null, counts: {}, firstImport: { state: 'none', runAfter: null } };
const connector = (over: Partial<Connector>): Connector => ({ source: 'moco', status: 'connected', ...base, ...over }) as Connector;

const overview: Connector[] = [
  connector({
    source: 'moco',
    lastSuccessAt: '2026-12-08T13:05:00Z',
    counts: { time_entry: 1234, user: 56, absence: 78 },
  }),
  connector({ source: 'teamos', status: 'not_connected' }),
  connector({
    source: 'jira',
    status: 'sync_failed',
    lastSuccessAt: '2026-12-01T09:00:00Z',
    lastRun: { status: 'failed', message: 'Jira rejected the access. Replace the access.' },
    counts: { issue: 3 },
  }),
  connector({ source: 'hubspot', paused: true, firstImport: { state: 'running', runAfter: null } }),
];

function fakeApi(roles = ['admin'], connectors: Response | Connector[] = overview, excluded?: unknown[]) {
  const fetchMock = vi.fn(async (path: string) => {
    if (path === '/api/me')
      return Response.json({
        userId: 'u1',
        activeTenant: { id: 't', name: 'T' },
        roles,
        tenants: [{ id: 't', name: 'T', roles }],
      });
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/admin/connectors') return connectors instanceof Response ? connectors : Response.json(connectors);
    if (path === '/api/admin/teamos/excluded-pages' && excluded) return Response.json(excluded);
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPage(path = '/admin/data-sources') {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-087] an Admin sees "Data sources" in the sidebar and it opens the page with four cards', async () => {
  fakeApi();
  renderPage('/');
  await userEvent.click(await screen.findByRole('link', { name: 'Data sources' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Data sources' })).toBeInTheDocument();
  const names = (await screen.findAllByRole('heading', { level: 2 })).map((h) => h.textContent);
  expect(names).toEqual(['MOCO', 'Notion', 'Jira', 'HubSpot']);
});

it('[REQ-085] [REQ-088] a source that is not connected offers Connect at once: no setup checklist comes first', async () => {
  const fetchMock = fakeApi();
  renderPage();
  expect(await screen.findByRole('button', { name: 'Connect Notion' })).toBeInTheDocument();
  expect(screen.queryByText(/setup items/i)).toBeNull();
  // The Onboarding page and its menu item are removed, and the page asks the API for no checklist.
  expect(screen.queryByRole('link', { name: 'Onboarding' })).toBeNull();
  expect(fetchMock.mock.calls.some(([path]) => String(path).includes('onboarding'))).toBe(false);
});

// The list had a page and a menu item of its own until 2026-12-16 (Tech Lead, page review).
it('[REQ-057] [REQ-076] the Notion card opens the pages to leave out, also with no access; no menu item does; Close returns the focus', async () => {
  fakeApi(['admin'], overview, [{ pageId: '00112233445566778899aabbccddeeff', addedAt: '2026-12-01T09:00:00Z' }]);
  renderPage();
  const open = await screen.findByRole('button', { name: 'Pages to leave out (1)' });
  // Only the Notion card has it, and that card has no access here.
  expect(screen.getAllByRole('button', { name: /Pages to leave out/ })).toHaveLength(1);
  const card = screen.getByRole('heading', { level: 2, name: 'Notion' }).closest('.rounded-lg') as HTMLElement;
  expect(within(card).getByText('Not connected')).toBeInTheDocument();
  expect(card).toContainElement(open);
  expect(screen.queryByRole('link', { name: /Excluded pages|Pages to leave out/ })).toBeNull();
  await userEvent.click(open);
  const dialog = await screen.findByRole('dialog', { name: 'Notion pages to leave out' });
  expect(await within(dialog).findByRole('rowheader', { name: 'Page 1' })).toBeInTheDocument();
  await userEvent.click(within(dialog).getAllByRole('button', { name: 'Close' })[1]);
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(open).toHaveFocus();
});

it('[REQ-057] the card shows no count while the list is not loaded, and the page still opens the list', async () => {
  fakeApi();
  renderPage();
  expect(await screen.findByRole('button', { name: 'Pages to leave out' })).toBeInTheDocument();
});

it('[REQ-087] a Management-only user gets the page with the upload card only, and no connector request', async () => {
  const fetchMock = fakeApi(['management']);
  renderPage('/admin/data-sources');
  expect(await screen.findByRole('heading', { level: 1, name: 'Data sources' })).toBeInTheDocument();
  expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Uploaded files']);
  expect(screen.getByRole('link', { name: 'Data sources' })).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: 'Map clients' })).not.toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalledWith('/api/admin/connectors', expect.anything());
});

it('[REQ-087] a user without the Admin and the Management role sees no entry and gets the no-access page on the route', async () => {
  const fetchMock = fakeApi(['viewer']);
  renderPage('/admin/data-sources');
  expect(await screen.findByRole('heading', { level: 1, name: 'Only Admins and Management users can open this page.' })).toBeInTheDocument();
  expect(screen.getByText(/does not have the Admin role or the Management role/)).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /sign in/i })).not.toBeInTheDocument();
  expect(screen.queryByRole('link', { name: 'Data sources' })).not.toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalledWith('/api/admin/connectors', expect.anything());
});

it('[REQ-087] an Admin with the Management role sees the four source cards and the upload card', async () => {
  fakeApi(['admin', 'management']);
  renderPage('/admin/data-sources');
  await screen.findByRole('heading', { level: 2, name: 'MOCO' });
  expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['MOCO', 'Notion', 'Jira', 'HubSpot', 'Uploaded files']);
  expect(screen.getByText('Connect your tools, check that each source syncs, and upload files.')).toBeInTheDocument();
});

// A count is a figure: the name of the entity type, and the number next to it.
const figure = (scope: ReturnType<typeof within>, label: string) => scope.getByText(label).nextElementSibling;

it('[REQ-088] [REQ-076] each status shows text and a mark, last sync in Berlin time, counts and the cause', async () => {
  fakeApi();
  const { container } = renderPage();
  const card = async (name: string) => (await screen.findByRole('heading', { name })).closest('div.rounded-lg') as HTMLElement;
  const moco = within(await card('MOCO'));
  expect(moco.getByText('Connected')).toBeInTheDocument();
  expect(moco.getByText('Last sync: 8 Dec 2026, 14:05')).toBeInTheDocument();
  expect(figure(moco, 'time entries')).toHaveTextContent('1,234');
  expect(figure(moco, 'people')).toHaveTextContent('56');
  expect(figure(moco, 'absences')).toHaveTextContent('78');
  const teamos = within(await card('Notion'));
  expect(teamos.getByText('Not connected')).toBeInTheDocument();
  expect(teamos.queryByText(/Last sync|Not synced/)).not.toBeInTheDocument();
  // A card without access says what the source brings, in one line.
  expect(teamos.getByText('Imports the projects and the shared pages.')).toBeInTheDocument();
  const jira = within(await card('Jira'));
  expect(jira.getByText('Sync failed')).toBeInTheDocument();
  expect(jira.getByText('Jira rejected the access. Replace the access.')).toBeInTheDocument();
  // The word carries the status; the dot before it is decoration.
  for (const label of ['Connected', 'Not connected', 'Sync failed']) {
    expect(screen.getAllByText(label)[0].querySelector('[aria-hidden="true"]')).not.toBeNull();
  }
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-088] each card shows the logo of its product as decoration, with the name and the kind of the product', async () => {
  fakeApi();
  const { container } = renderPage();
  await screen.findByRole('heading', { level: 2, name: 'MOCO' });
  const logos = [...container.querySelectorAll('img')];
  expect(logos).toHaveLength(4);
  for (const logo of logos) {
    expect(logo).toHaveAttribute('alt', '');
    expect(logo.closest('[aria-hidden="true"]')).not.toBeNull();
  }
  // The card shows the Notion mark.
  expect(screen.getByText('Projects and pages')).toBeInTheDocument();
  expect(logos[1]).toHaveAttribute('src', notion);
  expect(new Set(logos.map((logo) => logo.getAttribute('src'))).size).toBe(4);
});

it('[REQ-088] a card shows "Sync paused", "Not synced yet" and a running first import', async () => {
  fakeApi();
  renderPage();
  const hubspot = within((await screen.findByRole('heading', { name: 'HubSpot' })).closest('div.rounded-lg') as HTMLElement);
  expect(hubspot.getByText('Connected')).toBeInTheDocument();
  expect(hubspot.getByText('Sync paused')).toBeInTheDocument();
  expect(hubspot.getByText(/Not synced yet/)).toBeInTheDocument();
  expect(hubspot.getByText('First import running')).toBeInTheDocument();
  // The import line says why there is no record: the card does not add "No records yet".
  expect(hubspot.queryByText('No records yet')).not.toBeInTheDocument();
});

it('[REQ-088] a connected card without records and without a planned import says "No records yet"', () => {
  render(<SourceCard connector={connector({})} />);
  expect(screen.getByText('No records yet')).toBeInTheDocument();
});

it('[REQ-088] [REQ-095] a card without access does not say "Sync paused": "Remove access" pauses the source', () => {
  render(<SourceCard connector={connector({ status: 'not_connected', paused: true })} />);
  expect(screen.getByText('Not connected')).toBeInTheDocument();
  expect(screen.queryByText('Sync paused')).not.toBeInTheDocument();
});

it('[REQ-088] a scheduled first import shows its time, or no time when the API sends none', () => {
  const scheduled = (runAfter: string | null) => connector({ firstImport: { state: 'scheduled', runAfter } });
  const { unmount } = render(<SourceCard connector={scheduled('2026-12-09T01:30:00Z')} />);
  expect(screen.getByText('First import scheduled for 9 Dec 2026, 02:30')).toBeInTheDocument();
  unmount();
  render(<SourceCard connector={scheduled(null)} />);
  expect(screen.getByText('First import scheduled')).toBeInTheDocument();
});

it('[REQ-088] a card shows a button only when the page passes its handler', async () => {
  const onConnect = vi.fn();
  const onManage = vi.fn();
  const { rerender } = render(<SourceCard connector={connector({ status: 'not_connected' })} />);
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
  rerender(<SourceCard connector={connector({ status: 'not_connected' })} onConnect={onConnect} onManage={onManage} />);
  await userEvent.click(screen.getByRole('button', { name: 'Connect MOCO' }));
  expect(onConnect).toHaveBeenCalledWith('moco');
  rerender(<SourceCard connector={connector({ status: 'sync_failed' })} onConnect={onConnect} onManage={onManage} />);
  await userEvent.click(screen.getByRole('button', { name: 'Manage MOCO' }));
  expect(onManage).toHaveBeenCalledWith('moco');
});

it('[REQ-088] a failed first import shows its own cause after a later run of another kind succeeded', () => {
  // AIAD-527: the nightly reconcile succeeded, so the card is Connected and lastRun has no message.
  const message = 'Asana did not accept the token. Copy the whole token again from Asana.';
  const failed = (over: Partial<Connector['firstImport']>) =>
    connector({
      source: 'asana',
      lastRun: { status: 'success', message: null } as Connector['lastRun'],
      firstImport: { state: 'failed', runAfter: null, ...over },
    });
  const { rerender } = render(<SourceCard connector={failed({ message })} onRetry={vi.fn()} />);
  expect(screen.getByText('Sync failed')).toBeInTheDocument();
  expect(screen.getByText(message)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  expect(screen.queryByText(/continues where it stopped/)).not.toBeInTheDocument();
  // An older API sends no message: the fallback says what happened and promises nothing.
  rerender(<SourceCard connector={failed({})} onRetry={vi.fn()} />);
  expect(screen.getByText('The import stopped before it finished.')).toBeInTheDocument();
});

it('[REQ-057] a card shows "Pages to leave out" only when the page passes its handler', async () => {
  const onExcluded = vi.fn();
  const teamos = connector({ source: 'teamos', status: 'not_connected' });
  const { rerender } = render(<SourceCard connector={teamos} excludedCount={2} />);
  expect(screen.queryByRole('button', { name: /Pages to leave out/ })).not.toBeInTheDocument();
  rerender(<SourceCard connector={teamos} onExcluded={onExcluded} excludedCount={2} />);
  await userEvent.click(screen.getByRole('button', { name: 'Pages to leave out (2)' }));
  expect(onExcluded).toHaveBeenCalledTimes(1);
  // An empty list shows no count.
  rerender(<SourceCard connector={teamos} onExcluded={onExcluded} excludedCount={0} />);
  expect(screen.getByRole('button', { name: 'Pages to leave out' })).toBeInTheDocument();
});

const entityTable: [string, string, string][] = [
  ['time_entry', 'time entry', 'time entries'],
  ['user', 'person', 'people'],
  ['absence', 'absence', 'absences'],
  ['project', 'project', 'projects'],
  ['customer', 'customer', 'customers'],
  ['issue', 'issue', 'issues'],
  ['issue_status_change', 'issue status change', 'issue status changes'],
  ['sprint', 'sprint', 'sprints'],
  ['company', 'company', 'companies'],
  ['deal', 'deal', 'deals'],
  ['deal_company', 'deal-company link', 'deal-company links'],
  ['pipeline_stage', 'pipeline stage', 'pipeline stages'],
  ['contact', 'contact', 'contacts'],
  ['owner', 'owner', 'owners'],
  ['client', 'client', 'clients'],
  ['document', 'document', 'documents'],
  ['employment', 'employment record', 'employment records'],
  ['planned_billing', 'planned billing item', 'planned billing items'],
  ['invoice', 'invoice', 'invoices'],
  ['cost_rate', 'cost rate', 'cost rates'],
];

it.each(entityTable)('[REQ-088] a card names %s in the singular for 1 and the plural for 2', (key, one, many) => {
  const { unmount } = render(<SourceCard connector={connector({ counts: { [key]: 1 } })} />);
  expect(figure(screen, one)).toHaveTextContent('1');
  unmount();
  render(<SourceCard connector={connector({ counts: { [key]: 2 } })} />);
  expect(figure(screen, many)).toHaveTextContent('2');
});

it('[REQ-088] a card shows an unknown entity key with spaces and adds nothing', () => {
  render(<SourceCard connector={connector({ counts: { foo_bar: 3 } })} />);
  expect(figure(screen, 'foo bar')).toHaveTextContent('3');
});

it('[REQ-088] a failed call shows the error state, and "Try again" loads the cards', async () => {
  let fail = true;
  const fetchMock = fakeApi();
  const original = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (path: string) =>
    path === '/api/admin/connectors' && fail ? new Response(null, { status: 500 }) : original(path),
  );
  renderPage();
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load the data sources.');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  await waitFor(() => expect(screen.getByRole('heading', { name: 'MOCO' })).toBeInTheDocument());
  expect(within(screen.getByRole('main')).queryByRole('alert')).not.toBeInTheDocument();
});

it('[REQ-088] skeleton cards show while the overview loads', async () => {
  const fetchMock = fakeApi();
  const original = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation((path: string) =>
    path === '/api/admin/connectors' ? new Promise<Response>(() => {}) : original(path),
  );
  const { container } = renderPage();
  await screen.findByRole('heading', { level: 1, name: 'Data sources' });
  expect(container.querySelectorAll('[aria-busy="true"]')).toHaveLength(5);
});

const waiting = 'AIAD creates the standard dashboard after the first import.';
const ready = 'The standard dashboard is ready: Management Overview.';
const noticeBox = () => screen.getByTestId('standard-dashboards-live').parentElement as HTMLElement;
// The one live region carries the announced text; the visible Alert repeats it.
const expectLive = (text: string) =>
  waitFor(() => expect(screen.getByTestId('standard-dashboards-live')).toHaveTextContent(text));

function prebuiltApi(
  initial: string,
  retryStatus = 202,
  afterRetry = retryStatus === 202 ? 'pending' : initial,
  connectors: Connector[] = overview,
) {
  let state = initial;
  const base = fakeApi(['admin'], connectors);
  const fetchMock = vi.fn(async (path: string) => {
    if (path === '/api/admin/prebuilt-dashboards') return Response.json({ state });
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/admin/prebuilt-dashboards/retry') {
      state = afterRetry;
      if (retryStatus !== 202) return new Response(null, { status: retryStatus });
      return Response.json({ state }, { status: 202 });
    }
    return base(path);
  });
  vi.stubGlobal('fetch', fetchMock);
  return Object.assign(fetchMock, { setState: (next: string) => void (state = next) });
}

const notImported = [connector({ source: 'moco' }), connector({ source: 'teamos', status: 'not_connected' })];
const missing = 'The standard dashboard is not on the Dashboards page.';

it.each([
  // No finished import: the state none keeps the waiting text.
  ['none', waiting],
  ['pending', waiting],
])('[REQ-094] the state "%s" shows its text, with an icon and without a link or button', async (state, text) => {
  prebuiltApi(state, 202, undefined, notImported);
  const { container } = renderPage();
  await expectLive(text);
  const notice = within(noticeBox());
  expect(notice.queryByRole('button')).not.toBeInTheDocument();
  expect(notice.queryByRole('link')).not.toBeInTheDocument();
  expect(noticeBox().querySelector('svg[aria-hidden="true"]')).not.toBeNull();
  expect((await axe(container)).violations).toEqual([]);
});

// The page said "ready" on every visit until 2026-12-16 (Tech Lead, page review): a state that does not change is no news.
it('[REQ-094] a dashboard that is ready when the page opens shows no notice', async () => {
  prebuiltApi('created');
  renderPage();
  expect(await screen.findByRole('heading', { name: 'MOCO' })).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByText(/standard dashboard/)).not.toBeInTheDocument());
  expect(screen.queryByTestId('standard-dashboards-live')).not.toBeInTheDocument();
});

it('[REQ-094] a dashboard that became ready between two visits shows no notice', async () => {
  // The cache still holds the state of the visit before.
  prebuiltApi('created');
  const client = new QueryClient();
  client.setQueryData(prebuiltKey('t1'), { state: 'pending' });
  render(
    <QueryClientProvider client={client}>
      <StandardDashboardsNotice tenantId="t1" importDone />
    </QueryClientProvider>,
  );
  await waitFor(() => expect(client.getQueryData(prebuiltKey('t1'))).toEqual({ state: 'created' }));
  await waitFor(() => expect(screen.queryByText(/standard dashboard/)).not.toBeInTheDocument());
  expect(screen.queryByTestId('standard-dashboards-live')).not.toBeInTheDocument();
});

it('[REQ-094] [REQ-076] the state "failed" shows an error alert, and "Try again" calls retry and shows the pending text', async () => {
  const fetchMock = prebuiltApi('failed');
  const { container } = renderPage();
  const alert = await within(await screen.findByRole('main')).findByRole('alert');
  expect(alert).toHaveTextContent('AIAD could not create the standard dashboard.');
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(within(alert).getByRole('button', { name: 'Try again' }));
  await expectLive(waiting);
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/admin/prebuilt-dashboards/retry',
    expect.objectContaining({ method: 'POST' }),
  );
});

it('[REQ-094] a failed retry keeps the error and the button, and says so', async () => {
  prebuiltApi('failed', 500);
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('AIAD could not start a new try. Try again later.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
});

it('[REQ-094] the notice stays out of the page when the state does not load', async () => {
  const base = fakeApi();
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) =>
      path === '/api/admin/prebuilt-dashboards' ? new Response(null, { status: 500 }) : base(path),
    ),
  );
  renderPage();
  expect(await screen.findByRole('heading', { name: 'MOCO' })).toBeInTheDocument();
  expect(screen.queryByText(/standard dashboard/)).not.toBeInTheDocument();
});

it('[REQ-094] a 409 on retry refetches the state and shows the pending text', async () => {
  prebuiltApi('failed', 409, 'pending');
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  await expectLive(waiting);
  expect(screen.queryByText('AIAD could not start a new try. Try again later.')).not.toBeInTheDocument();
});

it('[REQ-094] [REQ-076] after "Try again" the focus moves to the notice, and the pending text is announced', async () => {
  prebuiltApi('failed');
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  await expectLive(waiting);
  await waitFor(() => expect(noticeBox()).toHaveFocus());
});

it('[REQ-094] [REQ-076] when the retry call fails and the state stays failed, the focus stays on the button', async () => {
  prebuiltApi('failed', 500);
  renderPage();
  const button = await screen.findByRole('button', { name: 'Try again' });
  await userEvent.click(button);
  await screen.findByText('AIAD could not start a new try. Try again later.');
  expect(button).toHaveFocus();
});

it('[REQ-094] [REQ-076] the one live region stays mounted and announces the change from pending to created', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const api = prebuiltApi('pending');
    renderPage();
    await expectLive(waiting);
    const region = screen.getByTestId('standard-dashboards-live');
    expect(region).toHaveAttribute('role', 'status');
    api.setState('created');
    await vi.advanceTimersByTimeAsync(15000);
    await expectLive(ready);
    expect(screen.getByTestId('standard-dashboards-live')).toBe(region);
    // The success notice shows, and its sentence is in the accessibility tree once: in the live region.
    const exposed = within(noticeBox()).getAllByText(ready, { ignore: '[aria-hidden="true"], [aria-hidden="true"] *' });
    expect(exposed).toEqual([region]);
    expect(within(noticeBox()).getAllByText(ready)).toHaveLength(2);
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-094] a 409 does not leave a "could not start" text on a later failed state', async () => {
  let state = 'failed';
  const base = fakeApi();
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/admin/prebuilt-dashboards') return Response.json({ state });
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/admin/prebuilt-dashboards/retry') {
        state = 'failed';
        return new Response(null, { status: 409 });
      }
      return base(path);
    }),
  );
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument());
  expect(screen.queryByText('AIAD could not start a new try. Try again later.')).not.toBeInTheDocument();
});

it('[REQ-094] an older state request in flight does not overwrite the pending state of a successful retry', async () => {
  let release: () => void = () => {};
  let gets = 0;
  const base = fakeApi();
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/admin/prebuilt-dashboards') {
        gets += 1;
        if (gets === 1) return Response.json({ state: 'failed' });
        // The second GET starts before the retry and answers after it.
        await new Promise<void>((resolve) => (release = resolve));
        return Response.json({ state: 'failed' });
      }
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/admin/prebuilt-dashboards/retry') return Response.json({ state: 'pending' }, { status: 202 });
      return base(path);
    }),
  );
  renderPage();
  const button = await screen.findByRole('button', { name: 'Try again' });
  Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
  window.dispatchEvent(new Event('visibilitychange'));
  await waitFor(() => expect(gets).toBe(2));
  await userEvent.click(button);
  await expectLive(waiting);
  release();
  await new Promise((r) => setTimeout(r, 50));
  expect(screen.getByTestId('standard-dashboards-live')).toHaveTextContent(waiting);
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument();
});

it('[REQ-094] a pending state refetches every 15 seconds until the job ends', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const api = prebuiltApi('pending');
    renderPage();
    await expectLive(waiting);
    api.setState('created');
    await vi.advanceTimersByTimeAsync(15000);
    await expectLive(ready);
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-094] after "created" the poll stops: 15 more seconds give no new request', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const api = prebuiltApi('pending');
    renderPage();
    await expectLive(waiting);
    api.setState('created');
    await vi.advanceTimersByTimeAsync(15000);
    await expectLive(ready);
    const gets = () => api.mock.calls.filter(([path]) => path === '/api/admin/prebuilt-dashboards').length;
    const before = gets();
    await vi.advanceTimersByTimeAsync(15000);
    expect(gets()).toBe(before);
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-094] [REQ-076] the state "pending" has its sentence once in the accessibility tree', async () => {
  prebuiltApi('pending', 202, undefined, notImported);
  renderPage();
  await expectLive(waiting);
  const exposed = within(noticeBox()).getAllByText(waiting, { ignore: '[aria-hidden="true"], [aria-hidden="true"] *' });
  expect(exposed).toHaveLength(1);
  expect(exposed[0]).toBe(screen.getByTestId('standard-dashboards-live'));
});

it('[REQ-088] an entity key from Object.prototype shows its own name, not "undefined"', () => {
  render(<SourceCard connector={connector({ counts: { constructor: 1 } })} />);
  expect(figure(screen, 'constructor')).toHaveTextContent('1');
});

it('[REQ-017] the Data sources header links to the client mapping screen', async () => {
  fakeApi();
  renderPage();
  const link = await screen.findByRole('link', { name: 'Map clients' });
  expect(link).toHaveAttribute('href', '/admin/mapping/clients');
});

it('[REQ-094] [REQ-076] the state "none" with a finished import shows the neutral text and "Create now"', async () => {
  prebuiltApi('none');
  const { container } = renderPage();
  await expectLive(missing);
  expect(within(noticeBox()).getByRole('button', { name: 'Create now' })).toBeInTheDocument();
  expect(noticeBox()).not.toHaveTextContent(/never|did not create/i);
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-094] "Create now" calls retry, shows the pending text and moves the focus to the notice', async () => {
  const fetchMock = prebuiltApi('none');
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create now' }));
  await expectLive(waiting);
  expect(screen.queryByRole('button', { name: 'Create now' })).not.toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    '/api/admin/prebuilt-dashboards/retry',
    expect.objectContaining({ method: 'POST' }),
  );
  await waitFor(() => expect(noticeBox()).toHaveFocus());
});

it('[REQ-094] a 409 on "Create now" is not an error and shows the pending text', async () => {
  prebuiltApi('none', 409, 'pending');
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create now' }));
  await expectLive(waiting);
  expect(screen.queryByText('AIAD could not start a new try. Try again later.')).not.toBeInTheDocument();
});

it('[REQ-094] a failed "Create now" call says so and keeps the button', async () => {
  prebuiltApi('none', 500);
  renderPage();
  const button = await screen.findByRole('button', { name: 'Create now' });
  await userEvent.click(button);
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('AIAD could not start a new try. Try again later.');
  expect(button).toHaveFocus();
});
