import { COLUMN_TYPES, type ColumnType, type ConfirmColumn, type ProposedColumn, type UploadError } from './api';
import { uploadStrings as s } from './strings';

// The state of one row of the mapping table.
export interface Row {
  index: number;
  header: string;
  name: string;
  type: ColumnType;
  drop: boolean;
  warning: string | null;
}

export const NAME_RULE = /^[a-z][a-z0-9_]{0,62}$/;
export const MAX_FILE_BYTES = 20 * 1024 * 1024;

export const toRows = (columns: ProposedColumn[]): Row[] =>
  columns.map((c) => ({
    index: c.index,
    header: c.header,
    name: c.name,
    type: COLUMN_TYPES.includes(c.type) ? c.type : 'text',
    drop: false,
    warning: c.warning ?? null,
  }));

export interface Problems {
  // Message per column index.
  byColumn: Map<number, string>;
  // A message for the whole table.
  general: string | null;
}

// The confirm rules in one place. A column with a never-store warning may be kept today; if that
// changes, this is the only function to change.
export function validateRows(rows: Row[]): Problems {
  const byColumn = new Map<number, string>();
  const kept = rows.filter((r) => !r.drop);
  const seen = new Map<string, number>();
  for (const r of kept) {
    if (!NAME_RULE.test(r.name)) byColumn.set(r.index, s.nameRule);
    else if (seen.has(r.name)) byColumn.set(r.index, s.nameUnique);
    else seen.set(r.name, r.index);
  }
  return { byColumn, general: kept.length === 0 ? s.keepOne : null };
}

// A dropped column carries its index only: it stores no name and no type.
export const toConfirmBody = (rows: Row[]): ConfirmColumn[] =>
  rows.map((r) => (r.drop ? { index: r.index, drop: true } : { index: r.index, name: r.name, type: r.type, drop: false }));

// A 422 of the API: a field error names its column in `loc` (body, columns, <index>, <field>);
// any other 422 message belongs to the whole table.
export function problemsFromError(error: UploadError): Problems {
  const byColumn = new Map<number, string>();
  for (const f of error.fields) {
    const at = f.loc.indexOf('columns');
    const index = at >= 0 ? Number(f.loc[at + 1]) : NaN;
    if (Number.isInteger(index) && !byColumn.has(index)) byColumn.set(index, f.msg || s.nameRule);
  }
  return { byColumn, general: byColumn.size === 0 ? (error.detail ?? s.confirmFailed) : null };
}
