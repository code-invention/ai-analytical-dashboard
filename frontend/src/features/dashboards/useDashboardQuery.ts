import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import type { QueryResult } from '@/widgets/types';
import type { DashboardWidget } from './api';

export interface DashboardFilters {
  dateFrom: string;
  dateTo: string;
  clientIds: string[];
}

export const NO_FILTERS: DashboardFilters = {
  dateFrom: '',
  dateTo: '',
  clientIds: [],
};

export interface WidgetResult extends QueryResult {
  // Names of filters the widget cannot apply, e.g. "client" (from `filter_not_applicable:client`).
  notApplicable: string[];
  // True when the source never synced: every freshness entry is `not_connected`.
  notConnected: boolean;
}

interface ApiResult {
  widgetId: string;
  columns: { name: string }[];
  rows: QueryResult['rows'];
  rowKeys?: QueryResult['rowKeys'];
  compareRows?: QueryResult['compareRows'];
  totalRows?: number;
  filterNotes: string[];
  freshness?: { status: string }[];
}

const PREFIX = 'filter_not_applicable:';

// The same body goes to the data query and to the CSV export (REQ-025).
export const toGlobalFilters = (filters: DashboardFilters) => ({
  ...(filters.dateFrom && { dateFrom: filters.dateFrom }),
  ...(filters.dateTo && { dateTo: filters.dateTo }),
  ...(filters.clientIds.length > 0 && { clientIds: filters.clientIds }),
});

// One batched POST for all widgets; empty filter fields are left out of the body.
export function useDashboardQuery(dashboardId: string, widgets: DashboardWidget[], filters: DashboardFilters) {
  return useQuery({
    queryKey: ['dashboards', dashboardId, 'data', widgets.map((w) => [w.id, w.spec.query]), filters],
    enabled: widgets.length > 0,
    // Keep the last result while a changed filter loads, so a table keeps its own filter, grouping and page state (REQ-025).
    placeholderData: keepPreviousData,
    retry: false,
    queryFn: async () => {
      const globalFilters = toGlobalFilters(filters);
      const { results } = await apiJson<{ results: ApiResult[] }>('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          items: widgets.map((w) => ({
            widgetId: w.id,
            query: w.spec.query,
          })),
          globalFilters,
        }),
      });
      const byWidget: Record<string, WidgetResult> = {};
      for (const r of results) {
        byWidget[r.widgetId] = {
          columns: r.columns.map((c) => c.name),
          rows: r.rows,
          rowKeys: r.rowKeys,
          compareRows: r.compareRows,
          compareNeedsRange: r.filterNotes.includes('compare_needs_date_range'),
          compareNotSupported: r.filterNotes.includes('compare_not_supported'),
          totalRows: r.totalRows,
          notApplicable: r.filterNotes.filter((n) => n.startsWith(PREFIX)).map((n) => n.slice(PREFIX.length)),
          notConnected: !!r.freshness?.length && r.freshness.every((f) => f.status === 'not_connected'),
        };
      }
      return byWidget;
    },
  });
}
