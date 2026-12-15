import { createRoute } from '@tanstack/react-router';
import { rootRoute } from '../__root';
import { useDashboards } from '@/features/dashboards/api';
import { dashboardStrings as ds, strings } from '@/strings';
import { AtRiskProjects } from '@/features/risk/AtRiskProjects';
import { DashboardView } from './$id';

// The API flags the seeded dashboards (`aiad seed-dashboards`) by their system owner; the title picks the overview among them.
function OverviewPage() {
  const list = useDashboards();
  if (list.isPending) return <p role="status">{strings.loading}</p>;
  if (list.isError) return <p role="alert">{strings.loadFailed}</p>;
  const overview = list.data.find((d) => d.prebuilt && d.title === ds.overviewTitle);
  if (!overview) return <p role="status">{ds.overviewMissing}</p>;
  return (
    <>
      <DashboardView id={overview.id} />
      <AtRiskProjects />
    </>
  );
}

export const overviewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/dashboards/overview',
  component: OverviewPage,
});
