import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';

afterEach(() => vi.unstubAllGlobals());

const none = { status: 'no_linked_record' };
const full = {
  clientId: 'c1',
  name: 'Acme Test GmbH',
  links: [
    { source: 'moco', sourceId: 'm-1', name: 'Acme MOCO' },
    { source: 'teamos', sourceId: 't-1', name: null },
  ],
  hours: {
    status: 'ok',
    total: 12.5,
    persons: [{ personId: 'p1', name: 'Ada Example', hours: 12.5 }],
  },
  deals: {
    status: 'ok',
    deals: [
      {
        id: 'd1',
        name: 'Renewal',
        stage: 'Proposal',
        amount: 5000,
        currency: 'EUR',
        closeDate: '2026-12-31',
      },
    ],
  },
  delivery: {
    status: 'ok',
    projects: [
      {
        projectId: 'j1',
        name: 'Portal',
        openIssues: 9,
        overdueIssues: 2,
        overdueShare: 0.22,
        sprintCompletion: null,
        openBugs: 3,
      },
    ],
  },
  teamos: {
    status: 'ok',
    pages: [
      {
        title: 'Client handbook',
        url: 'https://teamos.example/p/1',
        lastEditedAt: '2026-11-20T10:00:00Z',
      },
    ],
  },
};

const jiraOn = [{ source: 'jira', lastSuccessAt: null, status: 'ok', message: '' }];

function open(body: unknown, status = 200, freshness: unknown = jiraOn) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path === '/api/freshness') return freshness ? Response.json(freshness) : new Response(null, { status: 500 });
      if (path === '/api/clients/c1/360') return Response.json(body, { status });
      return new Response(null, { status: 404 });
    }),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/clients/c1'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

it('[REQ-030] [REQ-076] a fully linked client shows every section and source links, and passes axe', async () => {
  const { container } = open(full);
  expect(await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' })).toBeInTheDocument();
  expect(
    await screen.findByRole('img', { name: 'Bar chart: Hours per person chart' }, { timeout: 5000 }),
  ).toBeInTheDocument();
  expect(await screen.findByRole('list', { name: 'Linked sources' })).toHaveTextContent('Jira: linked');
  expect(screen.getAllByText('Delivery health').length).toBeGreaterThan(0);
  expect(screen.getByText('Renewal')).toBeInTheDocument();
  expect(screen.getByText('Portal')).toBeInTheDocument();
  expect(screen.getByText('22%')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Open Client handbook in TeamOS' })).toHaveAttribute(
    'href',
    'https://teamos.example/p/1',
  );
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] [REQ-076] a section without a linked record says "no linked record"', async () => {
  const { container } = open({
    ...full,
    hours: none,
    deals: none,
    delivery: none,
    teamos: none,
    links: [],
  });
  expect(await screen.findByRole('list', { name: 'Linked sources' })).toHaveTextContent('Jira: no linked record');
  for (const title of [
    'Hours per person (MOCO)',
    'Open deals (HubSpot)',
    'Jira delivery health',
    'TeamOS client page',
  ]) {
    const section = screen.getByRole('region', { name: title });
    expect(within(section).getByText('No linked record')).toBeInTheDocument();
  }
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-030] an unknown client shows a clear message', async () => {
  open({ title: 'Not found' }, 404);
  expect(await screen.findByRole('alert')).toHaveTextContent('This client does not exist.');
});

it('[REQ-030] a server error shows the load failure message with a retry', async () => {
  open({}, 500);
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not load this client');
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it('[REQ-030] without an enabled Jira connector the page hides every Jira part and shows 3 stat cards', async () => {
  open(full, 200, [{ source: 'moco', lastSuccessAt: null, status: 'ok', message: '' }]);
  await screen.findByRole('heading', { level: 1, name: 'Acme Test GmbH' });
  await screen.findByRole('region', { name: 'Open deals (HubSpot)' });
  expect(screen.queryByText(/Jira/)).not.toBeInTheDocument();
  expect(screen.queryByText('Delivery health')).not.toBeInTheDocument();
  expect(screen.getAllByText(/^(Hours|Open deals|Linked records)$/)).toHaveLength(3);
});

it('[REQ-030] a failed freshness call hides the Jira parts too', async () => {
  open(full, 200, null);
  await screen.findByRole('region', { name: 'Open deals (HubSpot)' });
  expect(screen.queryByText(/Jira/)).not.toBeInTheDocument();
});

it('[REQ-030] a 422 for the client id shows the not-found message', async () => {
  open({}, 422);
  expect(await screen.findByRole('alert')).toHaveTextContent('This client does not exist.');
});

it('[REQ-030] a TeamOS page with a non-http URL shows the plain title, not a link', async () => {
  open({
    ...full,
    teamos: {
      status: 'ok',
      pages: [{ title: 'Bad page', url: 'javascript:alert(1)', lastEditedAt: null }],
    },
  });
  expect(await screen.findByText('Bad page')).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /Bad page/ })).not.toBeInTheDocument();
});
