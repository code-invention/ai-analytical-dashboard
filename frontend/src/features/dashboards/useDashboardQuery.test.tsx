import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import type { DashboardWidget } from './api';
import { NO_FILTERS, useDashboardQuery } from './useDashboardQuery';

afterEach(() => vi.unstubAllGlobals());

const widget = {
  id: 'w1',
  spec: { spec_version: 1, type: 'kpi', title: 'Hours', query: { metric: 'hours', compare_to: 'previous_period' } },
} as unknown as DashboardWidget;

it('[REQ-034] carries compareRows and the needs-date-range note to the widget result', async () => {
  setCsrfToken('test-token');
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      Response.json({
        results: [
          {
            widgetId: 'w1',
            columns: [{ name: 'hours' }],
            rows: [[10]],
            compareRows: null,
            filterNotes: ['compare_needs_date_range', 'compare_not_supported'],
          },
        ],
      }),
    ),
  );
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(() => useDashboardQuery('d1', [widget], NO_FILTERS), { wrapper });
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(result.current.data?.w1).toMatchObject({ compareRows: null, compareNeedsRange: true, compareNotSupported: true, notApplicable: [] });
});

it('[REQ-028] carries the row keys of a grouped result, so a widget shows names and opens records by ID', async () => {
  setCsrfToken('test-token');
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      Response.json({
        results: [
          {
            widgetId: 'w1',
            columns: [{ name: 'team' }, { name: 'hours' }],
            rows: [
              ['No team', 2],
              ['Platform', 10],
            ],
            rowKeys: [null, 'id-platform'],
            filterNotes: [],
          },
        ],
      }),
    ),
  );
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(() => useDashboardQuery('d1', [widget], NO_FILTERS), { wrapper });
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(result.current.data?.w1).toMatchObject({ columns: ['team', 'hours'], rowKeys: [null, 'id-platform'] });
});
