import { useState } from 'react';
import { createRoute, Link } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { Button } from '@/components/ui/button';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { FilterBar } from '@/features/dashboards/FilterBar';
import { ShareDialog } from '@/features/dashboards/ShareDialog';
import { useDashboard } from '@/features/dashboards/api';
import { NO_FILTERS, useDashboardQuery, type DashboardFilters } from '@/features/dashboards/useDashboardQuery';
import { filterStrings as fs } from '@/features/dashboards/strings';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { dashboardStrings as ds, strings } from '@/strings';

export function DashboardView({ id }: { id: string }) {
  const dashboard = useDashboard(id);
  const [dialog, setDialog] = useState<'widget' | 'share' | null>(null);
  const [filters, setFilters] = useState<DashboardFilters>(NO_FILTERS);
  const data = useDashboardQuery(id, dashboard.data?.widgets ?? [], filters);
  if (dashboard.isPending) return <p role="status">{strings.loading}</p>;
  if (dashboard.isError) return <p role="alert">{strings.loadFailed}</p>;
  return (
    <>
      <div className="mb-6 flex items-center gap-3">
        <h1 className="text-heading-1">{dashboard.data.title}</h1>
        <Link
          to="/chat"
          search={{ dashboardId: id }}
          className="ml-auto rounded-xs px-2 py-1 text-label underline-offset-4 hover:underline"
        >
          {ds.askAi}
        </Link>
        {dashboard.data.editable ? (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setDialog('widget')}>
              {ds.addWidget}
            </Button>
            <Button variant="outline" onClick={() => setDialog('share')}>
              {ds.share}
            </Button>
          </div>
        ) : (
          <span className="text-caption text-text-muted">{ds.viewOnly}</span>
        )}
      </div>
      {dialog === 'widget' && <AddWidgetDialog dashboardId={id} onClose={() => setDialog(null)} />}
      {dialog === 'share' && <ShareDialog dashboardId={id} onClose={() => setDialog(null)} />}
      <FilterBar onChange={setFilters} />
      <DashboardGrid
        key={`${id}:${dashboard.data.widgets.map((w) => w.id).join(',')}`}
        dashboardId={id}
        widgets={dashboard.data.widgets}
        editable={dashboard.data.editable}
        renderWidget={(widget) => {
          if (data.isError) return <p role="alert">{fs.dataFailed}</p>;
          const result = data.data?.[widget.id];
          if (!result) return <p role="status">{fs.dataLoading}</p>;
          return (
            <>
              {result.notApplicable.length > 0 && (
                <p className="mb-2 text-caption text-warning-fg">{fs.notApplicable}</p>
              )}
              <WidgetRenderer spec={widget.spec} data={result} hideTitle />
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
