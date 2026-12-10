export type Cell = string | number | null;

// Rows as returned by POST /api/query (ADR-012): first column is the dimension, the others are values.
export interface QueryResult {
  columns: string[];
  rows: Cell[][];
  // Rows that match, all pages: set when the result holds only a part of them (REQ-025).
  totalRows?: number;
}
