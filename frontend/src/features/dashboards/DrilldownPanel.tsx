import { useEffect, useId, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { apiJson, ApiError } from '@/api/client';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import type { WidgetQuery } from '@/generated/widget-spec';
import { columnLabel } from '@/strings';
import { ClientLink } from '@/widgets/DrillValues';
import { drillStrings as s, filterStrings as fs } from './strings';

export interface DrillTarget {
  title: string;
  query: WidgetQuery;
  // The dimension value (a UUID); absent for a KPI.
  selected?: string;
  // The name that the widget shows for the selected value: it goes into the panel title.
  label?: string;
  // The element that opened the panel: focus returns to it on close.
  trigger?: HTMLElement | null;
  // Changes with each selection, so the panel starts again and takes focus.
  seq?: number;
}

// The element that opened the panel; a mouse click on a chart bar leaves no focus, so use the value button of the widget.
export function drillTrigger(title: string, selected: string | null): HTMLElement | null {
  const active = document.activeElement;
  if (active instanceof HTMLElement && active !== document.body) return active;
  if (!selected) return null;
  return document.querySelector<HTMLElement>(
    `section[aria-label="${CSS.escape(title)}"] [data-drill-value="${CSS.escape(selected)}"]`,
  );
}

interface DrillResult {
  columns: { name: string; type: string }[];
  rows: unknown[][];
  truncated: boolean;
  rowLimit: number;
  filterNotes: string[];
}

const CLIENT = 'client_id';
// The records of a joined widget (`project_overview`) hold the key of an app in this column. Only the
// record views of the API reach this panel, never an uploaded file, so the name of the app is safe here.
const APP = 'source';
const dayFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const timeFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});
const numberFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

// A cell as a person reads it: a day as "5 Jan 2026", not as an ISO text.
function show(cell: unknown, type: string): string {
  if (typeof cell === 'boolean') return cell ? 'Yes' : 'No';
  if (typeof cell === 'number') return numberFormat.format(cell);
  if (typeof cell === 'string' && type === 'date') {
    const [y, m, d] = cell.split('-').map(Number);
    // Local date parts: `new Date('2026-01-05')` is UTC and can show the day before.
    return y && m && d ? dayFormat.format(new Date(y, m - 1, d)) : cell;
  }
  if (typeof cell === 'string' && type === 'datetime') {
    const time = new Date(cell);
    return isNaN(time.getTime()) ? cell : timeFormat.format(time);
  }
  return String(cell ?? '');
}

// Side panel with the records behind a widget value (REQ-028). Built from the dialog and card patterns.
export function DrilldownPanel({
  target,
  globalFilters,
  onClose,
}: {
  target: DrillTarget;
  globalFilters: unknown;
  onClose: () => void;
}) {
  const titleId = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  // Focus moves into the panel on open and back to the trigger on close.
  useEffect(() => {
    const opener = target.trigger ?? (document.activeElement as HTMLElement | null);
    heading.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !e.defaultPrevented && close.current();
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      opener?.focus();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the host re-creates the panel (key) for a new target
  }, []);

  const records = useQuery({
    queryKey: ['drilldown', target.query, target.selected, globalFilters],
    retry: false,
    queryFn: () =>
      apiJson<DrillResult>('/api/query/drilldown', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: target.query,
          ...(target.selected && { selected: target.selected }),
          globalFilters,
        }),
      }),
  });

  const data = records.data;
  const status = records.error instanceof ApiError ? records.error.status : null;
  // An ID says nothing to a reader: the panel leaves the ID columns out. The client ID stays as a link.
  const shown = (data?.columns ?? []).flatMap((c, at) => (c.type === 'uuid' && c.name !== CLIENT ? [] : [{ ...c, at }]));
  const title = s.title(target.title, target.label);

  return (
    <div
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      className="fixed inset-y-0 right-0 z-30 flex w-full max-w-200 flex-col gap-4 overflow-auto border-l border-border-default bg-bg-surface px-6 pb-6 shadow-lg"
    >
      <div className="sticky top-0 z-10 -mx-6 flex items-center justify-between gap-2 border-b border-border-subtle bg-bg-surface px-6 py-4">
        <h2 id={titleId} ref={heading} tabIndex={-1} className="min-w-0 text-heading-3">
          {title}
        </h2>
        <Button type="button" variant="ghost" size="sm" aria-label={s.close} onClick={onClose} className="size-8 shrink-0 px-0">
          <X aria-hidden="true" className="size-4" />
        </Button>
      </div>
      {records.isPending && (
        <div role="status" aria-busy="true" className="flex flex-col gap-2">
          <span className="sr-only">{s.loading}</span>
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-11 w-full" />
          ))}
        </div>
      )}
      {records.isError && (
        <ErrorState
          title={s.errorTitle}
          description={status === 403 ? s.forbidden : status === 422 ? s.notPossible : s.errorDescription}
          // A 403 or 422 does not change on a retry.
          onRetry={status === 403 || status === 422 ? undefined : () => void records.refetch()}
        />
      )}
      {data?.filterNotes?.some((n) => n.startsWith('filter_not_applicable:')) && (
        <p className="text-caption text-warning-fg">{fs.notApplicable}</p>
      )}
      {data && data.rows.length === 0 && (
        <EmptyState compact headingLevel={3} title={s.emptyTitle} description={s.emptyDescription} />
      )}
      {data && data.rows.length > 0 && (
        <>
          {data.truncated && (
            <p role="status" className="text-caption text-text-muted">
              {s.truncated(data.rowLimit)}
            </p>
          )}
          <div className="overflow-x-auto rounded-lg border border-border-default">
            <table className="w-full text-left text-body">
              <caption className="sr-only">{title}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {shown.map((c) => (
                    <th
                      key={c.name}
                      scope="col"
                      className={`h-9.5 whitespace-nowrap px-4 font-mono text-overline uppercase text-text-muted ${c.type === 'number' ? 'text-right' : ''}`}
                    >
                      {c.name === APP ? s.appColumn : columnLabel(c.name)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row, i) => (
                  <tr key={i} className="h-11 border-t border-border-subtle transition-colors hover:bg-bg-subtle">
                    {shown.map((c) => {
                      const cell = row[c.at];
                      return (
                        <td
                          key={c.name}
                          className={`whitespace-nowrap px-4 ${c.type === 'number' ? 'text-right font-mono tabular-nums' : ''}`}
                        >
                          {c.name === CLIENT ? (
                            cell ? (
                              <ClientLink id={String(cell)} label={String(cell)} />
                            ) : (
                              ''
                            )
                          ) : c.name === APP && typeof cell === 'string' ? (
                            (s.apps[cell] ?? cell)
                          ) : (
                            show(cell, c.type)
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
