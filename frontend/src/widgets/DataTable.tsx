import { useEffect, useId, useMemo, useRef, useState } from 'react';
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
  type PaginationState,
  type SortingState,
} from '@tanstack/react-table';
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, ChevronsUpDown, Download, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { apiFetch } from '@/api/client';
import { columnLabel, tableStrings as s } from '@/strings';
import { ClientLink, type Drill } from './DrillValues';
import { drillStrings as ds } from '@/features/dashboards/strings';
import { useTablePage } from '@/features/dashboards/useTablePage';
import { CellContent, NameMark } from './TableCell';
import { EmptyWidget } from './WidgetStates';
import { rowKey, type Cell, type QueryResult } from './types';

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
  'h-8 rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary shadow-xs hover:border-border-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary';

// The state of a large table, which lives in the parent: the server does the work (REQ-025).
interface ServerState {
  totalRows: number;
  pageIndex: number;
  onPage: (index: number) => void;
  sorting: SortingState;
  onSorting: (next: SortingState) => void;
  filter: string;
  onFilter: (text: string) => void;
  updating: boolean;
  // Set when the page request failed: the table shows an alert, not rows of another page.
  error?: { retry: () => Promise<{ isError: boolean }> };
}

interface TableProps {
  data: QueryResult;
  caption: string;
  exportRequest?: ExportRequest;
  drill?: Drill;
}

// More rows than the result holds: sort, filter and paging go to the API (REQ-025).
export function DataTable(props: TableProps & { widgetId?: string }) {
  const { data, widgetId, exportRequest } = props;
  if (widgetId && exportRequest && data.totalRows !== undefined && data.totalRows > data.rows.length) {
    return <ServerTable {...props} widgetId={widgetId} exportRequest={exportRequest} totalRows={data.totalRows} />;
  }
  return <TableBody {...props} />;
}

type Updater<T> = T | ((old: T) => T);

const FILTER_DELAY_MS = 300;

function ServerTable({
  widgetId,
  totalRows,
  exportRequest,
  ...props
}: TableProps & {
  widgetId: string;
  exportRequest: ExportRequest;
  totalRows: number;
}) {
  const { data } = props;
  const [sorting, setSorting] = useState<SortingState>([]);
  const [filter, setFilter] = useState('');
  const [sentFilter, setSentFilter] = useState('');
  const filtersKey = JSON.stringify(exportRequest.globalFilters);
  // A changed global filter goes back to page 1: a page of an older filter set does not count.
  const [pageState, setPageState] = useState({ key: filtersKey, index: 0 });
  const pageIndex = pageState.key === filtersKey ? pageState.index : 0;
  const setPageIndex = (index: number) => setPageState({ key: filtersKey, index });
  // The filter text waits for the last key press. Only a real change of the text goes back to page 1.
  const sentRef = useRef('');
  useEffect(() => {
    const timer = setTimeout(() => {
      const next = filter.trim();
      if (next === sentRef.current) return;
      sentRef.current = next;
      setSentFilter(next);
      setPageState({ key: filtersKey, index: 0 });
    }, FILTER_DELAY_MS);
    return () => clearTimeout(timer);
  }, [filter, filtersKey]);
  const sort = sorting[0];
  const page = useTablePage({
    widgetId,
    query: exportRequest.query,
    globalFilters: exportRequest.globalFilters,
    page: pageIndex + 1,
    pageSize: PAGE_SIZE,
    sort: sort && {
      column: data.columns[Number(sort.id)],
      direction: sort.desc ? 'desc' : 'asc',
    },
    filter: sentFilter,
  });
  // Until the first page arrives, the first rows of the batch result stand in. After an error they do not.
  const shown = page.isError
    ? { rows: [], rowKeys: null }
    : (page.data ?? { rows: data.rows.slice(0, PAGE_SIZE), rowKeys: data.rowKeys?.slice(0, PAGE_SIZE) });
  return (
    <TableBody
      {...props}
      exportRequest={exportRequest}
      data={{ columns: data.columns, rows: shown.rows, rowKeys: shown.rowKeys }}
      server={{
        totalRows: page.data?.totalRows ?? totalRows,
        pageIndex,
        onPage: setPageIndex,
        sorting,
        onSorting: (next) => {
          setSorting(next);
          setPageIndex(0);
        },
        filter,
        onFilter: setFilter,
        updating: page.isFetching,
        error: page.isError ? { retry: page.refetch } : undefined,
      }}
    />
  );
}

