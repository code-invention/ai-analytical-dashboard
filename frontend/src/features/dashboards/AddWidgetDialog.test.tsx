import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import { AddWidgetDialog } from './AddWidgetDialog';

let posted: unknown[];

// The first render of the dialog and the first axe check take seconds on a busy machine and fell into the first
// test, which has a 5 s limit. One warm-up gives that cost its own hook budget.
beforeAll(async () => {
  vi.stubGlobal('fetch', vi.fn(async () => Response.json([])));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <AddWidgetDialog dashboardId="d1" onClose={vi.fn()} />
    </QueryClientProvider>,
  );
  await screen.findByLabelText('Widget title', {}, { timeout: 50_000 });
  await axe(view.container, { rules: { region: { enabled: false } } });
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

beforeEach(() => {
  setCsrfToken('test-token');
  posted = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      if (path === '/api/metrics') return Response.json([
        { key: 'hours', definition_status: 'approved', supportsCompare: true },
        { key: 'pipeline', definition_status: 'approved', supportsCompare: false },
      ]);
      posted.push(JSON.parse(init.body as string));
      return Response.json({ id: 'w1', spec: posted[0] }, { status: 201 });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

async function fill(type = 'kpi') {
  const onClose = vi.fn();
  const view = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <AddWidgetDialog dashboardId="d1" onClose={onClose} />
    </QueryClientProvider>,
  );
  await userEvent.click(screen.getByLabelText('Widget title'));
  await userEvent.paste('Hours');
  await userEvent.selectOptions(screen.getByLabelText('Widget type'), type);
  await userEvent.selectOptions(await screen.findByLabelText('Metric'), 'hours');
  return { onClose, view };
}

const save = () => userEvent.click(screen.getByRole('button', { name: 'Add widget' }));

it('[REQ-034] saves the comparison period and the target of a KPI widget', async () => {
  const { onClose, view } = await fill();
  await userEvent.selectOptions(screen.getByLabelText('Comparison period'), 'previous_period');
  await userEvent.click(screen.getByLabelText('Target'));
  await userEvent.paste('120.5');
  expect((await axe(view.container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  await save();
  await waitFor(() => expect(onClose).toHaveBeenCalled());
  expect(posted[0]).toMatchObject({
    query: { metric: 'hours', compare_to: 'previous_period', target: 120.5 },
  });
});

it('[REQ-034] a target of 0 is kept and an empty target is left out', async () => {
  await fill();
  await userEvent.click(screen.getByLabelText('Target'));
  await userEvent.paste('0');
  await save();
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toMatchObject({ query: { metric: 'hours', target: 0 } });
  expect((posted[0] as { query: object }).query).not.toHaveProperty('compare_to');
});

it('[REQ-034] a target that is not a number shows an error and saves nothing', async () => {
  await fill();
  await userEvent.click(screen.getByLabelText('Target'));
  await userEvent.paste('abc');
  await save();
  expect(await screen.findByRole('alert')).toHaveTextContent('Enter a number');
  expect(screen.getByLabelText('Target')).toHaveAttribute('aria-invalid', 'true');
  expect(posted).toHaveLength(0);
});

it('[REQ-034] the settings are for KPI widgets only', async () => {
  await fill('line');
  expect(screen.queryByLabelText('Comparison period')).toBeNull();
  expect(screen.queryByLabelText('Target')).toBeNull();
});

it('[REQ-034] a snapshot metric has no comparison field and saves no compare_to', async () => {
  await fill();
  await userEvent.selectOptions(screen.getByLabelText('Comparison period'), 'previous_period');
  await userEvent.selectOptions(screen.getByLabelText('Metric'), 'pipeline');
  expect(screen.queryByLabelText('Comparison period')).toBeNull();
  expect(screen.getByLabelText('Target')).toBeInTheDocument();
  await save();
  await waitFor(() => expect(posted).toHaveLength(1));
  expect((posted[0] as { query: object }).query).not.toHaveProperty('compare_to');
});
