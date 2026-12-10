import { configure, act, cleanup, fireEvent, render, screen, within, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/clients');

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const clients = (n: number) => Array.from({ length: n }, (_, i) => ({ id: `c${i + 1}`, name: `Client ${i + 1} GmbH` }));

function stub(list: () => Response | Promise<Response>, roles = ['management']) {
  const fetchMock = vi.fn(async (path: string) => {
    if (path === '/api/me')
      return Response.json({
        userId: 'u1',
        activeTenant: { id: 't', name: 'T' },
        roles,
        tenants: [{ id: 't', name: 'T', roles }],
      });
    if (path === '/api/freshness') return Response.json([]);
    if (path.startsWith('/api/clients/c1/360')) return new Response(null, { status: 500 });
    if (path.startsWith('/api/clients')) return list();
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

// The first render of the clients route loads its modules, which takes seconds on a busy machine. One warm-up
// render gives that cost its own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  stub(() => Response.json(clients(3)));
  renderAt('/clients');
  await screen.findByText('3 clients', {}, { timeout: 50_000 });
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

it('[REQ-030] lists the clients with a count and links each row to Client 360', async () => {
  stub(() => Response.json(clients(3)));
  const { container } = renderAt('/clients');
  expect(await screen.findByRole('heading', { level: 1, name: 'Clients' })).toBeInTheDocument();
  expect(await screen.findByText('3 clients')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Client 2 GmbH' })).toHaveAttribute('href', '/clients/c2');
  expect(screen.queryByRole('navigation', { name: 'Clients pagination' })).not.toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] a row opens Client 360', async () => {
  stub(() => Response.json(clients(2)));
  renderAt('/clients');
  await userEvent.click(await screen.findByRole('link', { name: 'Client 1 GmbH' }));
  expect(await screen.findByText('Could not load this client.')).toBeInTheDocument();
  const crumbs = screen.getByRole('navigation', { name: 'Breadcrumb' });
  expect(within(crumbs).getByRole('link', { name: 'Clients' })).toHaveAttribute('href', '/clients');
});

it('[REQ-030] search sends the text as q after a pause', async () => {
  const fetchMock = stub(() => Response.json(clients(1)));
  renderAt('/clients');
  await screen.findByText('1 client');
  await userEvent.type(screen.getByRole('searchbox', { name: 'Search clients' }), 'Acme');
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/clients?q=Acme', expect.anything()));
  expect(fetchMock.mock.calls.filter(([p]) => String(p).startsWith('/api/clients?q=')).length).toBe(1);
});

it('[REQ-030] paginates 25 per page', async () => {
  stub(() => Response.json(clients(30)));
  renderAt('/clients');
  await screen.findByText('30 clients');
  expect(screen.getAllByRole('row')).toHaveLength(26);
  expect(screen.getByText('1–25 of 30')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('26–30 of 30')).toBeInTheDocument();
  expect(screen.getAllByRole('row')).toHaveLength(6);
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled();
});

it('[REQ-030] the search pause does not send the user back to page 1 when the text did not change', async () => {
  const realTimeout = setTimeout;
  vi.useFakeTimers();
  stub(() => Response.json(clients(30)));
  renderAt('/clients');
  // The load gets at most 200 ms of fake time (1 ms per step, with a real pause between steps), under the 250 ms
  // pause, so the old mount timer cannot fire before the click. A slow machine adds real time, not fake time.
  for (let i = 0; i < 200 && !screen.queryByText('30 clients'); i++) {
    await act(() => vi.advanceTimersByTimeAsync(1));
    await act(() => new Promise<void>((done) => realTimeout(done, 10)));
  }
  expect(screen.getByText('30 clients')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('26–30 of 30')).toBeInTheDocument();
  // Run past the 250 ms search pause: its timer must not reset the page.
  await act(() => vi.advanceTimersByTimeAsync(300));
  expect(screen.getByText('26–30 of 30')).toBeInTheDocument();
});

it('[REQ-030] a new search returns the list to page 1', async () => {
  stub(() => Response.json(clients(30)));
  renderAt('/clients');
  await screen.findByText('30 clients');
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('26–30 of 30')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('searchbox', { name: 'Search clients' }));
  await userEvent.paste('Client');
  expect(await screen.findByText('1–25 of 30')).toBeInTheDocument();
});

it('[REQ-030] shows the empty state with no clients and a no-match state for a search', async () => {
  stub(() => Response.json([]));
  renderAt('/clients');
  expect(await screen.findByRole('heading', { name: 'No clients yet' })).toBeInTheDocument();
  await userEvent.type(screen.getByRole('searchbox', { name: 'Search clients' }), 'zzz');
  expect(await screen.findByRole('heading', { name: 'No client matches your search' })).toBeInTheDocument();
});

it('[REQ-030] the empty state link shows in the Admin empty state only, not for a search with no match', async () => {
  stub(() => Response.json([]), ['admin']);
  renderAt('/clients');
  expect(await screen.findByRole('link', { name: 'Open Data sources' })).toBeInTheDocument();
  await userEvent.type(screen.getByRole('searchbox', { name: 'Search clients' }), 'zzz');
  await screen.findByRole('heading', { name: 'No client matches your search' });
  expect(screen.queryByRole('link', { name: 'Open Data sources' })).not.toBeInTheDocument();
});

it('[REQ-076] shows an error state with a retry button', async () => {
  let fail = true;
  stub(() => (fail ? new Response(null, { status: 500 }) : Response.json(clients(1))));
  renderAt('/clients');
  expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load the clients.');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: /retry|try again/i }));
  expect(await screen.findByRole('link', { name: 'Client 1 GmbH' })).toBeInTheDocument();
});

it('[REQ-030] the sidebar shows Clients to Management and hides it from other roles', async () => {
  stub(() => Response.json([]));
  const view = renderAt('/');
  const nav = await screen.findByRole('navigation', { name: 'Main' });
  expect(await within(nav).findByRole('link', { name: 'Clients' })).toHaveAttribute('href', '/clients');
  view.unmount();
  stub(() => Response.json([]), ['employee']);
  renderAt('/');
  await screen.findByRole('button', { name: 'Account menu' });
  expect(within(screen.getByRole('navigation', { name: 'Main' })).queryByRole('link', { name: 'Clients' })).toBeNull();
});

it('[REQ-030] keeps the page in range when a refetch shrinks the list while the user is on page 2', async () => {
  let n = 30;
  stub(() => Response.json(clients(n)));
  renderAt('/clients');
  await screen.findByText('30 clients');
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('26–30 of 30')).toBeInTheDocument();
  n = 3;
  // A refetch without a new search, as on a window focus.
  window.dispatchEvent(new Event('visibilitychange'));
  expect(await screen.findByText('3 clients')).toBeInTheDocument();
  expect(screen.getAllByRole('row')).toHaveLength(4);
});

it('[REQ-030] the empty state tells an Admin to create clients from a data source, with a link to Data sources and no TeamOS sync', async () => {
  stub(() => Response.json([]), ['admin']);
  renderAt('/clients');
  const body = await screen.findByText('No clients exist yet. You create clients from a data source.');
  expect(body).toBeInTheDocument();
  expect(body.closest('div')?.querySelector('a')).toHaveAttribute('href', '/admin/data-sources');
  expect(screen.queryByText(/TeamOS|sync/i)).toBeNull();
});

it('[REQ-030] the empty state tells a non-Admin that an Admin creates the clients, with no link', async () => {
  stub(() => Response.json([]), ['management']);
  renderAt('/clients');
  const body = await screen.findByText('No clients exist yet. An Admin creates the clients from the data sources.');
  expect(body.closest('div')?.querySelector('a')).toBeNull();
  expect(screen.queryByText(/TeamOS|sync/i)).toBeNull();
});
