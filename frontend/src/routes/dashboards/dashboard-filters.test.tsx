import userEvent from '@testing-library/user-event';
import { configure, cleanup, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/dashboards');

const widget = (id: string, title: string, x: number) => ({
  id,
  x,
  y: 0,
  createdBy: 'u1',
  spec: {
    spec_version: 1,
    type: 'kpi',
    title,
    query: { metric: 'hours_billed' },
  },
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

// The first render of the dashboard route loads its modules, which takes seconds on a busy machine. One warm-up
// render here gives that cost its own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  setCsrfToken('test-token');
  open(async () => Response.json({ results: [result('w1', []), result('w2', [])] }));
  await screen.findAllByText('7', {}, { timeout: 50_000 });
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

it('[REQ-027] only the widget that cannot apply a filter shows the note', async () => {
  open(async () =>
    Response.json({
      results: [result('w1', []), result('w2', ['filter_not_applicable:client'])],
    }),
  );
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
  expect(await screen.findAllByText('Could not load this widget')).toHaveLength(2);
  expect(screen.getAllByRole('button', { name: 'Retry' })).toHaveLength(2);
});

it('[REQ-027] each widget has exactly one heading', async () => {
  open(async () => Response.json({ results: [result('w1', []), result('w2', [])] }));
  await screen.findAllByText('7');
  expect(screen.getAllByRole('heading', { level: 2, name: 'Hours billed' })).toHaveLength(1);
});

it('[REQ-024] a widget without a result shows the error state and Retry queries again', async () => {
  const query = vi
    .fn<() => Promise<Response>>()
    .mockResolvedValueOnce(Response.json({ results: [result('w1', [])] }))
    .mockResolvedValueOnce(Response.json({ results: [result('w1', []), result('w2', [])] }));
  open(query);
  expect(await screen.findByText('Could not load this widget')).toBeInTheDocument();
  expect(screen.getByRole('article', { name: 'Hours billed' })).toHaveTextContent('7');
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findAllByText('7')).toHaveLength(2);
  expect(screen.queryByText('Could not load this widget')).not.toBeInTheDocument();
  expect(query).toHaveBeenCalledTimes(2);
});

it('[REQ-024] a widget whose sources are all not connected says so; a synced one does not', async () => {
  const empty = (widgetId: string, status: string) => ({
    ...result(widgetId, []),
    rows: [],
    freshness: [{ source: 'jira', lastSuccessAt: null, status }],
  });
  open(async () =>
    Response.json({
      results: [empty('w1', 'not_connected'), empty('w2', 'ok')],
    }),
  );
  expect(await screen.findAllByText(/This widget has no data/)).toHaveLength(2);
  expect(screen.getAllByText(/The source is not connected yet\./)).toHaveLength(1);
  expect(screen.getByRole('article', { name: 'Hours billed' })).toHaveTextContent('not connected yet');
});

it('[REQ-024] Retry after a failed batch sends the query again and shows the data', async () => {
  const query = vi
    .fn<() => Promise<Response>>()
    .mockResolvedValueOnce(new Response(null, { status: 500 }))
    .mockResolvedValueOnce(Response.json({ results: [result('w1', []), result('w2', [])] }));
  open(query);
  await userEvent.click((await screen.findAllByRole('button', { name: 'Retry' }))[0]!);
  expect(await screen.findAllByText('7')).toHaveLength(2);
  expect(query).toHaveBeenCalledTimes(2);
});

it('[REQ-076] a filter change keeps the old value, shows the updating cue and aria-busy until the new result arrives', async () => {
  let release: (r: Response) => void = () => {};
  const query = vi
    .fn<() => Promise<Response>>()
    .mockResolvedValueOnce(Response.json({ results: [result('w1', []), result('w2', [])] }))
    .mockReturnValueOnce(new Promise<Response>((resolve) => (release = resolve)));
  open(query);
  await screen.findAllByText('7');
  expect(screen.queryByText('Updating…')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: '90 days' }));
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  expect(await screen.findAllByText('Updating…')).toHaveLength(2);
  const card = screen.getByRole('article', { name: 'Hours billed' });
  expect(card.querySelector('section')).toHaveAttribute('aria-busy', 'true');
  expect(card).toHaveTextContent('7');
  release(Response.json({ results: [result('w1', []), result('w2', [])] }));
  await waitFor(() => expect(screen.queryByText('Updating…')).not.toBeInTheDocument());
  expect(card.querySelector('section')).not.toHaveAttribute('aria-busy');
});

it('[REQ-076] a failed refetch shows the error state and no updating cue', async () => {
  const query = vi
    .fn<() => Promise<Response>>()
    .mockResolvedValueOnce(Response.json({ results: [result('w1', []), result('w2', [])] }))
    .mockResolvedValueOnce(new Response(null, { status: 500 }));
  open(query);
  await screen.findAllByText('7');
  await userEvent.click(screen.getByRole('button', { name: '90 days' }));
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  expect(await screen.findAllByText('Could not load this widget')).toHaveLength(2);
  expect(screen.queryByText('Updating…')).not.toBeInTheDocument();
  expect(document.querySelector('section[aria-busy="true"]')).toBeNull();
});
