import userEvent from '@testing-library/user-event';
import { configure, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/dashboards');

const dashboard = {
  id: 'd1',
  title: 'Delivery',
  kind: 'own',
  editable: true,
  widgets: [
    {
      id: 'w1',
      x: 0,
      y: 0,
      createdBy: 'u1',
      spec: { spec_version: 1, type: 'kpi', title: 'Hours billed', query: { metric: 'hours' } },
    },
  ],
};
const records = {
  columns: [
    { name: 'hours', type: 'number' },
    { name: 'client_id', type: 'uuid' },
  ],
  rows: [[7.5, '11111111-1111-4111-8111-111111111111']],
  truncated: false,
  rowLimit: 500,
  filterNotes: ['filter_not_applicable:client'],
};

const fetchMock = vi.fn();
beforeEach(() => {
  setCsrfToken('test-token');
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (path: string) => {
    if (path === '/api/me')
      return Response.json({
        userId: 'u1',
        activeTenant: { id: 't', name: 'T', roles: ['management'] },
        roles: ['management'],
        tenants: [],
      });
    if (path === '/api/dashboards/d1') return Response.json(dashboard);
    if (path === '/api/query')
      return Response.json({
        results: [{ widgetId: 'w1', columns: [{ name: 'hours' }], rows: [[42]], filterNotes: [], freshness: [] }],
      });
    if (path === '/api/query/drilldown') return Response.json(records);
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

it('[REQ-028] a KPI selection on the dashboard opens the panel and sends the current global filters', async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/d1'] }))} />
    </QueryClientProvider>,
  );
  await screen.findByText('42');
  await userEvent.click(screen.getByRole('button', { name: '90 days' }));
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await userEvent.click(await screen.findByRole('button', { name: /Show records for hours/ }));
  const panel = await screen.findByRole('dialog', { name: 'Records: Hours billed' });
  expect(await within(panel).findByText('7.5')).toBeInTheDocument();
  // The same note as on the widget: the client filter does not apply to these records.
  expect(within(panel).getByText('Filter does not apply')).toBeInTheDocument();
  const call = fetchMock.mock.calls.filter((c) => c[0] === '/api/query/drilldown').at(-1)!;
  const body = JSON.parse(call[1].body);
  expect(body.query).toEqual({ metric: 'hours' });
  expect(body.globalFilters).toEqual({ dateFrom: expect.any(String), dateTo: expect.any(String) });
});
