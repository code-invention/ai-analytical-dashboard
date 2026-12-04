import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { useState } from 'react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import type { DashboardWidget } from './api';
import { FilterBar } from './FilterBar';
import { NO_FILTERS, useDashboardQuery, type DashboardFilters } from './useDashboardQuery';

const CLIENT = '3f2b8c1e-5d4a-4b7e-9a10-1c2d3e4f5a6b';
const widgets: DashboardWidget[] = [
  {
    id: 'w1',
    x: 0,
    y: 0,
    spec: {
      spec_version: 1,
      type: 'kpi',
      title: 'Hours',
      query: { metric: 'hours' },
    },
  },
  {
    id: 'w2',
    x: 4,
    y: 0,
    spec: {
      spec_version: 1,
      type: 'kpi',
      title: 'Rate',
      query: { metric: 'rate' },
    },
  },
] as DashboardWidget[];

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  setCsrfToken('test-token');
  fetchMock = vi.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      results: [
        {
          widgetId: 'w1',
          columns: [{ name: 'hours' }],
          rows: [[4]],
          filterNotes: [],
        },
        {
          widgetId: 'w2',
          columns: [{ name: 'rate' }],
          rows: [[2]],
          filterNotes: ['filter_not_applicable:client'],
        },
      ],
    }),
  }));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

function Harness() {
  const [filters, setFilters] = useState<DashboardFilters>(NO_FILTERS);
  const data = useDashboardQuery('d1', widgets, filters);
  return (
    <>
      <FilterBar onChange={setFilters} />
      {data.data &&
        widgets.map((w) => (
          <p key={w.id}>
            {w.id}: {data.data[w.id]?.notApplicable.length ? 'Filter does not apply' : 'ok'}
          </p>
        ))}
    </>
  );
}

const renderHarness = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Harness />
    </QueryClientProvider>,
  );

const lastBody = () => JSON.parse((fetchMock.mock.calls.at(-1)?.[1] as RequestInit).body as string);

it('[REQ-027] sends one batched query for all widgets with the date range and client', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  expect(lastBody().globalFilters).toEqual({});

  await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
  await userEvent.type(screen.getByLabelText('From'), '2026-10-01');
  await userEvent.type(screen.getByLabelText('To'), '2026-10-31');
  await userEvent.type(screen.getByLabelText('Client IDs'), CLIENT);
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const body = lastBody();
  expect(fetchMock.mock.calls.at(-1)?.[0]).toBe('/api/query');
  expect(body.items.map((i: { widgetId: string }) => i.widgetId)).toEqual(['w1', 'w2']);
  expect(body.globalFilters).toEqual({
    dateFrom: '2026-10-01',
    dateTo: '2026-10-31',
    clientIds: [CLIENT],
  });
});

it('[REQ-027] shows the note for a widget that returns filter_not_applicable', async () => {
  renderHarness();
  expect(await screen.findByText('w2: Filter does not apply')).toBeInTheDocument();
  expect(screen.getByText('w1: ok')).toBeInTheDocument();
});

it('[REQ-027] rejects a reversed range and a bad client ID without a request', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
  await userEvent.type(screen.getByLabelText('From'), '2026-10-31');
  await userEvent.type(screen.getByLabelText('To'), '2026-10-01');
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  expect(screen.getByRole('alert')).toHaveTextContent('start date must not be after');
  expect(screen.getByLabelText('From')).toBeInvalid();
  expect(screen.getByLabelText('To')).toBeInvalid();

  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
  await userEvent.type(screen.getByLabelText('Client IDs'), 'not-a-uuid');
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  expect(screen.getByRole('alert')).toHaveTextContent('valid UUIDs');
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('[REQ-027] clear resets the filters and has no axe violations', async () => {
  const { container } = renderHarness();
  await userEvent.type(screen.getByLabelText('Client IDs'), CLIENT);
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
  expect(lastBody().globalFilters).toEqual({});
  expect(screen.getByLabelText('Client IDs')).toHaveValue('');
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

it('[REQ-027] the 90 days preset sends the same range the date inputs would give', async () => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 11, 4, 12) });
  try {
    renderHarness();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const preset = screen.getByRole('button', { name: '90 days' });
    await userEvent.click(preset);
    expect(preset).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(lastBody().globalFilters).toEqual({
      dateFrom: '2026-09-05',
      dateTo: '2026-12-04',
    });
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-027] 30 days and 12 months presets set the range, and pressing a preset again clears the range', async () => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 11, 4, 12) });
  try {
    renderHarness();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await userEvent.click(screen.getByRole('button', { name: '30 days' }));
    await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(lastBody().globalFilters).toEqual({
      dateFrom: '2026-11-04',
      dateTo: '2026-12-04',
    });
    await userEvent.click(screen.getByRole('button', { name: '12 months' }));
    await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
    expect(lastBody().globalFilters).toEqual({
      dateFrom: '2025-12-04',
      dateTo: '2026-12-04',
    });
    await userEvent.click(screen.getByRole('button', { name: '12 months' }));
    await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(4));
    expect(lastBody().globalFilters).toEqual({});
  } finally {
    vi.useRealTimers();
  }
});
