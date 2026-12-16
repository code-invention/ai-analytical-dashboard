import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { useState } from 'react';
import { afterEach, beforeEach, expect, it, onTestFinished, vi, type Mock } from 'vitest';
import { setCsrfToken } from '@/api/client';
import type { DashboardWidget } from './api';
import { FilterBar, periodRange, rangeText } from './FilterBar';
import { NO_FILTERS, useDashboardQuery, type DashboardFilters } from './useDashboardQuery';

const CLIENT_A = '3f2b8c1e-5d4a-4b7e-9a10-1c2d3e4f5a6b';
const CLIENT_B = '7a9d2e44-1b3c-4c5d-8e6f-0a1b2c3d4e5f';
const CLIENT_LIST = [
  { id: CLIENT_A, name: 'Synthetic Client A' },
  { id: CLIENT_B, name: 'Synthetic Client B' },
];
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

let fetchMock: Mock;
let clientsFetch: Mock;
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
  clientsFetch = vi.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => CLIENT_LIST,
  }));
  // Client list requests go to their own mock so the query call counts stay exact.
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
    url.startsWith('/api/clients') ? clientsFetch(url, init) : fetchMock(url, init),
  );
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

async function pickClients(...names: string[]) {
  const box = screen.getByRole('combobox', { name: 'Clients' });
  for (const name of names) {
    await userEvent.type(box, name);
    await userEvent.keyboard('{ArrowDown}{Enter}');
    await userEvent.clear(box);
  }
}

const lastBody = () => JSON.parse((fetchMock.mock.calls.at(-1)?.[1] as RequestInit).body as string);

it('[REQ-027] sends one batched query for all widgets with the date range and two clients picked by name', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  expect(lastBody().globalFilters).toEqual({});

  await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
  await userEvent.type(screen.getByLabelText('From'), '2026-10-01');
  await userEvent.type(screen.getByLabelText('To'), '2026-10-31');
  await pickClients('Synthetic Client A', 'Synthetic Client B');

  // Each change applies at once, without an Apply button: the last request holds all of them.
  await waitFor(() =>
    expect(lastBody().globalFilters).toEqual({
      dateFrom: '2026-10-01',
      dateTo: '2026-10-31',
      clientIds: [CLIENT_A, CLIENT_B],
    }),
  );
  expect(fetchMock.mock.calls.at(-1)?.[0]).toBe('/api/query');
  expect(lastBody().items.map((i: { widgetId: string }) => i.widgetId)).toEqual(['w1', 'w2']);
});

it('[REQ-027] shows the note for a widget that returns filter_not_applicable', async () => {
  renderHarness();
  expect(await screen.findByText('w2: Filter does not apply')).toBeInTheDocument();
  expect(screen.getByText('w1: ok')).toBeInTheDocument();
});

it('[REQ-027] a reversed range shows an alert and sends no request until a date is corrected', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
  await userEvent.type(screen.getByLabelText('From'), '2026-10-31');
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  await userEvent.type(screen.getByLabelText('To'), '2026-10-01');
  expect(screen.getByRole('alert')).toHaveTextContent('start date must not be after');
  expect(screen.getByLabelText('From')).toBeInvalid();
  expect(screen.getByLabelText('To')).toBeInvalid();
  // The dashboard keeps the last valid range.
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(lastBody().globalFilters).toEqual({ dateFrom: '2026-10-31' });

  await userEvent.clear(screen.getByLabelText('To'));
  await userEvent.type(screen.getByLabelText('To'), '2026-11-30');
  await waitFor(() => expect(lastBody().globalFilters).toEqual({ dateFrom: '2026-10-31', dateTo: '2026-11-30' }));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

// Tuesday 15 December 2026.
const TODAY = new Date(2026, 11, 15, 12);

it('[REQ-027] a period applies with one click, All time removes it, and the bar has no axe violations', async () => {
  vi.useFakeTimers({ toFake: ['Date'], now: TODAY });
  try {
    const { container } = renderHarness();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const all = screen.getByRole('button', { name: 'All time' });
    expect(all).toHaveAttribute('aria-pressed', 'true');
    const month = screen.getByRole('button', { name: 'This month' });
    await userEvent.click(month);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(month).toHaveAttribute('aria-pressed', 'true');
    expect(lastBody().globalFilters).toEqual({ dateFrom: '2026-12-01', dateTo: '2026-12-31' });
    // The bar says which days the period holds.
    expect(screen.getByText('1 Dec 2026 \u2013 31 Dec 2026')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Apply|Clear/ })).not.toBeInTheDocument();
    await userEvent.click(all);
    await waitFor(() => expect(lastBody().globalFilters).toEqual({}));
    expect(screen.queryByText(/Dec 2026/)).not.toBeInTheDocument();
    expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  } finally {
    vi.useRealTimers();
  }
});

