import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

afterEach(() => vi.unstubAllGlobals());

const suggestion = (id: string, entityType: string, record: string, confidence: number, reason: string) => ({
  id,
  entityType,
  aiadRecord: { id: 'c1', name: 'Contoso Demo' },
  sourceRecord: { source: 'hubspot', sourceId: `h-${id}`, name: record },
  confidence,
  reason,
});

function fakeApi(roles = ['admin'], decideStatus = 204, create: { status: number; title?: string } = { status: 201 }) {
  let list = [
    suggestion('s1', 'client', 'Contoso Ltd', 0.92, 'Names match'),
    suggestion('s2', 'client', 'Contoso Europe', 0.71, 'Names are close'),
    suggestion('s3', 'project', 'Portal', 0.8, 'Keys match'),
  ];
  let clients = [
    { id: 'c1', name: 'Contoso Demo', links: [{ source: 'hubspot', sourceId: 'h-1', name: 'Contoso Legacy' }] },
  ];
  let unlinked = [
    { source: 'hubspot', sourceId: 'h-9', name: 'Adventure Demo Ltd' },
    { source: 'notion', sourceId: 'n-1', name: 'Tailspin Demo' },
  ];
  const calls: string[] = [];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/me')
      return Response.json({
        userId: 'u1',
        activeTenant: { id: 't', name: 'T' },
        roles,
        tenants: [{ id: 't', name: 'T', roles }],
      });
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/admin/link-suggestions') return Response.json(list);
    if (path === '/api/admin/registry/clients' && init?.method === 'GET') return Response.json(clients);
    if (path === '/api/admin/registry/clients/unlinked-records') return Response.json(unlinked);
    if (path === '/api/admin/registry/clients' && init?.method === 'POST') {
      calls.push(`POST ${path} ${String(init.body)}`);
      if (create.status !== 201) return Response.json({ title: create.title }, { status: create.status });
      const { sourceId } = JSON.parse(String(init.body)) as { sourceId: string };
      const record = unlinked.find((u) => u.sourceId === sourceId)!;
      unlinked = unlinked.filter((u) => u !== record);
      clients = [...clients, { id: 'c2', name: record.name, links: [record] }];
      return Response.json({}, { status: 201 });
    }
    const decide = /link-suggestions\/(\w+)\/(confirm|reject)$/.exec(path);
    if (decide && init?.method === 'POST') {
      calls.push(`POST ${path}`);
      if (decideStatus === 204) list = list.filter((x) => x.id !== decide[1]);
      return new Response(null, { status: decideStatus });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return { calls, fetchMock };
}

function renderPage() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/mapping/clients'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-017] [REQ-076] lists client suggestions with source, reason and confidence, and no project suggestion', async () => {
  fakeApi();
  const { container } = renderPage();
  const table = await screen.findByRole('table', { name: 'Suggested links between source records and AIAD clients' });
  expect(within(table).getByText('Contoso Ltd')).toBeInTheDocument();
  expect(within(table).getAllByText('HubSpot')).toHaveLength(2);
  expect(within(table).getByText('92%')).toBeInTheDocument();
  expect(within(table).getByText('Names match')).toBeInTheDocument();
  expect(within(table).queryByText('Portal')).not.toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-017] confirming a suggestion removes it from the list and says it is linked', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' }));
  expect(await screen.findByText('Contoso Ltd is linked to Contoso Demo.')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /Confirm link of Contoso Ltd/ })).not.toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/link-suggestions/s1/confirm']);
});

it('[REQ-076] after a decision the focus moves to the next Confirm button, then to the heading', async () => {
  fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' }));
  const next = await screen.findByRole('button', { name: 'Confirm link of Contoso Europe to Contoso Demo' });
  await waitFor(() => expect(next).toHaveFocus());
  await userEvent.tab();
  expect(screen.getByRole('button', { name: 'Reject link of Contoso Europe to Contoso Demo' })).toHaveFocus();
  await userEvent.keyboard('{Enter}');
  const heading = await screen.findByRole('heading', { level: 2, name: 'Link suggestions' });
  await waitFor(() => expect(heading).toHaveFocus());
  expect(document.body).not.toHaveFocus();
});

it('[REQ-017] two records of one source can be confirmed for one client', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Europe to Contoso Demo' }));
  expect(await screen.findByText('No link suggestions')).toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/link-suggestions/s1/confirm', 'POST /api/admin/link-suggestions/s2/confirm']);
});

it('[REQ-017] rejecting a suggestion removes it from the list', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Reject link of Contoso Europe to Contoso Demo' }));
  expect(await screen.findByText(/The link for Contoso Europe is rejected/)).toBeInTheDocument();
  expect(screen.queryByText('Contoso Europe')).not.toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/link-suggestions/s2/reject']);
});

it.each([
  [409, 'Another Admin handled this suggestion already', 'Contoso Europe'],
  [404, 'This suggestion does not exist anymore', 'Contoso Europe'],
  [500, 'The change failed', 'Contoso Ltd'],
])('[REQ-017] a %i on a decision reloads the list, explains it and keeps the focus', async (status, text, focused) => {
  const { fetchMock } = fakeApi(['admin'], status);
  const lists = () => fetchMock.mock.calls.filter(([p]) => p === '/api/admin/link-suggestions').length;
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' }));
  expect(await screen.findByText(new RegExp(text))).toBeInTheDocument();
  expect(lists()).toBe(2);
  expect(screen.getByText('Contoso Ltd')).toBeInTheDocument();
  const button = screen.getByRole('button', { name: `Confirm link of ${focused} to Contoso Demo` });
  await waitFor(() => expect(button).toHaveFocus());
});

