import { cleanup, configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

// A dialog test chains many waits (open, close, focus). Each wait gets 5 s instead of 1 s on a busy machine; a
// wait that never becomes true still fails, so this hides no race. It does not change any test timeout.
configure({ asyncUtilTimeout: 5000 });

// jsdom has no showModal and close; the real one moves the focus into the dialog.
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

const suggestion = (id: string, entityType: string, record: string, confidence: number, reason: string) => ({
  id,
  entityType,
  aiadRecord: { id: 'c1', name: 'Contoso Demo' },
  sourceRecord: { source: 'hubspot', sourceId: `h-${id}`, name: record },
  confidence,
  reason,
});

interface WriteStatus {
  rename?: number;
  remove?: number;
  link?: number;
  linkTitle?: string;
  linkDelayed?: Promise<void>;
}

function fakeApi(
  roles = ['admin'],
  decideStatus = 204,
  create: { status: number; title?: string } = { status: 201 },
  write: WriteStatus = {},
) {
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
    const linkPath = /^\/api\/admin\/registry\/clients\/(c\d)\/links$/.exec(path);
    if (linkPath && init?.method === 'POST') {
      calls.push(`POST ${path} ${String(init.body)}`);
      await write.linkDelayed;
      const status = write.link ?? 201;
      const { sourceId } = JSON.parse(String(init.body)) as { sourceId: string };
      const record = unlinked.find((u) => u.sourceId === sourceId)!;
      // A 409 or a 404 for the record means that the record is not unlinked anymore.
      if (status === 201 || status === 409 || write.linkTitle === 'Source record not found')
        unlinked = unlinked.filter((u) => u !== record);
      if (status === 201) clients = clients.map((c) => (c.id === linkPath[1] ? { ...c, links: [...c.links, record] } : c));
      if (status === 404 && !write.linkTitle) clients = clients.filter((c) => c.id !== linkPath[1]);
      if (status !== 201) return Response.json({ title: write.linkTitle ?? 'Error' }, { status });
      return Response.json({}, { status });
    }
    const one = /^\/api\/admin\/registry\/clients\/(c\d)$/.exec(path);
    if (one && init?.method === 'PATCH') {
      calls.push(`PATCH ${path} ${String(init.body)}`);
      const status = write.rename ?? 204;
      if (status !== 204) return Response.json({ title: status === 409 ? 'Name taken' : 'Error' }, { status });
      const { name } = JSON.parse(String(init.body)) as { name: string };
      clients = clients.map((c) => (c.id === one[1] ? { ...c, name } : c));
      return new Response(null, { status });
    }
    if (one && init?.method === 'DELETE') {
      calls.push(`DELETE ${path}`);
      const status = write.remove ?? 204;
      if (status === 204 || status === 404) {
        const gone = clients.find((c) => c.id === one[1]);
        clients = clients.filter((c) => c.id !== one[1]);
        unlinked = [...unlinked, ...(gone?.links ?? [])];
      }
      return new Response(null, { status });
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

// The first render of the mapping route loads its modules, which takes seconds on a busy machine. One warm-up
// render gives that cost its own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  fakeApi();
  renderPage();
  await screen.findByRole('table', { name: 'Suggested links between source records and AIAD clients' }, { timeout: 50_000 });
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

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

const unlinkedSection = () =>
  screen.getByRole('heading', { level: 2, name: 'Unlinked source records' }).closest('section')!;

it.each([
  ['Already linked', 'Another Admin linked this record already'],
  ['Name taken', 'A client has this name already'],
])('[REQ-017] a 409 "%s" on create reloads both tables and explains it in the unlinked section', async (title, text) => {
  const { fetchMock } = fakeApi(['admin'], 204, { status: 409, title });
  const loads = () => fetchMock.mock.calls.filter(([p]) => String(p).includes('/registry/clients')).length;
  renderPage();
  await userEvent.click(await screen.findByRole('button', { name: 'Create client from Adventure Demo Ltd' }));
  expect(await within(unlinkedSection()).findByRole('alert')).toHaveTextContent(new RegExp(text));
  // Two loads at the start, one POST, two reloads.
  await waitFor(() => expect(loads()).toBe(5));
});

describe('failed Create client', () => {
  const create = 'Create client from Adventure Demo Ltd';

  it('[REQ-017] [REQ-076] "Name taken" keeps the focus on the Create client button and shows the message in the unlinked section', async () => {
    fakeApi(['admin'], 204, { status: 409, title: 'Name taken' });
    renderPage();
    const button = await screen.findByRole('button', { name: create });
    button.focus();
    await userEvent.keyboard('{Enter}');
    expect(await within(unlinkedSection()).findByRole('alert')).toHaveTextContent('A client has this name already');
    await waitFor(() => expect(screen.getByRole('button', { name: create })).toHaveFocus());
  });

  it('[REQ-076] a 404 says the record is gone and moves the focus to the next row', async () => {
    fakeApi(['admin'], 204, { status: 404, title: 'Error' });
    renderPage();
    await userEvent.click(await screen.findByRole('button', { name: create }));
    expect(await within(unlinkedSection()).findByRole('alert')).toHaveTextContent(
      'This record does not exist anymore.',
    );
    await waitFor(() => expect(screen.getByRole('button', { name: 'Create client from Tailspin Demo' })).toHaveFocus());
  });

  it('[REQ-076] a 422 keeps the focus on the button and shows the 422 text', async () => {
    fakeApi(['admin'], 204, { status: 422, title: 'Error' });
    renderPage();
    await userEvent.click(await screen.findByRole('button', { name: create }));
    expect(await within(unlinkedSection()).findByRole('alert')).toHaveTextContent(
      'AIAD cannot create a client from this record.',
    );
    await waitFor(() => expect(screen.getByRole('button', { name: create })).toHaveFocus());
  });

  it('[REQ-017] [REQ-076] a 500 keeps the row, the focus and says the change failed in the unlinked section', async () => {
    fakeApi(['admin'], 204, { status: 500 });
    renderPage();
    await userEvent.click(await screen.findByRole('button', { name: create }));
    expect(await within(unlinkedSection()).findByRole('alert')).toHaveTextContent('The change failed. Try again.');
    await waitFor(() => expect(screen.getByRole('button', { name: create })).toHaveFocus());
  });

  it('[REQ-017] a confirmed suggestion loads the clients table again', async () => {
    const { fetchMock } = fakeApi();
    const loads = () =>
      fetchMock.mock.calls.filter(([p, i]) => p === '/api/admin/registry/clients' && i?.method === 'GET').length;
    renderPage();
    await screen.findByRole('table', { name: 'AIAD clients with their linked source records' });
    const before = loads();
    await userEvent.click(await screen.findByRole('button', { name: 'Confirm link of Contoso Ltd to Contoso Demo' }));
    await waitFor(() => expect(loads()).toBeGreaterThan(before));
  });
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

const openDialog = async (button: string) => {
  await userEvent.click(await screen.findByRole('button', { name: button }));
  return screen.findByRole('dialog');
};

it('[REQ-076] the rename dialog opens with the focus on the name field, the delete and link dialogs on the heading', async () => {
  fakeApi();
  renderPage();
  const rename = await openDialog('Rename Contoso Demo');
  expect(within(rename).getByLabelText('Client name')).toHaveFocus();
  await userEvent.click(within(rename).getAllByRole('button', { name: 'Cancel' }).at(-1)!);
  const remove = await openDialog('Delete Contoso Demo');
  expect(within(remove).getByRole('heading', { level: 2 })).toHaveFocus();
  await userEvent.click(within(remove).getAllByRole('button', { name: 'Cancel' }).at(-1)!);
  const link = await openDialog('Link to a client for Tailspin Demo');
  expect(within(link).getByRole('heading', { level: 2 })).toHaveFocus();
});

it('[REQ-017] renaming a client updates the table, closes the dialog and shows a toast', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  const field = within(dialog).getByLabelText('Client name');
  expect(field).toHaveValue('Contoso Demo');
  await userEvent.clear(field);
  await userEvent.type(field, '  Fabrikam Demo  ');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  expect(await screen.findByText('The client is renamed to Fabrikam Demo.')).toBeInTheDocument();
  const table = screen.getByRole('table', {
    name: 'AIAD clients with their linked source records',
  });
  await waitFor(() => expect(within(table).getByText('Fabrikam Demo')).toBeInTheDocument());
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(calls).toEqual(['PATCH /api/admin/registry/clients/c1 {"name":"Fabrikam Demo"}']);
  await waitFor(() => expect(screen.getByRole('button', { name: 'Rename Fabrikam Demo' })).toHaveFocus());
});

it('[REQ-017] [REQ-076] an empty or long name shows a field error, keeps the dialog open and sends no request', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  const field = within(dialog).getByLabelText('Client name');
  await userEvent.clear(field);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  expect(await within(dialog).findByText('Enter a name.')).toBeInTheDocument();
  expect(field).toHaveAttribute('aria-invalid', 'true');
  expect(field).toHaveAccessibleDescription('Enter a name.');
  expect(field).toHaveFocus();
  // One paste re-renders the form once; typing 201 characters re-renders it on every key and is slow on a busy machine.
  await userEvent.click(field);
  await userEvent.paste('x'.repeat(201));
  await userEvent.keyboard('{Enter}');
  expect(await within(dialog).findByText('Use at most 200 characters.')).toBeInTheDocument();
  expect(calls).toEqual([]);
});

it('[REQ-017] [REQ-076] a 409 "Name taken" on rename shows a field error, keeps the dialog open and focuses the field', async () => {
  fakeApi(['admin'], 204, { status: 201 }, { rename: 409 });
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  await userEvent.type(within(dialog).getByLabelText('Client name'), ' 2');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  expect(await within(dialog).findByText(/An AIAD client has this name already/)).toBeInTheDocument();
  expect(dialog).toBeVisible();
  await waitFor(() => expect(within(dialog).getByLabelText('Client name')).toHaveFocus());
});

it.each([[500], [403]])(
  '[REQ-017] [REQ-076] a %i on rename shows an alert of the dialog and no field error',
  async (status) => {
    fakeApi(['admin'], 204, { status: 201 }, { rename: status });
    renderPage();
    const dialog = await openDialog('Rename Contoso Demo');
    const field = within(dialog).getByLabelText('Client name');
    const save = within(dialog).getByRole('button', { name: 'Save name' });
    await userEvent.click(save);
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('The change failed. Try again.');
    await waitFor(() => expect(save).toHaveFocus());
    expect(dialog).toBeVisible();
    expect(field).not.toHaveAttribute('aria-invalid');
    expect(field).not.toHaveAttribute('aria-describedby');
    expect(field).not.toHaveClass('border-error');
  },
);

it('[REQ-017] [REQ-076] a 422 on rename shows a field error, keeps the dialog open and focuses the field', async () => {
  fakeApi(['admin'], 204, { status: 201 }, { rename: 422 });
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  const field = within(dialog).getByLabelText('Client name');
  await userEvent.type(field, ' 2');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  expect(await within(dialog).findByText('Enter a name.')).toBeInTheDocument();
  expect(field).toHaveAttribute('aria-invalid', 'true');
  expect(field).toHaveClass('border-error');
  await waitFor(() => expect(field).toHaveFocus());
});

it('[REQ-017] the name length counts code points: 200 with an emoji is sent, 201 is refused', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  const field = within(dialog).getByLabelText('Client name');
  // 199 letters and one emoji: 200 code points, 201 UTF-16 code units.
  const fits = 'x'.repeat(199) + '\u{1F600}';
  await userEvent.clear(field);
  await userEvent.click(field);
  await userEvent.paste(fits + 'y');
  await userEvent.keyboard('{Enter}');
  expect(await within(dialog).findByText('Use at most 200 characters.')).toBeInTheDocument();
  expect(calls).toEqual([]);
  await userEvent.clear(field);
  await userEvent.click(field);
  await userEvent.paste(fits);
  await userEvent.keyboard('{Enter}');
  await waitFor(() => expect(calls).toEqual([`PATCH /api/admin/registry/clients/c1 ${JSON.stringify({ name: fits })}`]));
});

it('[REQ-017] [REQ-076] Cancel and Escape close the rename dialog, change nothing and return the focus to Rename', async () => {
  const { calls } = fakeApi();
  renderPage();
  const trigger = await screen.findByRole('button', {
    name: 'Rename Contoso Demo',
  });
  await openDialog('Rename Contoso Demo');
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
  await openDialog('Rename Contoso Demo');
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());
  expect(calls).toEqual([]);
});

it('[REQ-017] the delete dialog says what the delete removes, and Cancel changes nothing', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Delete Contoso Demo');
  expect(within(dialog).getByText(/Its source records show as unlinked again/)).toBeInTheDocument();
  expect(within(dialog).getByText(/pending suggestions are removed/)).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(screen.getByRole('button', { name: 'Delete Contoso Demo' })).toBeInTheDocument();
  expect(calls).toEqual([]);
});

