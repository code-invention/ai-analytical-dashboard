import { useMemo, useRef, useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
import { Eye, LayoutGrid, MoreHorizontal, Pencil, Plus, Share2, Sparkles, Trash2 } from 'lucide-react';
import { rootRoute } from '../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { useFreshness, type SourceFreshness } from '@/api/freshness';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Menu, MenuItem } from '@/components/ui/menu';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';
import { AiQueryWidget } from '@/features/dashboards/AiQueryWidget';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { DrilldownPanel, drillTrigger, type DrillTarget } from '@/features/dashboards/DrilldownPanel';
import { FilterBar, rangeText } from '@/features/dashboards/FilterBar';
import { WIDGET_METRICS } from '@/features/dashboards/catalog';
import { DeleteDashboardDialog, RemoveWidgetDialog, RenameDashboardDialog } from '@/features/dashboards/ManageDialogs';
import { ShareDialog } from '@/features/dashboards/ShareDialog';
import { useDashboard, type DashboardWidget } from '@/features/dashboards/api';
import { hiddenByConnector } from '@/features/dashboards/connectorRule';
import {
  NO_FILTERS,
  toGlobalFilters,
  useDashboardQuery,
  type DashboardFilters,
} from '@/features/dashboards/useDashboardQuery';
import { filterStrings as fs, manageStrings as ms } from '@/features/dashboards/strings';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { dashboardStrings as ds, strings } from '@/strings';

// "just now" / "5 min ago" for the newest successful sync; no text while the freshness is unknown.
export function updatedAgo(list: SourceFreshness[] | undefined, now = Date.now()): string | null {
  if (!Array.isArray(list)) return null;
  const times = list.flatMap((f) => (f.lastSuccessAt ? [Date.parse(f.lastSuccessAt)] : [])).filter((n) => !isNaN(n));
  if (times.length === 0) return null;
  const minutes = Math.max(0, Math.floor((now - Math.max(...times)) / 60_000));
  if (minutes < 1) return ds.justNow;
  if (minutes < 60) return ds.minutesAgo(minutes);
  return minutes < 1440 ? ds.hoursAgo(Math.floor(minutes / 60)) : ds.daysAgo(Math.floor(minutes / 1440));
}

// A metric with a time axis follows the date filter: its KPI names the period that it covers.
export const followsPeriod = (metric?: string | null) => WIDGET_METRICS.some((m) => m.key === metric && m.compare);

// `clientFilter`: false on a dashboard that shows no client data, so the client filter does not show.
// `pageCrumbs`: false on a page that the top bar already names in full (the Management Overview).
export function DashboardView({
  id,
  clientFilter = true,
  pageCrumbs = true,
}: {
  id: string;
  clientFilter?: boolean;
  pageCrumbs?: boolean;
}) {
  const dashboard = useDashboard(id);
  const [dialog, setDialog] = useState<'widget' | 'share' | 'rename' | 'delete' | null>(null);
  const [removing, setRemoving] = useState<DashboardWidget | null>(null);
  const [filters, setFilters] = useState<DashboardFilters>(NO_FILTERS);
  const [arrange, setArrange] = useState(false);
  const [drill, setDrill] = useState<DrillTarget | null>(null);
  const drillSeq = useRef(0);
  const freshness = useFreshness();
  const allWidgets = dashboard.data?.widgets;
  const widgets = useMemo(
    () => (allWidgets ?? []).filter((w) => !hiddenByConnector(w, freshness)),
    [allWidgets, freshness.isPending, freshness.isError, freshness.data], // eslint-disable-line react-hooks/exhaustive-deps
  );
  // One batched query with the final widget set: wait until the freshness call has settled.
  const data = useDashboardQuery(id, freshness.isPending ? [] : widgets, filters);
  const updated = updatedAgo(freshness.data);
  const period = filters.dateFrom && filters.dateTo ? rangeText({ from: filters.dateFrom, to: filters.dateTo }) : fs.periodAll;
  if (dashboard.isPending) {
    return (
      <div role="status" className="flex flex-col gap-5">
        <span className="sr-only">{strings.loading}</span>
        <Skeleton className="h-8 w-72" />
        <Skeleton className="h-8 w-96" />
        <div className="grid grid-cols-2 gap-5">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
        <Skeleton className="h-96" />
      </div>
    );
  }
  if (dashboard.isError) return <p role="alert">{strings.loadFailed}</p>;
  return (
    <>
      <PageHeader
        title={dashboard.data.title}
        breadcrumbs={pageCrumbs ? [{ label: ds.listTitle, to: '/dashboards' }, { label: dashboard.data.title }] : undefined}
        meta={updated ? ds.updated(updated) : undefined}
        actions={
          <>
            <Button asChild variant="secondary">
              <Link to="/chat" search={{ dashboardId: id }} aria-label={ds.askAi}>
                <Sparkles aria-hidden="true" className="size-4 text-action-primary" strokeWidth={1.75} />
                {ds.askAiShort}
              </Link>
            </Button>
            {dashboard.data.editable ? (
              <>
                <Button
                  variant={arrange ? 'strong' : 'secondary'}
                  aria-pressed={arrange}
                  onClick={() => setArrange((on) => !on)}
                >
                  <LayoutGrid aria-hidden="true" className="size-4" strokeWidth={1.75} />
                  {ds.arrange}
                </Button>
                <Button variant="secondary" onClick={() => setDialog('share')}>
                  <Share2 aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
                  {ds.share}
                </Button>
                <Button onClick={() => setDialog('widget')}>
                  <Plus aria-hidden="true" className="size-4" strokeWidth={2} />
                  {ds.addWidget}
                </Button>
                <Menu
                  label={ms.more}
                  trigger={<MoreHorizontal aria-hidden="true" className="size-4" />}
                  triggerClassName="inline-flex size-9 items-center justify-center rounded-md border border-border-default bg-bg-surface text-text-primary shadow-xs hover:border-border-strong hover:bg-bg-subtle"
                >
                  <MenuItem onSelect={() => setDialog('rename')}>
                    <Pencil aria-hidden="true" className="size-4" strokeWidth={1.75} />
                    {ms.rename}
                  </MenuItem>
                  <MenuItem onSelect={() => setDialog('delete')}>
                    <Trash2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
                    {ms.delete}
                  </MenuItem>
                </Menu>
              </>
            ) : (
              <Badge kind="tag" className="h-7 gap-1.5 rounded-sm px-2.5">
                <Eye aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
                {ds.viewOnly}
              </Badge>
            )}
          </>
        }
      />
      {/* Before the dialogs: both are fixed at the same level, so the later one paints on top. */}
      {drill && (
        <DrilldownPanel
          key={drill.seq}
          target={drill}
          globalFilters={toGlobalFilters(filters)}
          onClose={() => setDrill(null)}
        />
      )}
      {dialog === 'widget' && <AddWidgetDialog dashboardId={id} onClose={() => setDialog(null)} />}
      {dialog === 'share' && <ShareDialog dashboardId={id} onClose={() => setDialog(null)} />}
      {dialog === 'rename' && (
        <RenameDashboardDialog dashboardId={id} title={dashboard.data.title} onClose={() => setDialog(null)} />
      )}
      {dialog === 'delete' && (
        <DeleteDashboardDialog dashboardId={id} title={dashboard.data.title} onClose={() => setDialog(null)} />
      )}
      {removing && <RemoveWidgetDialog dashboardId={id} widget={removing} onClose={() => setRemoving(null)} />}
      <FilterBar onChange={setFilters} clients={clientFilter} />
      <DashboardGrid
        key={`${id}:${widgets.map((w) => w.id).join(',')}`}
        dashboardId={id}
        widgets={widgets}
        editable={dashboard.data.editable}
        arrange={arrange}
        onRemove={setRemoving}
        renderWidget={(widget) => {
          if (widget.spec.query.ai_query) {
            return (
              <AiQueryWidget
                spec={widget.spec}
                source={{ widgetId: widget.id }}
                sql={widget.sql}
                hideTitle
                filtered={Object.keys(toGlobalFilters(filters)).length > 0}
              />
            );
          }
          const result = data.data?.[widget.id];
          // A missing result after a successful query is a failure, not an endless loading state.
          const status = data.isPending || (data.isFetching && !result) ? 'loading' : !result ? 'error' : 'ready';
          return (
            <>
              {result && result.notApplicable.length > 0 && (
                <p className="mb-2 inline-flex self-start rounded-xs bg-warning-bg px-1.5 py-0.5 text-caption text-warning-fg">
                  {fs.notApplicable}
                </p>
              )}
              <WidgetRenderer
                spec={widget.spec}
                widgetId={widget.id}
                data={result ?? { columns: [], rows: [] }}
                hideTitle
                context={followsPeriod(widget.spec.query.metric) ? period : undefined}
                status={status}
                updating={data.isPlaceholderData}
                onRetry={() => void data.refetch()}
                notConnected={result?.notConnected}
                globalFilters={toGlobalFilters(filters)}
                drill={{
                  clientDimension: widget.spec.query.dimensions?.[0] === 'client',
                  onSelect: (selected, label) =>
                    setDrill({
                      title: widget.spec.title,
                      query: widget.spec.query,
                      ...(selected && { selected }),
                      ...(label && { label }),
                      trigger: drillTrigger(widget.spec.title, selected),
                      seq: ++drillSeq.current,
                    }),
                }}
              />
            </>
          );
        }}
      />
    </>
  );
}

function DashboardPage() {
  return <DashboardView id={dashboardRoute.useParams().id} />;
}

export const dashboardRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/$id',
  component: DashboardPage,
});