function TableBody({ data, caption, exportRequest, drill, server }: TableProps & { server?: ServerState }) {
  const [localFilter, setLocalFilter] = useState('');
  const filter = server ? server.filter : localFilter;
  const setFilter = server ? server.onFilter : setLocalFilter;
  const groupOffId = useId();
  const regionRef = useRef<HTMLDivElement>(null);
  const [groupBy, setGroupBy] = useState('');
  const [exportState, setExportState] = useState<'idle' | 'busy' | 'failed'>('idle');
  // A column is numeric when every filled cell is a number: it aligns right in the mono font.
  const numeric = useMemo(
    () => data.columns.map((_, j) => data.rows.every((r) => r[j] == null || typeof r[j] === 'number')),
    [data],
  );
  const columns = useMemo<ColumnDef<typeof features, Cell[]>[]>(
    () =>
      data.columns.map((name, j) => ({
        id: String(j),
        header: columnLabel(name),
        accessorFn: (row) => row[j] ?? undefined,
        sortFn: sortCells,
        sortUndefined: 'last',
      })),
    [data.columns],
  );
  // A stable object: a new one per render would be published as a state change.
  const isServer = !!server;
  const serverSorting = server?.sorting;
  const serverPageIndex = server?.pageIndex;
  const state = useMemo(
    () => ({
      // The server filters: the table must not filter again.
      globalFilter: isServer ? '' : filter,
      grouping: groupBy && !isServer ? [groupBy] : [],
      ...(serverSorting && {
        sorting: serverSorting,
        pagination: { pageIndex: serverPageIndex ?? 0, pageSize: PAGE_SIZE },
      }),
    }),
    [filter, groupBy, isServer, serverSorting, serverPageIndex],
  );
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
      ...(server && {
        manualPagination: true,
        manualSorting: true,
        manualFiltering: true,
        rowCount: server.totalRows,
        onSortingChange: (u: Updater<SortingState>) =>
          server.onSorting(typeof u === 'function' ? u(server.sorting) : u),
        onPaginationChange: (u: Updater<PaginationState>) =>
          server.onPage(
            (typeof u === 'function' ? u({ pageIndex: server.pageIndex, pageSize: PAGE_SIZE }) : u).pageIndex,
          ),
      }),
    },
    (slice) => slice,
  );
  // New data (a refetch with fewer rows) must not leave the table on a page that no longer exists.
  useEffect(() => {
    if (!isServer) table.setPageIndex(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `table` changes with every state update
  }, [data.rows]);
  if (data.rows.length === 0 && !server) return <EmptyWidget />;

  const rows = table.getRowModel().rows;
  const total = server ? server.totalRows : table.getPrePaginatedRowModel().rows.length;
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
          ...(filter.trim() && { tableFilter: filter.trim() }),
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
    <div
      ref={regionRef}
      tabIndex={server ? -1 : undefined}
      className={server ? 'flex flex-col gap-3 focus:outline-none' : 'flex flex-col gap-3'}
      aria-busy={server?.updating || undefined}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="relative min-w-36 max-w-56 flex-1">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-text-muted"
            strokeWidth={1.75}
          />
          <input
            type="search"
            aria-label={s.filter}
            placeholder={s.filter}
            value={filter}
            maxLength={200}
            onChange={(e) => setFilter(e.target.value)}
            className={`${control} w-full pl-8`}
          />
        </span>
        <select
          aria-label={s.groupBy}
          value={groupBy}
          disabled={!!server}
          aria-describedby={server ? groupOffId : undefined}
          onChange={(e) => setGroupBy(e.target.value)}
          className={
            server ? `${control} cursor-not-allowed border-border-subtle bg-bg-subtle text-text-disabled` : control
          }
        >
          <option value="">{s.noGroup}</option>
          {columns.map((c) => (
            <option key={c.id} value={c.id}>
              {String(c.header)}
            </option>
          ))}
        </select>
        {server && (
          <p id={groupOffId} className="text-caption text-text-secondary">
            {s.groupOff}
          </p>
        )}
        {exportRequest && (
          <Button
            variant="secondary"
            size="sm"
            loading={exportState === 'busy'}
            onClick={() => void exportCsv()}
            className="ml-auto h-8 px-3"
          >
            <Download aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
            {s.exportCsv}
          </Button>
        )}
        {exportState === 'failed' && (
          <p role="alert" className="text-caption text-error-fg">
            {s.exportFailed}
          </p>
        )}
      </div>
      {server?.error ? (
        <ErrorState
          title={s.pageFailed}
          description={s.pageFailedHint}
          onRetry={() =>
            void server.error?.retry().then((r) => {
              // The alert goes away on success: keep the focus inside the table.
              if (!r.isError) regionRef.current?.focus();
            })
          }
        />
      ) : (
        <div className="@container overflow-x-auto rounded-lg border border-border-default">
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
                      className={`h-9.5 whitespace-nowrap px-4 font-mono text-overline uppercase text-text-muted ${numeric[i] ? 'text-right' : ''}`}
                    >
                      <button
                        type="button"
                        onClick={h.column.getToggleSortingHandler()}
                        className={`group/sort inline-flex items-center gap-1 rounded-xs uppercase hover:text-text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary ${sorted ? 'text-text-primary' : ''}`}
                      >
                        {columnLabel(data.columns[i])}
                        {sorted === 'asc' && <ArrowUp aria-hidden size={14} />}
                        {sorted === 'desc' && <ArrowDown aria-hidden size={14} />}
                        {/* A quiet hint that the column sorts; it shows on hover and on keyboard focus. */}
                        {!sorted && (
                          <ChevronsUpDown
                            aria-hidden
                            size={14}
                            className="opacity-0 group-hover/sort:opacity-100 group-focus-visible/sort:opacity-100"
                          />
                        )}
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
                // The first cell shows the name; the key opens the records and Client 360.
                const key = grouped ? undefined : rowKey(data, row.index);
                return (
                  <tr key={row.id} className="h-11 border-t border-border-subtle transition-colors hover:bg-bg-subtle">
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
                        <td key={j} className={`whitespace-nowrap px-4 ${numeric[j] ? 'text-right font-mono tabular-nums' : ''}`}>
                          {drill && j === 0 && key !== undefined ? (
                            <span className="inline-flex items-center gap-2.5">
                              <NameMark column={data.columns[0]} cell={cell} />
                              <button
                                type="button"
                                aria-label={ds.showRecords(String(cell ?? key))}
                                onClick={() => drill.onSelect(key, String(cell ?? key))}
                                className="rounded-xs font-medium underline decoration-border-strong decoration-dotted underline-offset-4 hover:text-text-link hover:decoration-current focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
                              >
                                {cell ?? key}
                              </button>
                              {drill.clientDimension && <ClientLink id={key} label={String(cell ?? key)} />}
                            </span>
                          ) : j === 0 && !numeric[0] ? (
                            <span className="inline-flex items-center gap-2.5">
                              <NameMark column={data.columns[0]} cell={cell} />
                              {cell ?? ''}
                            </span>
                          ) : (
                            <CellContent column={data.columns[j]} cell={cell} />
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
      )}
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