it('[REQ-017] [REQ-076] deleting a client removes it, unlinks its records, shows a toast and moves the focus to the table heading', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Delete Contoso Demo');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete' }));
  expect(await screen.findByText('Contoso Demo is deleted.')).toBeInTheDocument();
  expect(calls).toEqual(['DELETE /api/admin/registry/clients/c1']);
  expect(await screen.findByText('No AIAD clients yet')).toBeInTheDocument();
  const unlinked = screen.getByRole('table', {
    name: 'Source records that no AIAD client links',
  });
  expect(within(unlinked).getByText('Contoso Legacy')).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole('heading', { level: 2, name: 'AIAD clients' })).toHaveFocus());
});

it.each([
  ['rename', 'Rename Contoso Demo', 'Save name', { rename: 404 }],
  ['delete', 'Delete Contoso Demo', 'Delete', { remove: 404 }],
])(
  '[REQ-017] a 404 on %s closes the dialog, reloads the tables and says the client is gone',
  async (_k, open, confirm, write) => {
    const { fetchMock } = fakeApi(['admin'], 204, { status: 201 }, write);
    const loads = () => fetchMock.mock.calls.filter(([p]) => p === '/api/admin/registry/clients').length;
    renderPage();
    const dialog = await openDialog(open);
    await userEvent.click(within(dialog).getByRole('button', { name: confirm }));
    expect(
      await screen.findByText('This client does not exist anymore. The lists are up to date now.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    await waitFor(() => expect(loads()).toBeGreaterThanOrEqual(2));
    await waitFor(() => expect(screen.getByRole('heading', { level: 2, name: 'AIAD clients' })).toHaveFocus());
  },
);

it('[REQ-017] [REQ-076] a 500 on delete shows an inline error, keeps the dialog open and puts the focus on Delete', async () => {
  fakeApi(['admin'], 204, { status: 201 }, { remove: 500 });
  renderPage();
  const dialog = await openDialog('Delete Contoso Demo');
  const confirm = within(dialog).getByRole('button', { name: 'Delete' });
  await userEvent.click(confirm);
  expect(await within(dialog).findByText('The change failed. Try again.')).toBeInTheDocument();
  await waitFor(() => expect(confirm).toHaveFocus());
});

it('[REQ-076] the rename and delete dialogs have no axe violation', async () => {
  fakeApi();
  renderPage();
  for (const open of ['Rename Contoso Demo', 'Delete Contoso Demo']) {
    const dialog = await openDialog(open);
    expect((await axe(dialog)).violations).toEqual([]);
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  }
});

it('[REQ-076] a second submit of the same invalid name moves the focus to the field again', async () => {
  fakeApi();
  renderPage();
  const dialog = await openDialog('Rename Contoso Demo');
  const field = within(dialog).getByLabelText('Client name');
  await userEvent.clear(field);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  await waitFor(() => expect(field).toHaveFocus());
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save name' }));
  await waitFor(() => expect(field).toHaveFocus());
  expect(field).toHaveClass('border-error');
});

it.each([
  ['rename', 'Rename Contoso Demo', 'Save name', 'PATCH'],
  ['delete', 'Delete Contoso Demo', 'Delete', 'DELETE'],
])('[REQ-017] Cancel and Escape do nothing while the %s request runs', async (_k, open, confirm, method) => {
  const api = fakeApi();
  const base = api.fetchMock.getMockImplementation()!;
  let release = () => {};
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) => {
    if (i?.method !== method) return base(p, i);
    await new Promise<void>((resolve) => (release = resolve));
    return base(p, i);
  });
  renderPage();
  const dialog = await openDialog(open);
  await userEvent.click(within(dialog).getByRole('button', { name: confirm }));
  const cancel = within(dialog).getByRole('button', { name: 'Cancel' });
  await waitFor(() => expect(cancel).toHaveAttribute('aria-disabled', 'true'));
  await userEvent.click(cancel);
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  release();
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

const chooseClient = async (dialog: HTMLElement, name: string) => {
  await userEvent.selectOptions(within(dialog).getByLabelText('AIAD client'), name);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
};

it('[REQ-017] linking a record adds the link to the client, drops the record, shows a toast and keeps the focus', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  expect(dialog).toContainElement(document.activeElement as HTMLElement);
  await chooseClient(dialog, 'Contoso Demo');
  expect(await screen.findByText('Adventure Demo Ltd is linked to Contoso Demo.')).toBeInTheDocument();
  const unlinked = screen.getByRole('table', { name: 'Source records that no AIAD client links' });
  await waitFor(() => expect(within(unlinked).queryByText('Adventure Demo Ltd')).not.toBeInTheDocument());
  const clients = screen.getByRole('table', { name: 'AIAD clients with their linked source records' });
  // The client holds the record of the same source twice.
  expect(within(clients).getByText('Contoso Legacy')).toBeInTheDocument();
  expect(within(clients).getByText('Adventure Demo Ltd')).toBeInTheDocument();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(calls).toEqual(['POST /api/admin/registry/clients/c1/links {"source":"hubspot","sourceId":"h-9"}']);
  const heading = screen.getByRole('heading', { level: 2, name: 'Unlinked source records' });
  await waitFor(() => expect(heading).toHaveFocus());
});

it('[REQ-017] [REQ-076] the client select lists the clients by name and the dialog passes axe', async () => {
  const api = fakeApi();
  const base = api.fetchMock.getMockImplementation()!;
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) =>
    p === '/api/admin/registry/clients' && i?.method === 'GET'
      ? Response.json([
          { id: 'c2', name: 'Zeta Demo', links: [] },
          { id: 'c1', name: 'Alpha Demo', links: [] },
        ])
      : base(p, i),
  );
  renderPage();
  const dialog = await openDialog('Link to a client for Tailspin Demo');
  const options = within(dialog)
    .getAllByRole('option')
    .map((o) => o.textContent);
  expect(options).toEqual(['Choose a client', 'Alpha Demo', 'Zeta Demo']);
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-017] [REQ-076] Link without a client shows a field error, focuses the select and sends no request', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  const select = within(dialog).getByLabelText('AIAD client');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Link' }));
  expect(within(dialog).getByText('Choose a client.')).toBeInTheDocument();
  expect(select).toHaveAttribute('aria-invalid', 'true');
  expect(select).toHaveAttribute('aria-describedby', 'link-client-error');
  expect(select).toHaveClass('border-error');
  expect(select).toHaveFocus();
  expect(calls).toEqual([]);
});

