import { vi } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useTablePage } from './useTablePage';

const apiJson = vi.fn();
vi.mock('@/api/client', () => ({ apiJson: (...args: unknown[]) => apiJson(...args) }));

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>
);
const base = { widgetId: 'w1', query: { metric: 'hours' }, globalFilters: {}, page: 3, pageSize: 10, filter: '' };

describe('useTablePage', () => {
  beforeEach(() => apiJson.mockReset());

  it('[REQ-025] posts one item with the table object and returns the page', async () => {
    apiJson.mockResolvedValue({ results: [{ rows: [['A', 1]], rowKeys: ['id-a'], totalRows: 1500 }] });
    const { result } = renderHook(
      () => useTablePage({ ...base, sort: { column: 'Hours', direction: 'asc' }, filter: 'x' }),
      {
        wrapper,
      },
    );
    await waitFor(() =>
      expect(result.current.data).toEqual({ rows: [['A', 1]], rowKeys: ['id-a'], totalRows: 1500 }),
    );
    const body = JSON.parse(apiJson.mock.calls[0][1].body);
    expect(apiJson.mock.calls[0][0]).toBe('/api/query');
    expect(body.items).toEqual([
      {
        widgetId: 'w1',
        query: { metric: 'hours' },
        table: { page: 3, pageSize: 10, sort: { column: 'Hours', direction: 'asc' }, filter: 'x' },
      },
    ]);
  });

  it('[REQ-025] leaves sort and filter out when they are empty, and falls back to the row count', async () => {
    apiJson.mockResolvedValue({ results: [{ rows: [['A', 1]] }] });
    const { result } = renderHook(() => useTablePage(base), { wrapper });
    await waitFor(() => expect(result.current.data?.totalRows).toBe(1));
    expect(JSON.parse(apiJson.mock.calls[0][1].body).items[0].table).toEqual({ page: 3, pageSize: 10 });
  });
});
