import { configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

// jsdom has no showModal and close; the real one moves the focus into the dialog.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, select, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

// After the dialog stub above: the warm-up opens the dialog once.
configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/admin/mapping/people', () => fakeApi(), async () => {
  await openFor(userEvent.setup(), 'Grace Example');
});

interface Options {
  roles?: string[];
  put?: number;
  listFails?: boolean;
}

function fakeApi(o: Options = {}) {
  const roles = o.roles ?? ['admin'];
  let people = [
    {
      id: 'p1',
      name: 'Grace Example',
      email: 'grace@example.test',
      sources: ['jira'],
    },
    { id: 'p2', name: 'Alan Sample', email: null, sources: [] },
  ];
  const puts: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T' },
          roles,
          tenants: [{ id: 't', name: 'T', roles }],
        });
      if (path === '/api/freshness') return Response.json([]);
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/admin/people/unmatched')
        return o.listFails ? new Response(null, { status: 500 }) : Response.json(people);
      if (path === '/api/admin/people/p1/identities' && init?.method === 'PUT') {
        puts.push(String(init.body));
        if (o.put) return Response.json({}, { status: o.put });
        people = people.filter((p) => p.id !== 'p1');
        return Response.json({ personId: 'p1', identities: 2 });
      }
      return new Response(null, { status: 404 });
    }),
  );
  return { puts };
}

function renderPage() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/mapping/people'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const openFor = async (user: ReturnType<typeof userEvent.setup>, name: string) => {
  await user.click(await screen.findByRole('button', { name: `Set identities for ${name}` }));
  return screen.findByRole('dialog');
};

it('[REQ-018] [REQ-076] the identities dialog opens with the focus on its heading', async () => {
  fakeApi();
  renderPage();
  const dialog = await openFor(userEvent.setup(), 'Grace Example');
  expect(within(dialog).getByRole('heading', { level: 2 })).toHaveFocus();
});

it('[REQ-018] [REQ-076] lists the unmatched people with their sources and has no axe violation', async () => {
  fakeApi();
  const { container } = renderPage();
  const table = await screen.findByRole('table', {
    name: 'People with an identity in fewer than two sources',
  });
  expect(within(table).getByText('Grace Example')).toBeInTheDocument();
  expect(within(table).getByText('grace@example.test')).toBeInTheDocument();
  expect(within(table).getByText('Jira')).toBeInTheDocument();
  expect(within(table).getByText('None')).toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-018] sets identities and the person leaves the unmatched list', async () => {
  const { puts } = fakeApi();
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.type(within(dialog).getByLabelText('Entra ID ID'), ' entra-1 ');
  await user.type(within(dialog).getByLabelText('MOCO ID'), 'moco-1');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  await waitFor(() => expect(screen.queryByText('Grace Example')).not.toBeInTheDocument());
  expect(JSON.parse(puts[0]!)).toEqual({
    identities: [
      { source: 'entra', externalId: 'entra-1' },
      { source: 'moco', externalId: 'moco-1' },
    ],
  });
  expect(await screen.findByText('The identities of Grace Example are saved.')).toBeInTheDocument();
  expect(screen.getByText('Alan Sample')).toBeInTheDocument();
  expect(screen.getByRole('heading', { level: 2, name: 'Unmatched people' })).toHaveFocus();
});

it('[REQ-018] asks for at least one ID and sends nothing', async () => {
  const { puts } = fakeApi();
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  expect(await within(dialog).findByText('Enter at least one ID.')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Entra ID ID')).toHaveFocus();
  expect(puts).toHaveLength(0);
});

it('[REQ-018] shows an inline error for an unknown ID (422) and keeps the dialog open', async () => {
  fakeApi({ put: 422 });
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.type(within(dialog).getByLabelText('Jira ID'), 'nope');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  expect(await within(dialog).findByText(/does not know one of these IDs/)).toBeInTheDocument();
  expect(dialog).toHaveAttribute('open');
});

it('[REQ-018] shows a stale message when the person is gone (404)', async () => {
  fakeApi({ put: 404 });
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.type(within(dialog).getByLabelText('Jira ID'), 'j-1');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  expect(await screen.findByText(/does not exist anymore/)).toBeInTheDocument();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('[REQ-018] shows the error state with a retry when the list fails', async () => {
  fakeApi({ listFails: true });
  renderPage();
  expect(await screen.findByText('Could not load the unmatched people.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it('[REQ-018] shows no screen to a non-Admin', async () => {
  fakeApi({ roles: ['viewer'] });
  renderPage();
  await waitFor(() => expect(screen.queryByRole('table')).not.toBeInTheDocument());
  expect(screen.queryByRole('button', { name: /Set identities/ })).not.toBeInTheDocument();
});

it('[REQ-018] warns that a save replaces the earlier links and shows the current sources', async () => {
  fakeApi();
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  expect(within(dialog).getByText(/replaces the earlier manual links of this person/)).toBeInTheDocument();
  expect(within(dialog).getByText(/Enter every ID again/)).toBeInTheDocument();
  expect(within(dialog).getByText('Sources linked now: Jira.')).toBeInTheDocument();
});

it('[REQ-018] shows a placeholder for a person without an email', async () => {
  fakeApi();
  renderPage();
  const table = await screen.findByRole('table');
  expect(within(table).getByText('No email')).toBeInTheDocument();
});

it('[REQ-018] rejects an ID of more than 200 characters and sends nothing', async () => {
  const { puts } = fakeApi();
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.click(within(dialog).getByLabelText('Jira ID'));
  await user.paste('x'.repeat(201));
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  expect(await within(dialog).findByText('Use at most 200 characters.')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Jira ID')).toHaveAttribute('aria-invalid', 'true');
  expect(puts).toHaveLength(0);
});

it('[REQ-018] shows a generic error for a failed save (500) without marking the fields invalid', async () => {
  fakeApi({ put: 500 });
  const user = userEvent.setup();
  renderPage();
  const dialog = await openFor(user, 'Grace Example');
  await user.type(within(dialog).getByLabelText('Jira ID'), 'j-1');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  expect(await within(dialog).findByText('The change failed. Try again.')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Jira ID')).not.toHaveAttribute('aria-invalid');
  expect(dialog).toHaveAttribute('open');
});

it('[REQ-076] the table header uses the Artifact style and the stale banner uses the Alert shape', async () => {
  fakeApi({ put: 404 });
  const user = userEvent.setup();
  renderPage();
  const table = await screen.findByRole('table', { name: 'People with an identity in fewer than two sources' });
  expect(within(table).getAllByRole('columnheader')[0]).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'text-text-muted');
  const dialog = await openFor(user, 'Grace Example');
  await user.type(within(dialog).getByLabelText('Jira ID'), 'j-1');
  await user.click(within(dialog).getByRole('button', { name: 'Save identities' }));
  const banner = (await screen.findByText(/does not exist anymore/)).closest('p');
  expect(banner).toHaveClass('rounded-lg', 'p-4', 'gap-3');
});