it('[REQ-017] shows an empty state when there is no suggestion', async () => {
  const api = fakeApi();
  const base = api.fetchMock.getMockImplementation()!;
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) =>
    p === '/api/admin/link-suggestions' ? Response.json([]) : base(p, i),
  );
  renderPage();
  expect(await screen.findByText('No link suggestions')).toBeInTheDocument();
});

it('[REQ-017] shows an error with Retry when the list fails to load', async () => {
  const api = fakeApi();
  const base = api.fetchMock.getMockImplementation()!;
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) =>
    p === '/api/admin/link-suggestions' ? new Response(null, { status: 500 }) : base(p, i),
  );
  renderPage();
  expect(await screen.findByText('Could not load the link suggestions.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it('[REQ-017] a non-Admin sees a notice and no admin request is made', async () => {
  const { fetchMock } = fakeApi(['management']);
  renderPage();
  expect(await screen.findByRole('heading', { level: 1, name: 'Only Admins can open this page.' })).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /sign in/i })).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.some(([p]) => String(p).startsWith('/api/admin'))).toBe(false);
});

it('[REQ-017] [REQ-076] shows the AIAD clients with their linked source records in a captioned table', async () => {
  fakeApi();
  const { container } = renderPage();
  const table = await screen.findByRole('table', { name: 'AIAD clients with their linked source records' });
  expect(within(table).getByText('Contoso Demo')).toBeInTheDocument();
  expect(within(table).getByText('Contoso Legacy')).toBeInTheDocument();
  expect(within(table).getByText('HubSpot')).toBeInTheDocument();
  await screen.findByRole('table', { name: 'Source records that no AIAD client links' });
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-017] lists the unlinked records with source, name and a Create client action', async () => {
  fakeApi();
  renderPage();
  const table = await screen.findByRole('table', { name: 'Source records that no AIAD client links' });
  expect(within(table).getByText('Adventure Demo Ltd')).toBeInTheDocument();
  expect(within(table).getByText('TeamOS')).toBeInTheDocument();
  expect(within(table).getByRole('button', { name: 'Create client from Tailspin Demo' })).toBeInTheDocument();
});

it('[REQ-017] creating a client moves the record to the clients table and shows a toast', async () => {
  const { calls } = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create client from Adventure Demo Ltd' }));
  expect(await screen.findByText('Client Adventure Demo Ltd is created and linked.')).toBeInTheDocument();
  const clients = screen.getByRole('table', { name: 'AIAD clients with their linked source records' });
  await waitFor(() => expect(within(clients).getAllByText('Adventure Demo Ltd').length).toBeGreaterThan(0));
  const unlinked = screen.getByRole('table', { name: 'Source records that no AIAD client links' });
  expect(within(unlinked).queryByText('Adventure Demo Ltd')).not.toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/registry/clients {"source":"hubspot","sourceId":"h-9"}']);
});

it('[REQ-076] after a create the focus moves to the next Create client button, then to the section heading', async () => {
  fakeApi();
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create client from Adventure Demo Ltd' }));
  const next = await screen.findByRole('button', { name: 'Create client from Tailspin Demo' });
  await waitFor(() => expect(next).toHaveFocus());
  await userEvent.keyboard('{Enter}');
  const heading = await screen.findByRole('heading', { level: 2, name: 'Unlinked source records' });
  await waitFor(() => expect(heading).toHaveFocus());
});

it.each([
  ['Already linked', 'Another Admin linked this record already'],
  ['Name taken', 'A client has this name already'],
])('[REQ-017] a 409 "%s" on create reloads both tables and explains it', async (title, text) => {
  const { fetchMock } = fakeApi(['admin'], 204, { status: 409, title });
  const loads = () => fetchMock.mock.calls.filter(([p]) => String(p).includes('/registry/clients')).length;
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create client from Adventure Demo Ltd' }));
  expect(await screen.findByText(new RegExp(text))).toBeInTheDocument();
  // Two loads at the start, one POST, two reloads.
  await waitFor(() => expect(loads()).toBe(5));
});

it('[REQ-017] a 500 on create keeps the row and says the change failed', async () => {
  fakeApi(['admin'], 204, { status: 500 });
  renderPage();
  const button = await screen.findByRole('button', { name: 'Create client from Adventure Demo Ltd' });
  await userEvent.click(button);
  expect(await screen.findByText(/The change failed/)).toBeInTheDocument();
  await waitFor(() => expect(button).toHaveFocus());
});

it.each([
  ['clients', '/api/admin/registry/clients', 'No AIAD clients yet', 'Could not load the AIAD clients.'],
  [
    'unlinked records',
    '/api/admin/registry/clients/unlinked-records',
    'No unlinked records',
    'Could not load the unlinked records.',
  ],
])('[REQ-017] the %s table has empty and error states', async (_name, url, empty, failed) => {
  for (const [body, expected] of [
    [Response.json([]), empty],
    [new Response(null, { status: 500 }), failed],
  ] as const) {
    const api = fakeApi();
    const base = api.fetchMock.getMockImplementation()!;
    api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) => (p === url ? body.clone() : base(p, i)));
    const { unmount } = renderPage();
    expect(await screen.findByText(expected)).toBeInTheDocument();
    unmount();
  }
});
