import { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { createRoute, Link } from '@tanstack/react-router';
import { ArrowLeft, WandSparkles } from 'lucide-react';
import { rootRoute } from '../__root';
import { apiJson } from '@/api/client';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { IconTile } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { MARK_STATUS } from '@/features/chat/ProposalCard';
import { asProposal, countText, decideProposal } from '@/features/chat/proposal';
import { AiQueryWidget } from '@/features/dashboards/AiQueryWidget';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { FilterBar, rangeText } from '@/features/dashboards/FilterBar';
import type { DashboardWidget } from '@/features/dashboards/api';
import { filterStrings as fs, previewStrings as s } from '@/features/dashboards/strings';
import { NO_FILTERS, useDashboardQuery, type DashboardFilters } from '@/features/dashboards/useDashboardQuery';
import type { WidgetSpec } from '@/generated/widget-spec';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { dashboardStrings as ds } from '@/strings';
import { validateChatSearch } from '../chat';
import { followsPeriod } from './$id';

type Mark = 'new' | 'changed' | 'moved' | 'unchanged';

// The API ProposalPreview: the proposal, plus the dashboard as it will be after Apply.
interface Preview {
  widgets: {
    id: string | null;
    spec: WidgetSpec;
    sources?: string[];
    x: number;
    y: number;
    mark: Mark;
    // A widget on an AI query: its SQL, and the step that gives it (null: the dashboard has it already).
    sql?: string | null;
    step?: number | null;
  }[];
  removed: { id: string; spec: WidgetSpec }[];
}

// What the user did on this page: `retry` after a server error, `closed` after an answer that a
// retry cannot change.
type Phase = 'idle' | 'busy' | 'retry' | 'closed';

function BackToChat({ sessionId, quiet = false }: { sessionId?: string; quiet?: boolean }) {
  return (
    <Button asChild variant={quiet ? 'ghost' : 'secondary'}>
      <Link to="/chat" search={sessionId ? { sessionId } : {}}>
        <ArrowLeft aria-hidden="true" className="size-4" strokeWidth={1.75} />
        {s.back}
      </Link>
    </Button>
  );
}

// Read-only: the user arranges widgets after Apply, on the dashboard itself.
export function ProposalPreview({ proposalId, sessionId }: { proposalId: string; sessionId?: string }) {
  const preview = useQuery({
    queryKey: ['approvals', proposalId, 'preview'],
    queryFn: () =>
      apiJson<Preview>(
        `/api/approvals/${encodeURIComponent(proposalId)}/preview${sessionId ? `?sessionId=${sessionId}` : ''}`,
      ),
    retry: false,
    gcTime: 0, // every visit shows the dashboard as it is now, plus the change set
  });
  const [phase, setPhase] = useState<Phase>('idle');
  const [filters, setFilters] = useState<DashboardFilters>(NO_FILTERS);
  const client = useQueryClient();
  const toast = useToast();
  const navigate = previewRoute.useNavigate();
  const proposal = useMemo(() => asProposal(preview.data), [preview.data]);
  // A widget that the change set adds has no ID yet: the grid and the data query need one.
  const placed = useMemo(
    () => (preview.data?.widgets ?? []).map((w, i) => ({ ...w, id: w.id ?? `new-${i}` })),
    [preview.data],
  );
  const widgets: DashboardWidget[] = placed;
  const marks = useMemo(() => new Map(placed.map((w) => [w.id, w.mark])), [placed]);
  const steps = useMemo(() => new Map(placed.map((w) => [w.id, w.step ?? null])), [placed]);
  const data = useDashboardQuery(`preview-${proposalId}`, widgets, filters);
  const period = filters.dateFrom && filters.dateTo ? rangeText({ from: filters.dateFrom, to: filters.dateTo }) : fs.periodAll;

  if (preview.isPending) {
    return (
      <div role="status" className="flex flex-col gap-5">
        <span className="sr-only">{s.loading}</span>
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-20" />
        <Skeleton className="h-96" />
      </div>
    );
  }
  if (preview.isError || !proposal || proposal.status !== 'pending') {
    return (
      <>
        <PageHeader title={s.badge} breadcrumbs={[{ label: ds.listTitle, to: '/dashboards' }, { label: s.badge }]} />
        <div className="flex flex-col items-start gap-4">
          <ErrorState title={s.unavailableTitle} description={s.unavailableText} />
          <BackToChat sessionId={sessionId} />
        </div>
      </>
    );
  }

  async function decide(approve: boolean) {
    setPhase('busy');
    try {
      const response = await decideProposal(proposal!, approve);
      if (!response.ok) {
        // 403, 404 and 409 do not change on a retry; a 5xx may.
        setPhase(response.status >= 500 ? 'retry' : 'closed');
        return;
      }
      if (approve) {
        const dashboard = (await response.json()) as { id: string };
        await client.invalidateQueries({ queryKey: ['dashboards'] });
        toast.success(s.applied);
        await navigate({ to: '/dashboards/$id', params: { id: dashboard.id } });
      } else {
        toast.success(s.discarded);
        await navigate({ to: '/chat', search: sessionId ? { sessionId } : {} });
      }
    } catch {
      setPhase('retry');
    }
  }

  const locked = phase === 'busy' || phase === 'closed';
  return (
    <>
      <PageHeader
        title={proposal.dashboardTitle}
        breadcrumbs={[{ label: ds.listTitle, to: '/dashboards' }, { label: proposal.dashboardTitle }]}
        badges={<Badge status="info">{s.badge}</Badge>}
      />
      <section
        aria-label={s.bannerLabel}
        className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-lg border border-info-border bg-bg-brand-subtle p-4"
      >
        <div className="flex min-w-0 items-center gap-3">
          <IconTile tone="solid" size="md">
            <WandSparkles strokeWidth={1.75} />
          </IconTile>
          <div className="min-w-0">
            <p className="text-label text-text-primary">{s.bannerTitle}</p>
            <p className="mt-0.5 text-caption text-text-secondary">
              {proposal.isNewDashboard && `${s.bannerNew} `}
              {countText(proposal.steps)}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button onClick={() => void decide(true)} disabled={locked}>
            {proposal.isNewDashboard ? s.create : s.apply}
          </Button>
          <Button variant="secondary" onClick={() => void decide(false)} disabled={locked}>
            {s.discard}
          </Button>
          <BackToChat sessionId={sessionId} quiet />
        </div>
      </section>
      {phase === 'retry' && <Alert status="error" title={s.failed} className="mb-6" />}
      {phase === 'closed' && <Alert status="error" title={s.closed} className="mb-6" />}
      {preview.data.removed.length > 0 && (
        <section aria-labelledby="preview-removed" className="mb-6 rounded-lg border border-border-default bg-bg-surface p-4">
          <h2 id="preview-removed" className="text-label text-text-primary">
            {s.removedTitle}
          </h2>
          <ul className="mt-2 flex flex-wrap gap-2">
            {preview.data.removed.map((widget) => (
              <li key={widget.id}>
                <Badge kind="tag" status={MARK_STATUS.removed}>
                  {widget.spec.title}
                </Badge>
              </li>
            ))}
          </ul>
        </section>
      )}
      <FilterBar onChange={setFilters} />
      <DashboardGrid
        dashboardId=""
        widgets={widgets}
        editable={false}
        renderBadge={(widget) => {
          const mark = marks.get(widget.id);
          return mark && mark !== 'unchanged' ? (
            <Badge kind="tag" status={MARK_STATUS[mark]} className="shrink-0">
              {s.marks[mark]}
            </Badge>
          ) : null;
        }}
        renderWidget={(widget) => {
          if (widget.spec.query.ai_query) {
            // The rows of a new or changed AI query come from its step of the proposal: nothing is saved yet.
            const step = steps.get(widget.id) ?? null;
            const source = step === null ? { widgetId: widget.id } : { proposalId, sessionId, step };
            return <AiQueryWidget spec={widget.spec} source={source} sql={widget.sql} hideTitle />;
          }
          const result = data.data?.[widget.id];
          // A missing result after a successful query is a failure, not an endless loading state.
          const status = data.isPending || (data.isFetching && !result) ? 'loading' : !result ? 'error' : 'ready';
          return (
            <WidgetRenderer
              spec={widget.spec}
              data={result ?? { columns: [], rows: [] }}
              hideTitle
              context={followsPeriod(widget.spec.query.metric) ? period : undefined}
              status={status}
              updating={data.isPlaceholderData}
              onRetry={() => void data.refetch()}
              notConnected={result?.notConnected}
            />
          );
        }}
      />
    </>
  );
}

function PreviewPage() {
  return <ProposalPreview proposalId={previewRoute.useParams().proposalId} sessionId={previewRoute.useSearch().sessionId} />;
}

export const previewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/preview/$proposalId',
  // Only the conversation of the proposal, for the server lookup and the way back.
  validateSearch: (search: Record<string, unknown>): { sessionId?: string } => {
    const { sessionId } = validateChatSearch(search);
    return sessionId ? { sessionId } : {};
  },
  component: PreviewPage,
});
