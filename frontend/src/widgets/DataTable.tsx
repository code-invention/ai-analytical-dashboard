import { useEffect, useMemo, useState } from 'react';
import {
  aggregationFns,
  createExpandedRowModel,
  createFilteredRowModel,
  createGroupedRowModel,
  createPaginatedRowModel,
  createSortedRowModel,
  filterFns,
  sortFns,
  stockFeatures,
  useTable,
  type ColumnDef,
  type Row,
} from '@tanstack/react-table';
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { apiFetch } from '@/api/client';
import { tableStrings as s } from '@/strings';
import { ClientLink, type Drill } from './DrillValues';
import { drillStrings as ds } from '@/features/dashboards/strings';
import { EmptyWidget } from './WidgetStates';
import type { Cell, QueryResult } from './types';

const PAGE_SIZE = 10;
const features = {
  ...stockFeatures,
  filterFns,
  sortFns,
  aggregationFns,
  filteredRowModel: createFilteredRowModel(),
  sortedRowModel: createSortedRowModel(),
  groupedRowModel: createGroupedRowModel(),
  expandedRowModel: createExpandedRowModel(),
  paginatedRowModel: createPaginatedRowModel(),
};

// What the export endpoint needs to reproduce the table: the widget query and the global filters (REQ-025).
export interface ExportRequest {
  query: unknown;
  globalFilters: unknown;
}

// The table's own filter and sort, in the shape of `POST /api/query/export`.
interface TableView {
  tableFilter?: string;
  sort?: { column: string; direction: 'asc' | 'desc' };
}

export const exportFileName = (title: string) => `${title.replace(/[^\p{L}\p{N} _-]/gu, '-') || 'export'}.csv`;

