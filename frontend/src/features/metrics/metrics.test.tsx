import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { makeRouter } from '@/router';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/metrics');

const METRICS = [
  { key: 'hours', title: 'Hours', source: 'moco', definitionText: 'All hours that people logged in MOCO.' },
  { key: 'pipeline', title: 'Deals', source: 'hubspot', definitionText: 'The number of all HubSpot deals.' },
  { key: 'delivery_health', title: 'Delivery health', source: 'jira', definitionText: 'Three figures for each Jira project.' },
];

function stubApi(options: { listStatus?: number; metrics?: unknown[] } = {}) {
  const calls: { path: string; method: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      calls.push({ path, method: init.method ?? 'GET' });
      const reply = (body: unknown, status = 200) => ({ ok: status < 400, status, json: async () => body });
      if (path === '/api/me') {
        return reply({
          userId: '00000000-0000-4000-8000-000000000001',
          activeTenant: { id: 't1', name: 'Tenant One' },
          roles: ['management', 'admin'],
          tenants: [{ id: 't1', name: 'Tenant One', roles: ['management', 'admin'] }],
        });
      }
      if (path === '/api/auth/csrf') return reply({ token: 'tok' });
      if (path === '/api/metrics') return reply(options.metrics ?? METRICS, options.listStatus ?? 200);
      return reply([]);
    }),
  );
  return calls;
}

function open() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }))} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('metrics screen', () => {
  it('[REQ-020] lists each metric with its source and its definition', async () => {
    stubApi();
    open();
    const table = await screen.findByRole('table', { name: 'Metrics' });
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows.map((r) => r.textContent)).toEqual([
      'HoursMOCOAll hours that people logged in MOCO.',
      'DealsHubSpotThe number of all HubSpot deals.',
      'Delivery healthJiraThree figures for each Jira project.',
    ]);
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Metric', 'Source', 'Definition']);
  });

  it('[REQ-020] has no draft, no approval and no control that changes a definition', async () => {
    const calls = stubApi();
    open();
    const main = await screen.findByRole('main');
    await within(main).findByRole('table');
    expect(within(main).queryByRole('button')).not.toBeInTheDocument();
    expect(within(main).queryByRole('textbox')).not.toBeInTheDocument();
    expect(main).not.toHaveTextContent(/draft|approv|version/i);
    expect(calls.filter((c) => c.path.startsWith('/api/metrics')).map((c) => `${c.method} ${c.path}`)).toEqual([
      'GET /api/metrics',
    ]);
  });

  it('[REQ-020] shows the name of an unknown source as the server sends it', async () => {
    stubApi({ metrics: [{ key: 'x', title: 'Synthetic', source: 'other', definitionText: 'Text.' }] });
    open();
    expect(await screen.findByRole('row', { name: 'Synthetic other Text.' })).toBeInTheDocument();
  });

  it('[REQ-020] shows a message when the list is empty', async () => {
    stubApi({ metrics: [] });
    open();
    expect(await screen.findByText('There are no metrics.')).toBeInTheDocument();
  });

  it('[REQ-020] shows the role message when the list answers 403', async () => {
    stubApi({ listStatus: 403 });
    open();
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Your role does not allow this action.');
  });

  it('[REQ-020] shows the load-failed message when the list answers 500', async () => {
    stubApi({ listStatus: 500 });
    open();
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load the metrics.');
  });

  it('[REQ-076] has no axe violations', async () => {
    stubApi();
    const view = open();
    await screen.findByRole('table', { name: 'Metrics' });
    const results = await axe(view.container, { rules: { region: { enabled: false } } });
    expect(results.violations).toEqual([]);
  });
});
