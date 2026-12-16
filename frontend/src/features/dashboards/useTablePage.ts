import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import type { Cell, QueryResult } from '@/widgets/types';

export interface TablePageParams {
  widgetId: string;
  query: unknown;
  globalFilters: unknown;
  page: number; // 1-based, as the API
  pageSize: number;
  sort?: { column: string; direction: 'asc' | 'desc' };
  filter: string;
}

export interface TablePage {
  rows: Cell[][];
  // The key of each row of the page, as in the batch result.
  rowKeys: QueryResult['rowKeys'];
  totalRows: number;
}

// One page of a large table result: the server sorts, filters and pages (REQ-025).
// The old page stays on screen while the next one loads.
export function useTablePage({ widgetId, query, globalFilters, page, pageSize, sort, filter }: TablePageParams) {
  return useQuery({
    queryKey: ['table-page', widgetId, query, globalFilters, page, pageSize, sort, filter],
    placeholderData: keepPreviousData,
    retry: false,
    queryFn: async (): Promise<TablePage> => {
      const { results } = await apiJson<{ results: { rows: Cell[][]; rowKeys?: QueryResult['rowKeys']; totalRows?: number }[] }>('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          items: [{ widgetId, query, table: { page, pageSize, ...(sort && { sort }), ...(filter && { filter }) } }],
          globalFilters,
        }),
      });
      const [result] = results;
      return { rows: result.rows, rowKeys: result.rowKeys, totalRows: result.totalRows ?? result.rows.length };
    },
  });
}