it('[REQ-076] Cancel closes the link dialog and gives the focus back to its button', async () => {
  const { calls } = fakeApi();
  renderPage();
  const dialog = await openDialog('Link to a client for Tailspin Demo');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Link to a client for Tailspin Demo' })).toHaveFocus();
  expect(calls).toEqual([]);
});

it('[REQ-017] Cancel and Escape do nothing while the link request runs', async () => {
  let release!: () => void;
  fakeApi(['admin'], 204, { status: 201 }, { linkDelayed: new Promise((r) => (release = r)) });
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  await chooseClient(dialog, 'Contoso Demo');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  release();
  expect(await screen.findByText('Adventure Demo Ltd is linked to Contoso Demo.')).toBeInTheDocument();
});

it.each([
  [409, 'Already linked', 'Another Admin linked this record already'],
  [404, 'Source record not found', 'This source record does not exist anymore'],
  [404, undefined, 'This client does not exist anymore'],
])('[REQ-017] a %i "%s" on link reloads both tables, closes the dialog and explains it', async (status, title, text) => {
  const { fetchMock } = fakeApi(['admin'], 204, { status: 201 }, { link: status, linkTitle: title });
  const loads = () => fetchMock.mock.calls.filter(([p]) => String(p).includes('/registry/clients')).length;
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  await chooseClient(dialog, 'Contoso Demo');
  expect(await screen.findByText(new RegExp(text))).toBeInTheDocument();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  // Two loads at the start, one POST, two reloads.
  await waitFor(() => expect(loads()).toBe(5));
  const heading = screen.getByRole('heading', { level: 2, name: 'Unlinked source records' });
  await waitFor(() => expect(heading).toHaveFocus());
});