async function downloadCsv(request: ExportRequest & TableView, title: string) {
  const response = await apiFetch('/api/query/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error(s.exportFailed);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = exportFileName(title);
  // Firefox starts a download only from a link that is in the document.
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Revoke late, so that the browser has read the file.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const splitNatural = (text: string) => text.toLowerCase().split(/(\d+)/);

// One sort order for the screen and the CSV file; the rules are in `backend/src/aiad/metrics/table_rules.py`.
// Null cells come last in both directions: the column sets `sortUndefined: 'last'` and null reads as undefined.
export function compareCells(a: Cell, b: Cell): number {
  const aNum = typeof a === 'number';
  const bNum = typeof b === 'number';
  if (aNum || bNum) return aNum && bNum ? (a < b ? -1 : a > b ? 1 : 0) : aNum ? -1 : 1;
  const x = splitNatural(String(a));
  const y = splitNatural(String(b));
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    // Even positions are text, odd positions are digit runs.
    const [p, q] = i % 2 ? [BigInt(x[i]), BigInt(y[i])] : [x[i], y[i]];
    if (p !== q) return p < q ? -1 : 1;
  }
  return x.length - y.length;
}

const sortCells = (rowA: Row<typeof features, Cell[]>, rowB: Row<typeof features, Cell[]>, id: string) =>
  compareCells(rowA.getValue<Cell>(id), rowB.getValue<Cell>(id));

const control =
  'h-9 rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary';

export function DataTable({
  data,
  caption,
  exportRequest,
  drill,
}: {
  data: QueryResult;
  caption: string;
  exportRequest?: ExportRequest;
  drill?: Drill;
}) {
  const [filter, setFilter] = useState('');
  const [groupBy, setGroupBy] = useState('');
  const [exportState, setExportState] = useState<'idle' | 'busy' | 'failed'>('idle');
  // A column is numeric when every filled cell is a number: it aligns right in the mono font.
  const numeric = useMemo(
    () => data.columns.map((_, j) => data.rows.every((r) => r[j] == null || typeof r[j] === 'number')),
    [data],
  );
  const columns = useMemo<ColumnDef<typeof features, Cell[]>[]>(
    () =>
      data.columns.map((header, j) => ({
        id: String(j),
        header,
        accessorFn: (row) => row[j] ?? undefined,
        sortFn: sortCells,
        sortUndefined: 'last',
      })),
    [data.columns],
  );
  // A stable object: a new one per render would be published as a state change.
  const state = useMemo(() => ({ globalFilter: filter, grouping: groupBy ? [groupBy] : [] }), [filter, groupBy]);
  const table = useTable(
    {
      features,
      columns,
      data: data.rows,
      globalFilterFn: 'includesString',
      // Keep the header order equal to the cell order when a column is grouped.
      groupedColumnMode: false,
      initialState: { pagination: { pageIndex: 0, pageSize: PAGE_SIZE } },
      state,
    },
    (slice) => slice,
  );
  // New data (a refetch with fewer rows) must not leave the table on a page that no longer exists.
  // eslint-disable-next-line react-hooks/exhaustive-deps -- `table` changes with every state update
  useEffect(() => table.setPageIndex(0), [data.rows]);
  if (data.rows.length === 0) return <EmptyWidget />;

  const rows = table.getRowModel().rows;
  const total = table.getPrePaginatedRowModel().rows.length;
  const { pageIndex } = table.state.pagination;
  const pages = Math.max(1, table.getPageCount());
  const exportCsv = async () => {
    if (!exportRequest) return;
    setExportState('busy');
    try {
      const sort = table.state.sorting[0];
      await downloadCsv(
        {
          ...exportRequest,
          ...(filter && { tableFilter: filter }),
          ...(sort && {
            sort: {
              column: data.columns[Number(sort.id)],
              direction: sort.desc ? 'desc' : 'asc',
            },
          }),
        },
        caption,
      );
      setExportState('idle');
    } catch {
      setExportState('failed');
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="search"
          aria-label={s.filter}
          placeholder={s.filter}
          value={filter}
          maxLength={200}
          onChange={(e) => setFilter(e.target.value)}
          className={control}
        />
        <select aria-label={s.groupBy} value={groupBy} onChange={(e) => setGroupBy(e.target.value)} className={control}>
          <option value="">{s.noGroup}</option>
          {columns.map((c) => (
            <option key={c.id} value={c.id}>
              {String(c.header)}
            </option>
          ))}
        </select>
        {exportRequest && (
          <Button variant="secondary" size="md" loading={exportState === 'busy'} onClick={() => void exportCsv()}>
            {s.exportCsv}
          </Button>
        )}
        {exportState === 'failed' && (
          <p role="alert" className="text-caption text-error-fg">
            {s.exportFailed}
          </p>
        )}
      </div>
      <div className="overflow-x-auto rounded-lg border border-border-default">
        <table className="w-full text-left text-body">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="bg-bg-subtle">
              {table.getHeaderGroups()[0]?.headers.map((h) => {
                const i = Number(h.column.id);
                const sorted = h.column.getIsSorted();
                return (
                  <th
                    key={h.id}
                    scope="col"
                    aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined}
                    className={`h-11 px-4 font-mono text-caption font-medium uppercase text-text-muted ${numeric[i] ? 'text-right' : ''}`}
                  >
                    <button
                      type="button"
                      onClick={h.column.getToggleSortingHandler()}
                      className="inline-flex items-center gap-1 uppercase focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
                    >
                      {data.columns[i]}
                      {sorted === 'asc' && <ArrowUp aria-hidden size={14} />}
                      {sorted === 'desc' && <ArrowDown aria-hidden size={14} />}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={data.columns.length} className="h-11 px-4 text-text-muted">
                  {s.noMatch}
                </td>
              </tr>
            )}
            {rows.map((row) => {
              const grouped = row.getIsGrouped();
              const value = grouped ? String(row.getGroupingValue(row.groupingColumnId ?? '') ?? '') : '';
              return (
                <tr key={row.id} className="h-11 border-t border-border-subtle hover:bg-bg-subtle">
                  {grouped ? (
                    <td colSpan={data.columns.length} className="px-4 font-medium">
                      <button
                        type="button"
                        aria-expanded={row.getIsExpanded()}
                        onClick={row.getToggleExpandedHandler()}
                        className="inline-flex items-center gap-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
                      >
                        {row.getIsExpanded() ? (
                          <ChevronDown aria-hidden size={16} />
                        ) : (
                          <ChevronRight aria-hidden size={16} />
                        )}
                        {s.group(value, row.subRows.length)}
                      </button>
                    </td>
                  ) : (
                    row.original.map((cell, j) => (
                      <td key={j} className={`px-4 ${numeric[j] ? 'text-right font-mono tabular-nums' : ''}`}>
                        {drill && j === 0 && cell != null ? (
                          <span className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              aria-label={ds.showRecords(String(cell))}
                              onClick={() => drill.onSelect(String(cell))}
                              className="underline decoration-dotted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
                            >
                              {cell}
                            </button>
                            {drill.clientDimension && <ClientLink id={String(cell)} label={String(cell)} />}
                          </span>
                        ) : (
                          (cell ?? '')
                        )}
                      </td>
                    ))
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {total > PAGE_SIZE && (
        <nav aria-label={caption} className="flex items-center justify-between text-caption text-text-secondary">
          <span aria-live="polite">{s.page(pageIndex + 1, pages)}</span>
          <span className="flex gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={!table.getCanPreviousPage()}
              onClick={() => table.previousPage()}
            >
              {s.previous}
            </Button>
            <Button variant="secondary" size="sm" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>
              {s.next}
            </Button>
          </span>
        </nav>
      )}
    </div>
  );
}
