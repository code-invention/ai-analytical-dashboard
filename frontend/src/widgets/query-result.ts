import type { QueryResult } from './types';

// One result of POST /api/query, as the API sends it: each column is an object, not a string.
export interface ApiQueryResult {
  widgetId: string;
  columns: { name: string }[];
  rows: QueryResult['rows'];
  compareRows?: QueryResult['compareRows'];
  totalRows?: number;
  filterNotes?: string[];
}

// The only place that turns an API result into widget data, so every caller handles the same shape.
export function toQueryResult(r: Omit<ApiQueryResult, 'widgetId'>): QueryResult {
  return {
    columns: r.columns.map((c) => c.name),
    rows: r.rows,
    compareRows: r.compareRows,
    compareNeedsRange: !!r.filterNotes?.includes('compare_needs_date_range'),
    compareNotSupported: !!r.filterNotes?.includes('compare_not_supported'),
    totalRows: r.totalRows,
  };
}
