import { useEffect, useId, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { apiJson, ApiError } from '@/api/client';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import type { WidgetQuery } from '@/generated/widget-spec';
import { ClientLink } from '@/widgets/DrillValues';
import { drillStrings as s, filterStrings as fs } from './strings';

export interface DrillTarget {
  title: string;
  query: WidgetQuery;
  // The dimension value (a UUID); absent for a KPI.
  selected?: string;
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

const show = (cell: unknown) => (typeof cell === 'boolean' ? (cell ? 'Yes' : 'No') : String(cell ?? ''));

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
  const clientAt = data?.columns.findIndex((c) => c.name === 'client_id') ?? -1;

  return (
    <div
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      className="fixed inset-y-0 right-0 z-10 flex w-full max-w-160 flex-col gap-4 overflow-auto border-l border-border-default bg-bg-surface p-6 shadow-lg"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 id={titleId} ref={heading} tabIndex={-1} className="text-heading-2">
          {s.title(target.title)}
        </h2>
        <Button type="button" variant="ghost" size="sm" aria-label={s.close} onClick={onClose}>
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
              <caption className="sr-only">{s.title(target.title)}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {data.columns.map((c) => (
                    <th
                      key={c.name}
                      scope="col"
                      className="h-11 px-4 font-mono text-caption font-medium uppercase text-text-muted"
                    >
                      {c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row, i) => (
                  <tr key={i} className="h-11 border-t border-border-subtle">
                    {row.map((cell, j) => (
                      <td key={j} className="px-4">
                        {j === clientAt && cell ? <ClientLink id={String(cell)} label={String(cell)} /> : show(cell)}
                      </td>
                    ))}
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