it.each([
  [422, 'AIAD cannot link this record', 5],
  // A 403 on a write retries once with a new CSRF token.
  [403, 'The change failed', 6],
  [500, 'The change failed', 5],
])('[REQ-017] a %i on link keeps the dialog open with an inline message and reloads the tables', async (status, text, requests) => {
  const { fetchMock } = fakeApi(['admin'], 204, { status: 201 }, { link: status });
  const loads = () => fetchMock.mock.calls.filter(([p]) => String(p).includes('/registry/clients')).length;
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  await chooseClient(dialog, 'Contoso Demo');
  expect(await within(dialog).findByText(new RegExp(text))).toBeInTheDocument();
  await waitFor(() => expect(loads()).toBe(requests));
  // A 422 moves the focus to the field, any other error to the Link button.
  const submit = within(dialog).getByRole('button', { name: 'Link' });
  await waitFor(() => expect(status === 422 ? within(dialog).getByLabelText('AIAD client') : submit).toHaveFocus());
  // Only a 422 is an error of the field.
  const select = within(dialog).getByLabelText('AIAD client');
  if (status === 422) expect(select).toHaveAttribute('aria-invalid', 'true');
  else expect(select).not.toHaveAttribute('aria-invalid');
});

it('[REQ-017] [REQ-076] the link dialog stays open and shows the error when the POST and the reload both fail', async () => {
  const api = fakeApi(['admin'], 204, { status: 201 }, { link: 500 });
  const base = api.fetchMock.getMockImplementation()!;
  let posted = false;
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) => {
    if (i?.method === 'POST' && p.endsWith('/links')) posted = true;
    // The reload that follows the failed POST fails too.
    if (posted && p === '/api/admin/registry/clients' && i?.method === 'GET') return new Response(null, { status: 500 });
    return base(p, i);
  });
  renderPage();
  const dialog = await openDialog('Link to a client for Adventure Demo Ltd');
  await chooseClient(dialog, 'Contoso Demo');
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('The change failed. Try again.');
  expect(await screen.findByText('Could not load the AIAD clients.')).toBeInTheDocument();
  expect(screen.getByRole('dialog')).toBe(dialog);
  expect(within(dialog).getByLabelText('AIAD client')).not.toHaveAttribute('aria-invalid');
});

it('[REQ-017] [REQ-076] without an AIAD client the Link to a client buttons are disabled and a hint says to create one', async () => {
  const api = fakeApi();
  const base = api.fetchMock.getMockImplementation()!;
  api.fetchMock.mockImplementation(async (p: string, i?: RequestInit) =>
    p === '/api/admin/registry/clients' && i?.method === 'GET' ? Response.json([]) : base(p, i),
  );
  renderPage();
  const button = await screen.findByRole('button', { name: 'Link to a client for Adventure Demo Ltd' });
  await waitFor(() => expect(button).toBeDisabled());
  expect(button).toHaveAccessibleDescription('Create a client first. Then you can link a record to it.');
  expect(screen.getByRole('button', { name: 'Create client from Adventure Demo Ltd' })).toBeEnabled();
});
