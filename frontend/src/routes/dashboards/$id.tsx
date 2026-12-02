import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { DashboardGrid } from '@/features/dashboards/DashboardGrid';
import { useDashboard } from '@/features/dashboards/api';
import { strings } from '@/strings';

function DashboardPage() {
  const { id } = dashboardRoute.useParams();
  const dashboard = useDashboard(id);
  if (dashboard.isPending) return <p role="status">{strings.loading}</p>;
  if (dashboard.isError) return <p role="alert">{strings.loadFailed}</p>;
  return (
    <>
      <h1 className="mb-6 text-heading-1">{dashboard.data.title}</h1>
      <DashboardGrid
        key={id}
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
