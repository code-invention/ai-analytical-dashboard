import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { useState } from 'react';
import { afterEach, beforeEach, expect, it, onTestFinished, vi, type Mock } from 'vitest';
import { setCsrfToken } from '@/api/client';
import type { DashboardWidget } from './api';
import { FilterBar } from './FilterBar';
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

// 'type' sends every key, for the keyboard-only test; 'paste' sets the text at once.
async function pickClients(how: 'paste' | 'type', ...names: string[]) {
  const box = screen.getByRole('combobox', { name: 'Clients' });
  for (const name of names) {
    if (how === 'type') await userEvent.type(box, name);
    else {
      await userEvent.click(box);
      await userEvent.paste(name);
    }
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
  await userEvent.click(screen.getByLabelText('From'));
  await userEvent.paste('2026-10-01');
  await userEvent.click(screen.getByLabelText('To'));
  await userEvent.paste('2026-10-31');
  await pickClients('paste', 'Synthetic Client A', 'Synthetic Client B');
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));

  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const body = lastBody();
  expect(fetchMock.mock.calls.at(-1)?.[0]).toBe('/api/query');
  expect(body.items.map((i: { widgetId: string }) => i.widgetId)).toEqual(['w1', 'w2']);
  expect(body.globalFilters).toEqual({
    dateFrom: '2026-10-01',
    dateTo: '2026-10-31',
    clientIds: [CLIENT_A, CLIENT_B],
  });
});

it('[REQ-027] shows the note for a widget that returns filter_not_applicable', async () => {
  renderHarness();
  expect(await screen.findByText('w2: Filter does not apply')).toBeInTheDocument();
  expect(screen.getByText('w1: ok')).toBeInTheDocument();
});

it('[REQ-027] rejects a reversed range without a request', async () => {
  renderHarness();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getByRole('button', { name: 'Custom' }));
  await userEvent.click(screen.getByLabelText('From'));
  await userEvent.paste('2026-10-31');
  await userEvent.click(screen.getByLabelText('To'));
  await userEvent.paste('2026-10-01');
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  expect(screen.getByRole('alert')).toHaveTextContent('start date must not be after');
  expect(screen.getByLabelText('From')).toBeInvalid();
  expect(screen.getByLabelText('To')).toBeInvalid();

  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it('[REQ-027] clear resets the filters and has no axe violations', async () => {
  const { container } = renderHarness();
  await pickClients('paste', 'Synthetic Client A');
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
  expect(lastBody().globalFilters).toEqual({});
  expect(screen.queryByRole('button', { name: /Remove client/ })).not.toBeInTheDocument();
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

it('[REQ-076] works with the keyboard only: search, arrows, pick, Escape, remove, apply', async () => {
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
  await pickClients('type', 'Synthetic Client A', 'Synthetic Client B');
  await userEvent.click(screen.getByRole('button', { name: 'Remove client Synthetic Client A' }));
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  expect(lastBody().globalFilters.clientIds).toEqual([CLIENT_B]);
  // Slow by design: it types every key; 0.8 s alone, over 5 s on a busy machine.
}, 20_000);

it('[REQ-076] shows an alert when the client list fails and the date filters still work', async () => {
  clientsFetch.mockResolvedValue({
    ok: false,
    status: 500,
    json: async () => ({}),
  });
  renderHarness();
  expect(await screen.findByRole('alert')).toHaveTextContent('client list could not be loaded');
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getByRole('button', { name: '30 days' }));
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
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

it('[REQ-027] Clear filters also empties the client search text', async () => {
  renderHarness();
  const box = screen.getByRole('combobox', { name: 'Clients' });
  await userEvent.type(box, 'Synth');
  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
  expect(screen.getByRole('combobox', { name: 'Clients' })).toHaveValue('');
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
