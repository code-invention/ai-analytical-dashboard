export type Cell = string | number | null;

// Rows as returned by POST /api/query (ADR-012): first column is the dimension, the others are values.
export interface QueryResult {
  columns: string[];
  rows: Cell[][];
  // The ID of the dimension value of each row; the first cell then holds its name. An entry is null
  // when the row has no ID (the hours of people in no team). Not set: the first cell is the value itself.
  rowKeys?: (string | null)[] | null;
  // The same columns over the comparison period; set when the KPI query has compare_to (REQ-034).
  compareRows?: Cell[][] | null;
  // True when the API could not build the comparison: the widget has no date range (REQ-034).
  compareNeedsRange?: boolean;
  // True when the metric has no time axis, so it cannot be compared (REQ-034).
  compareNotSupported?: boolean;
  // Rows that match, all pages: set when the result holds only a part of them (REQ-025).
  totalRows?: number;
}

// What the API takes for a row (drill-down, Client 360): its key, or the first cell of a result without keys.
// `undefined`: the row has nothing to open.
export function rowKey(data: Pick<QueryResult, 'rows' | 'rowKeys'>, index: number): string | undefined {
  const key = data.rowKeys ? data.rowKeys[index] : data.rows[index]?.[0];
  return key == null || key === '' ? undefined : String(key);
}
