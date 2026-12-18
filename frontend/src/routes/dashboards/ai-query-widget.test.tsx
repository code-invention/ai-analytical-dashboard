import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';

beforeEach(() => setCsrfToken('t'));
afterEach(() => vi.unstubAllGlobals());

const SQL = 'SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage';
const DASHBOARD = {
  id: 'd1',
  title: 'Sales',
  kind: 'own',
  editable: true,
  widgets: [
    {
      id: 'w1',
      x: 0,
      y: 0,
      createdBy: 'user',
      sources: [],
      sql: null,
      spec: { spec_version: 1, type: 'kpi', title: 'Hours', query: { metric: 'hours' } },
    },
    {
      id: 'w2',
      x: 4,
      y: 0,
      createdBy: 'ai_approved',
      sources: [],
      sql: SQL,
      spec: { spec_version: 1, type: 'table', title: 'Deals by stage', query: { ai_query: true } },
    },
  ],
};

it('[REQ-037] a dashboard loads a widget on an AI query with its own request, outside the batch', async () => {
  const batches: { widgetId: string }[][] = [];
  const paths: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      paths.push(path);
      if (path === '/api/me')
        return Response.json({
          userId: 'u1',
          activeTenant: { id: 't', name: 'T', roles: ['management'] },
          roles: ['management'],
          tenants: [],
        });
      if (path === '/api/dashboards/d1') return Response.json(DASHBOARD);
      if (path === '/api/freshness') return Response.json([]);
      if (path === '/api/query') {
        const { items } = JSON.parse(String(init.body)) as { items: { widgetId: string }[] };
        batches.push(items);
        return Response.json({
          results: items.map((item) => ({ widgetId: item.widgetId, columns: [{ name: 'hours' }], rows: [[42]], filterNotes: [] })),
        });
      }
      if (path === '/api/widgets/w2/ai-query')
        return Response.json({ columns: [{ name: 'stage' }, { name: 'deals' }], rows: [['won', 2]], truncated: false });
      return new Response(null, { status: 404 });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/dashboards/d1'] }))} />
    </QueryClientProvider>,
  );

  const ai = await screen.findByRole('article', { name: 'Deals by stage' });
  expect(await within(ai).findByText('won')).toBeInTheDocument();
  expect(within(ai).getByText('AI query, not an approved metric')).toBeInTheDocument();
  expect(within(ai).getByRole('button', { name: 'Show query' })).toBeInTheDocument();
  const metric = screen.getByRole('article', { name: 'Hours' });
  expect(await within(metric).findByText('42')).toBeInTheDocument();
  expect(within(metric).queryByText('AI query, not an approved metric')).not.toBeInTheDocument();
  // The batch holds only the metric widget: the server compiles no query for an AI query.
  expect(batches.every((items) => items.every((item) => item.widgetId === 'w1'))).toBe(true);
  expect(paths.filter((p) => p === '/api/widgets/w2/ai-query')).toHaveLength(1);
});
