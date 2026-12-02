import { useState } from 'react';
import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { Button } from '@/components/ui/button';
import { AddWidgetDialog } from '@/features/dashboards/AddWidgetDialog';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { ShareDialog } from '@/features/dashboards/ShareDialog';
import { useDashboard } from '@/features/dashboards/api';
import { dashboardStrings as ds, strings } from '@/strings';

function DashboardPage() {
  const { id } = dashboardRoute.useParams();
  const dashboard = useDashboard(id);
  const [dialog, setDialog] = useState<'widget' | 'share' | null>(null);
  if (dashboard.isPending) return <p role="status">{strings.loading}</p>;
  if (dashboard.isError) return <p role="alert">{strings.loadFailed}</p>;
  return (
    <>
      <div className="mb-6 flex items-center gap-3">
        <h1 className="text-heading-1">{dashboard.data.title}</h1>
        {dashboard.data.editable ? (
          <div className="ml-auto flex gap-2">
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
      <DashboardGrid
        key={`${id}:${dashboard.data.widgets.map((w) => w.id).join(',')}`}
        dashboardId={id}
        widgets={dashboard.data.widgets}
        editable={dashboard.data.editable}
        renderWidget={() => null}
      />
    </>
  );
}

export const dashboardRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/$id',
  component: DashboardPage,
});
