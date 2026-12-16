import { useMemo, useRef, useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
import { MoreHorizontal } from 'lucide-react';
import { rootRoute } from '../__root';
import { PageHeader } from '@/components/shell/PageHeader';
import { useFreshness, type SourceFreshness } from '@/api/freshness';
import { Button } from '@/components/ui/button';
import { Menu, MenuItem } from '@/components/ui/menu';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { DrilldownPanel, drillTrigger, type DrillTarget } from '@/features/dashboards/DrilldownPanel';
import { FilterBar } from '@/features/dashboards/FilterBar';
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

// `clientFilter`: false on a dashboard that shows no client data, so the client filter does not show.
export function DashboardView({ id, clientFilter = true }: { id: string; clientFilter?: boolean }) {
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
  if (dashboard.isPending) return <p role="status">{strings.loading}</p>;
  if (dashboard.isError) return <p role="alert">{strings.loadFailed}</p>;
  return (
    <>
      <PageHeader
        title={dashboard.data.title}
        breadcrumbs={[{ label: ds.listTitle, to: '/dashboards' }, { label: dashboard.data.title }]}
        meta={updated ? ds.updated(updated) : undefined}
        actions={
          <>
            <Button asChild variant="ghost">
              <Link to="/chat" search={{ dashboardId: id }} aria-label={ds.askAi}>
                {ds.askAiShort}
              </Link>
            </Button>
            {dashboard.data.editable ? (
              <>
                <Button variant="secondary" aria-pressed={arrange} onClick={() => setArrange((on) => !on)}>
                  {ds.arrange}
                </Button>
                <Button variant="secondary" onClick={() => setDialog('share')}>
                  {ds.share}
                </Button>
                <Button onClick={() => setDialog('widget')}>{ds.addWidget}</Button>
                <Menu
                  label={ms.more}
                  trigger={<MoreHorizontal aria-hidden="true" className="size-4" />}
                  triggerClassName="inline-flex size-9 items-center justify-center rounded-md border border-border-default bg-bg-surface text-text-primary shadow-xs hover:border-border-strong hover:bg-bg-subtle"
                >
                  <MenuItem onSelect={() => setDialog('rename')}>{ms.rename}</MenuItem>
                  <MenuItem onSelect={() => setDialog('delete')}>{ms.delete}</MenuItem>
                </Menu>
              </>
            ) : (
              <span className="text-caption text-text-muted">{ds.viewOnly}</span>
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
          const result = data.data?.[widget.id];
          // A missing result after a successful query is a failure, not an endless loading state.
          const status = data.isPending || (data.isFetching && !result) ? 'loading' : !result ? 'error' : 'ready';
          return (
            <>
              {result && result.notApplicable.length > 0 && (
                <p className="mb-2 text-caption text-warning-fg">{fs.notApplicable}</p>
              )}
              <WidgetRenderer
                spec={widget.spec}
                widgetId={widget.id}
                data={result ?? { columns: [], rows: [] }}
                hideTitle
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
