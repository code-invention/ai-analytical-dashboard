import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';

afterEach(() => vi.unstubAllGlobals());

const metric = { key: 'utilization', definition_status: 'approved', version: 1 };

function setup(datasets: unknown[] | 'fail' | 'missing') {
  const posts: Record<string, unknown>[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
      if (path === '/api/metrics') return Response.json([metric]);
      if (path === '/api/datasets') return datasets === 'fail' ? new Response(null, { status: 500 }) : datasets === 'missing' ? new Response(null, { status: 404 }) : Response.json(datasets);
      if (path.endsWith('/widgets')) {
        posts.push(JSON.parse(String(init?.body)));
        return Response.json({ id: 'w1' }, { status: 201 });
      }
      return new Response(null, { status: 404 });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AddWidgetDialog dashboardId="d1" onClose={() => {}} />
    </QueryClientProvider>,
  );
  return posts;
}

it('[REQ-049] a mapped dataset is selectable and the saved spec holds query.dataset and no metric', async () => {
  const posts = setup([{ id: '22222222-2222-4222-8222-222222222222', name: 'orders (1a2b3c4d)', uploadedAt: '2026-12-01T10:00:00Z', rowCount: 42 }]);
  await userEvent.type(screen.getByLabelText('Widget title'), 'Orders');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  await userEvent.selectOptions(await screen.findByLabelText('Dataset'), '22222222-2222-4222-8222-222222222222');
  await userEvent.click(screen.getByRole('button', { name: 'Add widget' }));
  await vi.waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].query).toEqual({ dataset: '22222222-2222-4222-8222-222222222222' });
});

it('[REQ-049] [REQ-034] a KPI target typed for a metric is not sent and not checked once the dataset source is chosen', async () => {
  const posts = setup([{ id: '22222222-2222-4222-8222-222222222222', name: 'orders (1a2b3c4d)', uploadedAt: '2026-12-01T10:00:00Z', rowCount: 42 }]);
  await userEvent.type(screen.getByLabelText('Widget title'), 'Orders');
  await userEvent.type(await screen.findByLabelText('Target'), 'abc');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(screen.queryByLabelText('Target')).toBeNull();
  await userEvent.selectOptions(await screen.findByLabelText('Dataset'), '22222222-2222-4222-8222-222222222222');
  await userEvent.click(screen.getByRole('button', { name: 'Add widget' }));
  await vi.waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].query).toEqual({ dataset: '22222222-2222-4222-8222-222222222222' });
});

it('[REQ-049] the metric source still saves query.metric', async () => {
  const posts = setup([]);
  await userEvent.type(screen.getByLabelText('Widget title'), 'Use');
  await userEvent.selectOptions(await screen.findByLabelText('Metric'), 'utilization');
  await userEvent.click(screen.getByRole('button', { name: 'Add widget' }));
  await vi.waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].query).toEqual({ metric: 'utilization' });
});

it('[REQ-049] an empty dataset list shows a hint and a failed list shows an error', async () => {
  setup([]);
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText(/No datasets yet/)).toBeInTheDocument();
});

it('[REQ-049] an API without the dataset list (404) shows the No datasets yet hint, not an error', async () => {
  setup('missing');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText(/No datasets yet/)).toBeInTheDocument();
  expect(screen.queryByText('Could not load the datasets.')).not.toBeInTheDocument();
});

it('[REQ-049] a failed dataset list shows an error', async () => {
  setup('fail');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText('Could not load the datasets.')).toBeInTheDocument();
});
