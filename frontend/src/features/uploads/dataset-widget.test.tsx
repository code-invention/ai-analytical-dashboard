import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';

afterEach(() => vi.unstubAllGlobals());

async function setup(datasets: unknown[] | 'fail' | 'missing') {
  const posts: Record<string, unknown>[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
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
  // The dataset source is part of the custom widget form.
  await userEvent.click(screen.getByRole('button', { name: 'Custom widget' }));
  return posts;
}

it('[REQ-049] a mapped dataset is selectable and the saved spec holds query.dataset and no metric', async () => {
  const posts = await setup([{ id: '22222222-2222-4222-8222-222222222222', name: 'orders (1a2b3c4d)', uploadedAt: '2026-12-01T10:00:00Z', rowCount: 42 }]);
  await userEvent.type(screen.getByLabelText('Widget title'), 'Orders');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  await userEvent.selectOptions(await screen.findByLabelText('Dataset'), '22222222-2222-4222-8222-222222222222');
  await userEvent.click(screen.getByRole('button', { name: 'Add widget' }));
  await vi.waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].query).toEqual({ dataset: '22222222-2222-4222-8222-222222222222' });
});

it('[REQ-049] [REQ-034] a KPI target typed for a metric is not sent and not checked once the dataset source is chosen', async () => {
  const posts = await setup([{ id: '22222222-2222-4222-8222-222222222222', name: 'orders (1a2b3c4d)', uploadedAt: '2026-12-01T10:00:00Z', rowCount: 42 }]);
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
  const posts = await setup([]);
  await userEvent.type(screen.getByLabelText('Widget title'), 'Use');
  await userEvent.selectOptions(await screen.findByLabelText('Metric'), 'hours');
  await userEvent.click(screen.getByRole('button', { name: 'Add widget' }));
  await vi.waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].query).toEqual({ metric: 'hours' });
});

it('[REQ-049] an empty dataset list shows a hint and a failed list shows an error', async () => {
  await setup([]);
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText(/No datasets yet/)).toBeInTheDocument();
});

it('[REQ-049] a 404 on the dataset list is an error, not an empty list', async () => {
  await setup('missing');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText('Could not load the datasets.')).toBeInTheDocument();
  expect(screen.queryByText(/No datasets yet/)).not.toBeInTheDocument();
});

it('[REQ-049] a failed dataset list shows an error', async () => {
  await setup('fail');
  await userEvent.click(screen.getByLabelText('Uploaded dataset'));
  expect(await screen.findByText('Could not load the datasets.')).toBeInTheDocument();
});
