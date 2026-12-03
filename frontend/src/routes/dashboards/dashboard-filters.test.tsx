import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';

const widget = (id: string, title: string, x: number) => ({
  id,
  x,
  y: 0,
  createdBy: 'u1',
  spec: { spec_version: 1, type: 'kpi', title, query: { metric: 'hours_billed' } },
});
const dashboard = {
  id: 'd1',
  title: 'Delivery',
  kind: 'own',
  editable: true,
  widgets: [widget('w1', 'Hours billed', 0), widget('w2', 'Rate', 4)],
};
const result = (widgetId: string, filterNotes: string[]) => ({
  widgetId,
  columns: [{ name: 'value', type: 'number' }],
  rows: [[7]],
  filterNotes,
});

beforeEach(() => setCsrfToken('test-token'));
afterEach(() => vi.unstubAllGlobals());

function open(query: () => Promise<Response>) {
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
      if (path === '/api/dashboards/d1') return Response.json(dashboard);
      if (path === '/api/query') return query();
      return new Response(null, { status: 404 });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/d1'] }))} />
    </QueryClientProvider>,
  );
}

it('[REQ-027] only the widget that cannot apply a filter shows the note', async () => {
  open(async () => Response.json({ results: [result('w1', []), result('w2', ['filter_not_applicable:client'])] }));
  const note = await screen.findByText('Filter does not apply');
  expect(screen.getByRole('article', { name: 'Rate' })).toContainElement(note);
  expect(screen.getAllByText('Filter does not apply')).toHaveLength(1);
  expect(screen.getByRole('article', { name: 'Hours billed' })).not.toHaveTextContent('Filter does not apply');
});

it('[REQ-027] each widget shows a loading status until the batched query answers', async () => {
  open(() => new Promise<Response>(() => {}));
  expect(await screen.findAllByText('Loading the widget data')).toHaveLength(2);
});

it('[REQ-027] each widget shows an error when the batched query fails', async () => {
  open(async () => new Response(null, { status: 500 }));
  expect(await screen.findAllByText(/widget data could not be loaded/)).toHaveLength(2);
});

it('[REQ-027] each widget has exactly one heading', async () => {
  open(async () => Response.json({ results: [result('w1', []), result('w2', [])] }));
  await screen.findAllByText('7');
  expect(screen.getAllByRole('heading', { level: 2, name: 'Hours billed' })).toHaveLength(1);
});
