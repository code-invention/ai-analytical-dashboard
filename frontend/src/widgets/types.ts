export type Cell = string | number | null;

// Rows as returned by POST /api/query (ADR-012): first column is the dimension, the others are values.
export interface QueryResult {
  columns: string[];
  rows: Cell[][];
  // The same columns over the comparison period; set when the KPI query has compare_to (REQ-034).
  compareRows?: Cell[][] | null;
  // True when the API could not build the comparison: the widget has no date range (REQ-034).
  compareNeedsRange?: boolean;
  // True when the metric has no time axis, so it cannot be compared (REQ-034).
  compareNotSupported?: boolean;
  // Rows that match, all pages: set when the result holds only a part of them (REQ-025).
  totalRows?: number;
}