it.each([
  ['Today', { dateFrom: '2026-12-15', dateTo: '2026-12-15' }, '15 Dec 2026'],
  ['This week', { dateFrom: '2026-12-14', dateTo: '2026-12-20' }, '14 Dec 2026 \u2013 20 Dec 2026'],
  ['This month', { dateFrom: '2026-12-01', dateTo: '2026-12-31' }, '1 Dec 2026 \u2013 31 Dec 2026'],
  ['This year', { dateFrom: '2026-01-01', dateTo: '2026-12-31' }, '1 Jan 2026 \u2013 31 Dec 2026'],
])('[REQ-027] "%s" sends the calendar period that holds today', async (name, range, text) => {
  vi.useFakeTimers({ toFake: ['Date'], now: TODAY });
  try {
    renderHarness();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await userEvent.click(screen.getByRole('button', { name }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(lastBody().globalFilters).toEqual(range);
    expect(screen.getByText(text)).toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-027] a week starts on Monday, also across a year end, and a month ends on its last day', () => {
  // Sunday 20 December 2026 is the last day of the week that starts on Monday 14 December.
  expect(periodRange('week', new Date(2026, 11, 20))).toEqual({ from: '2026-12-14', to: '2026-12-20' });
  expect(periodRange('week', new Date(2026, 11, 14))).toEqual({ from: '2026-12-14', to: '2026-12-20' });
  expect(periodRange('week', new Date(2026, 11, 31))).toEqual({ from: '2026-12-28', to: '2027-01-03' });
  expect(periodRange('month', new Date(2028, 1, 10))).toEqual({ from: '2028-02-01', to: '2028-02-29' });
  expect(periodRange('year', new Date(2027, 5, 1))).toEqual({ from: '2027-01-01', to: '2027-12-31' });
  expect(rangeText({ from: '2026-12-15', to: '2026-12-15' })).toBe('15 Dec 2026');
});

it('[REQ-027] Custom starts with the period in force and sends no request until a date changes', async () => {
  vi.useFakeTimers({ toFake: ['Date'], now: TODAY });
  try {
    renderHarness();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await userEvent.click(screen.getByRole('button', { name: 'This month' }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
    expect(screen.getByLabelText('From')).toHaveValue('2026-12-01');
    expect(screen.getByLabelText('To')).toHaveValue('2026-12-31');
    expect(fetchMock).toHaveBeenCalledTimes(2);
    await userEvent.clear(screen.getByLabelText('To'));
    await userEvent.type(screen.getByLabelText('To'), '2026-12-10');
    await waitFor(() => expect(lastBody().globalFilters).toEqual({ dateFrom: '2026-12-01', dateTo: '2026-12-10' }));
  } finally {
    vi.useRealTimers();
  }
});

it('[REQ-076] works with the keyboard only: search, arrows, pick, Escape, remove', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.click(box);
  expect(box).toHaveAttribute('aria-expanded', 'true');
  expect(await screen.findAllByRole('option')).toHaveLength(2);
  await userEvent.type(box, 'client');
  await userEvent.keyboard('{ArrowDown}{ArrowDown}{Enter}');
  expect(screen.getByRole('option', { name: /Synthetic Client B/ })).toHaveAttribute('aria-selected', 'true');
  expect(screen.getByRole('button', { name: 'Remove client Synthetic Client B' })).toBeInTheDocument();
  expect(screen.getByRole('list', { name: 'Selected clients' })).toHaveTextContent('Synthetic Client B');
  await userEvent.keyboard('{Escape}');
  expect(box).toHaveAttribute('aria-expanded', 'false');
  await userEvent.clear(box);
  await userEvent.keyboard('{Backspace}');
  expect(screen.queryByRole('button', { name: /Remove client/ })).not.toBeInTheDocument();
  expect(screen.getByText('Removed Synthetic Client B')).toBeInTheDocument();
  await pickClients('Synthetic Client A', 'Synthetic Client B');
  await userEvent.click(screen.getByRole('button', { name: 'Remove client Synthetic Client A' }));
  await waitFor(() => expect(lastBody().globalFilters.clientIds).toEqual([CLIENT_B]));
});

it('[REQ-076] shows an alert when the client list fails and the date filters still work', async () => {
  clientsFetch.mockResolvedValue({
    ok: false,
    status: 500,
    json: async () => ({}),
  });
  renderHarness();
  expect(await screen.findByRole('alert')).toHaveTextContent('client list could not be loaded');
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getByRole('button', { name: 'This month' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  expect(lastBody().globalFilters.dateFrom).toMatch(/^\d{4}-\d{2}-01$/);
  expect(lastBody().globalFilters.clientIds).toBeUndefined();
});

it('[REQ-076] shows No clients for an empty list', async () => {
  clientsFetch.mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => [],
  });
  renderHarness();
  expect(await screen.findByText('No clients')).toBeInTheDocument();
});

it('[REQ-076] shows a no-match note when the search finds nothing', async () => {
  renderHarness();
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.type(box, 'zzz');
  expect(screen.getByText('No clients')).toBeInTheDocument();
});

it('[REQ-076] Enter right after focus selects nothing, and ArrowUp from no highlight goes to the last option', async () => {
  renderHarness();
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.click(box);
  await screen.findAllByRole('option');
  expect(box).not.toHaveAttribute('aria-activedescendant');
  await userEvent.keyboard('{Enter}');
  expect(screen.queryByRole('button', { name: /Remove client/ })).not.toBeInTheDocument();
  await userEvent.keyboard('{ArrowUp}');
  expect(box.getAttribute('aria-activedescendant')).toMatch(new RegExp(`${CLIENT_B}$`));
  await userEvent.keyboard('{Enter}');
  expect(screen.getByRole('button', { name: 'Remove client Synthetic Client B' })).toBeInTheDocument();
});

it('[REQ-076] a pointer click picks and unpicks a client and a live region announces it', async () => {
  renderHarness();
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.click(box);
  await userEvent.click(await screen.findByRole('option', { name: 'Synthetic Client A' }));
  expect(box).toHaveFocus();
  expect(screen.getByText('Added Synthetic Client A')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('option', { name: /Synthetic Client A/ }));
  expect(screen.queryByRole('button', { name: /Remove client/ })).not.toBeInTheDocument();
  expect(screen.getByText('Removed Synthetic Client A')).toBeInTheDocument();
});

it('[REQ-027] a dashboard without client data shows the period control and no client filter', async () => {
  const onChange = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <FilterBar onChange={onChange} clients={false} />
    </QueryClientProvider>,
  );
  expect(screen.getByRole('group', { name: 'Period' })).toBeInTheDocument();
  expect(screen.queryByRole('combobox', { name: 'Clients' })).not.toBeInTheDocument();
  expect(clientsFetch).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Today' }));
  expect(onChange).toHaveBeenCalledTimes(1);
  expect(onChange.mock.calls[0][0].clientIds).toEqual([]);
});

it('[REQ-076] shows the loading text until the client list arrives', async () => {
  clientsFetch.mockReturnValue(new Promise(() => {}));
  renderHarness();
  expect(screen.getByText('Loading clients...')).toBeInTheDocument();
});

it('[REQ-076] the highlighted option has a token-based indicator and is scrolled into view', async () => {
  const scroll = vi.fn();
  Element.prototype.scrollIntoView = scroll;
  onTestFinished(() => {
    Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
  });
  renderHarness();
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.click(box);
  await screen.findAllByRole('option');
  await userEvent.keyboard('{ArrowDown}');
  const option = screen.getByRole('option', { name: 'Synthetic Client A' });
  expect(option).toHaveClass('border-action-primary', 'bg-bg-brand-subtle');
  expect(screen.getByRole('option', { name: 'Synthetic Client B' })).not.toHaveClass('border-action-primary');
  expect(scroll).toHaveBeenCalledWith({ block: 'nearest' });
  // no popup when nothing matches
  await userEvent.type(box, 'zzz');
  expect(box).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
});
