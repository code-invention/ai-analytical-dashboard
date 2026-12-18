import { useState } from 'react';
import { createPortal } from 'react-dom';
import { useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { WidgetSpec } from '@/generated/widget-spec';
import { toQueryResult, type ApiQueryResult } from '@/widgets/query-result';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { Dialog, dialogFooter } from './Dialog';
import { aiQueryStrings as s, filterStrings as fs } from './strings';

// The API sends at most this number of rows for a widget on an AI query.
const ROW_LIMIT = 500;

// Where the rows come from. The browser never sends the SQL: it names a saved widget, a step of a
// pending proposal, or a chart of a chat answer, and the server runs the SQL that it holds for that
// reference (REQ-037).
export type AiQuerySource =
  | { widgetId: string }
  | { proposalId: string; sessionId?: string; step: number }
  | { chartId: string; sessionId: string };

export function aiQueryPath(source: AiQuerySource): string {
  if ('widgetId' in source) return `/api/widgets/${encodeURIComponent(source.widgetId)}/ai-query`;
  if ('chartId' in source)
    return `/api/chat/sessions/${encodeURIComponent(source.sessionId)}/charts/${encodeURIComponent(source.chartId)}/ai-query`;
  const session = source.sessionId ? `?sessionId=${encodeURIComponent(source.sessionId)}` : '';
  return `/api/approvals/${encodeURIComponent(source.proposalId)}/steps/${source.step}/ai-query${session}`;
}

interface Props {
  spec: WidgetSpec;
  source: AiQuerySource;
  // The SQL, for "Show query". Not set: the link does not show.
  sql?: string | null;
  // The host already shows the title as the widget heading (dashboard grid).
  hideTitle?: boolean;
  // True while the dashboard has a filter: the filters do not change an AI query, so the widget says so.
  filtered?: boolean;
}

// A widget on a query of the AI. It has its own request, and it always shows the mark.
export function AiQueryWidget({ spec, source, sql, hideTitle = false, filtered = false }: Props) {
  const path = aiQueryPath(source);
  const result = useQuery({
    // Under `dashboards`, so the rows load again after Apply. The SQL is in the key: a changed query is a new result.
    queryKey: ['dashboards', 'ai-query', path, sql ?? null],
    queryFn: async () => {
      const body = await apiJson<Omit<ApiQueryResult, 'widgetId'> & { truncated?: boolean }>(path);
      return { data: toQueryResult(body), truncated: body.truncated === true };
    },
    retry: false,
  });
  const [open, setOpen] = useState(false);

  return (
    // In a dashboard frame the mark takes its height first, and the widget fills what is left:
    // a chart that took the full height of the frame would end below it.
    <div className={hideTitle ? 'flex min-h-full flex-col' : undefined}>
      <p className="mb-2 flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1">
        <Badge kind="tag" status="warning">
          {s.mark}
        </Badge>
        {filtered && (
          <span className="rounded-xs bg-warning-bg px-1.5 py-0.5 text-caption text-warning-fg">{fs.notApplicable}</span>
        )}
        {sql && (
          <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(true)}>
            {s.showQuery}
          </Button>
        )}
      </p>
      {/* A grid stretches its one item, so the widget gets a height that a chart can fill. */}
      <div className={hideTitle ? 'grid min-h-0 flex-1' : undefined}>
        <WidgetRenderer
          spec={spec}
          data={result.data?.data ?? { columns: [], rows: [] }}
          hideTitle={hideTitle}
          status={result.isPending ? 'loading' : result.isError ? 'error' : 'ready'}
          onRetry={() => void result.refetch()}
        />
      </div>
      {result.data?.truncated && (
        <p className="mt-2 shrink-0 text-caption text-text-secondary">{s.truncated(ROW_LIMIT)}</p>
      )}
      {open &&
        sql &&
        // A grid item has a CSS transform, which would hold a fixed dialog inside the widget.
        createPortal(
          <Dialog title={s.queryTitle(spec.title)} onClose={() => setOpen(false)} size="lg">
            {/* Only a saved widget passed an approval. */}
            <p className="text-body text-text-secondary">{'widgetId' in source ? s.queryText : s.queryTextNew}</p>
            {/* The text wraps and the dialog scrolls: no second scroll region inside it. */}
            <pre className="mt-4 whitespace-pre-wrap break-words rounded-md border border-border-default bg-bg-subtle p-3 font-mono text-caption text-text-primary">
              {sql}
            </pre>
            <div className={`mt-6 ${dialogFooter}`}>
              <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
                {s.close}
              </Button>
            </div>
          </Dialog>,
          document.body,
        )}
    </div>
  );
}
